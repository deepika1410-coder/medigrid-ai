import math
from datetime import date
from typing import Dict, List, Optional
import h3
from sqlalchemy.orm import Session

from ..config import settings
from ..models import Hospital, HospitalMedicineSetting, InventoryBatch, Medicine
from .intelligence import compute_medicine_intelligence


def latlng_to_h3(lat: float, lng: float, resolution: Optional[int] = None) -> str:
    res = resolution or settings.H3_RESOLUTION
    return h3.latlng_to_cell(lat, lng, res)


def h3_cell_boundary(h3_index: str) -> List[List[float]]:
    """Return [[lat, lng], ...] polygon vertices for Leaflet rendering."""
    boundary = h3.cell_to_boundary(h3_index)
    return [[float(lat), float(lng)] for lat, lng in boundary]


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return round(2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a)), 2)


def radius_to_h3_k(radius_km: float, resolution: Optional[int] = None) -> int:
    """
    Estimate H3 k-ring steps needed to cover `radius_km`.
    At H3 resolution 7, edge length ~1.22 km and center-to-neighbor ~2.1 km.
    We add +2 safety ring buffer before exact Haversine GPS filtering.
    """
    res = resolution or settings.H3_RESOLUTION
    avg_edge_km = h3.average_hexagon_edge_length(res, unit="km")
    step_km = max(0.5, avg_edge_km * 1.732)
    return max(2, int(math.ceil(radius_km / step_km)) + 2)


def find_eligible_donors(
    db: Session,
    requesting_hospital_id: int,
    medicine_id: int,
    required_quantity: float,
    radius_km: float = 25.0,
    min_shelf_life_days: int = 15,
    window_days: int = 30,
) -> Dict:
    """
    Execute the 8-step Geographical & Donor Eligibility Workflow:
      1. Identify neighbouring H3 cells covering radius_km.
      2. Retrieve hospitals in those H3 cells.
      3. Calculate exact GPS distance (Haversine).
      4. Filter by selected radius_km.
      5. Check medicine inventory & unexpired batch eligibility.
      6. Validate donor minimum safety stock & donor expected consumption.
      7. Calculate genuinely transferable surplus = max(0, donor_projected_usable - donor_safety_stock).
      8. Rank suitable hospitals by availability, surplus, distance, and batch expiry suitability.
    """
    req_hospital = db.query(Hospital).filter(Hospital.id == requesting_hospital_id).first()
    medicine = db.query(Medicine).filter(Medicine.id == medicine_id).first()
    if not req_hospital or not medicine:
        return {"donors": [], "unsuitable_reasons": [], "h3_cells_searched": []}

    req_h3 = req_hospital.h3_index or latlng_to_h3(req_hospital.latitude, req_hospital.longitude)
    k = radius_to_h3_k(radius_km)
    neighbor_cells = set(h3.grid_disk(req_h3, k))

    # Step 2: Retrieve candidate hospitals in those H3 cells (excluding requester)
    all_candidates = (
        db.query(Hospital)
        .filter(Hospital.id != requesting_hospital_id, Hospital.h3_index.in_(list(neighbor_cells)))
        .all()
    )

    today = date.today()
    eligible_donors: List[Dict] = []
    unsuitable_reasons: List[Dict] = []

    for cand in all_candidates:
        # Step 3 & 4: Exact GPS distance & radius filter
        dist_km = haversine_km(req_hospital.latitude, req_hospital.longitude, cand.latitude, cand.longitude)
        if dist_km > radius_km:
            continue

        try:
            ring_dist = int(h3.grid_distance(req_h3, cand.h3_index))
        except Exception:
            ring_dist = 0

        # Step 5 & 6: Check donor inventory, safety stock, and projected consumption
        intel = compute_medicine_intelligence(db, cand.id, medicine_id, window_days=min(window_days, 14), reference_date=today)
        donor_usable = intel["usable_stock"]
        donor_projected = intel["projected_usable_stock"]
        donor_safety = intel["minimum_safety_stock"]

        # Conservative donor protection: never allow donor's current OR short-term projected usable stock
        # to breach donor's minimum safety stock
        effective_donor_baseline = min(donor_usable, donor_projected)
        transferable_surplus = round(max(0.0, effective_donor_baseline - donor_safety), 2)

        # Also check current-stock-only surplus for clear explanation if consumption eats into it
        raw_surplus = round(max(0.0, donor_usable - donor_safety), 2)

        if donor_usable <= 0:
            unsuitable_reasons.append(
                {
                    "hospital_id": cand.id,
                    "hospital_name": cand.name,
                    "distance_km": dist_km,
                    "reason": f"No usable stock of {medicine.name} available.",
                }
            )
            continue

        if transferable_surplus <= 0:
            unsuitable_reasons.append(
                {
                    "hospital_id": cand.id,
                    "hospital_name": cand.name,
                    "distance_km": dist_km,
                    "reason": (
                        f"Usable stock ({donor_usable:.0f}) / 14-day projected ({donor_projected:.0f}) does not exceed "
                        f"minimum safety stock ({donor_safety:.0f}). Transferring would risk donor shortage."
                    ),
                }
            )
            continue

        # Step 5b: Identify eligible unexpired batches with >= min_shelf_life_days remaining
        batches = (
            db.query(InventoryBatch)
            .filter(
                InventoryBatch.hospital_id == cand.id,
                InventoryBatch.medicine_id == medicine_id,
            )
            .order_by(InventoryBatch.expiry_date.asc())
            .all()
        )

        eligible_batches = []
        for b in batches:
            days_rem = (b.expiry_date - today).days
            avail = round(max(0.0, float(b.remaining_quantity or 0.0) - float(b.reserved_quantity or 0.0)), 2)
            if days_rem >= min_shelf_life_days and avail > 0:
                eligible_batches.append(
                    {
                        "batch_id": b.id,
                        "batch_number": b.batch_number,
                        "expiry_date": b.expiry_date.isoformat(),
                        "days_remaining": days_rem,
                        "available_quantity": avail,
                    }
                )

        if not eligible_batches:
            unsuitable_reasons.append(
                {
                    "hospital_id": cand.id,
                    "hospital_name": cand.name,
                    "distance_km": dist_km,
                    "reason": f"Surplus exists ({raw_surplus:.0f} units), but no batch has >= {min_shelf_life_days} days remaining shelf life.",
                }
            )
            continue

        total_eligible_batch_qty = sum(eb["available_quantity"] for eb in eligible_batches)
        max_transferable = round(min(transferable_surplus, total_eligible_batch_qty), 2)
        if max_transferable <= 0:
            continue

        recommended_qty = round(min(required_quantity, max_transferable), 2)

        # Allocate across batches in FEFO order (preferring batches that meet shelf life while preserving traceability)
        allocations = []
        qty_needed = recommended_qty
        for eb in eligible_batches:
            if qty_needed <= 0:
                break
            take = round(min(eb["available_quantity"], qty_needed), 2)
            if take > 0:
                allocations.append({**eb, "allocated_quantity": take})
                qty_needed = round(qty_needed - take, 2)

        primary_batch = allocations[0] if allocations else eligible_batches[0]
        donor_after_transfer = round(donor_usable - recommended_qty, 2)

        # Ranking score: full coverage bonus + surplus ratio - distance penalty + shelf life bonus
        coverage_ratio = min(1.0, max_transferable / max(1.0, required_quantity))
        shelf_score = min(1.0, primary_batch["days_remaining"] / 180.0)
        dist_score = max(0.0, 1.0 - (dist_km / max(1.0, radius_km)))
        rank_score = round((coverage_ratio * 50.0) + (dist_score * 30.0) + (shelf_score * 20.0), 2)

        expiry_suitability = (
            "Excellent (>90d shelf life)"
            if primary_batch["days_remaining"] >= 90
            else "Good (30-90d shelf life)"
            if primary_batch["days_remaining"] >= 30
            else f"Short ({primary_batch['days_remaining']}d left — prioritize immediate use)"
        )

        explanation = (
            f"{cand.name} is {dist_km} km away (H3 ring {ring_dist}) with {donor_usable:.0f} usable units vs "
            f"{donor_safety:.0f} safety stock (transferable surplus: {max_transferable:.0f} units). "
            f"Batch {primary_batch['batch_number']} expires {primary_batch['expiry_date']} ({primary_batch['days_remaining']}d remaining). "
            f"After transferring {recommended_qty:.0f} units, donor retains {donor_after_transfer:.0f} units (>= {donor_safety:.0f} safety threshold)."
        )

        eligible_donors.append(
            {
                "hospital_id": cand.id,
                "hospital_name": cand.name,
                "hospital_code": cand.code,
                "city": cand.city,
                "latitude": cand.latitude,
                "longitude": cand.longitude,
                "h3_index": cand.h3_index,
                "h3_ring_distance": ring_dist,
                "distance_km": dist_km,
                "donor_usable_stock": donor_usable,
                "donor_projected_usable": donor_projected,
                "donor_safety_stock": donor_safety,
                "transferable_surplus": max_transferable,
                "recommended_transfer_qty": recommended_qty,
                "donor_stock_after_transfer": donor_after_transfer,
                "primary_batch": primary_batch,
                "batch_allocations": allocations,
                "eligible_batches": eligible_batches,
                "expiry_suitability": expiry_suitability,
                "rank_score": rank_score,
                "explanation": explanation,
            }
        )

    # Step 8: Sort by rank_score descending, then distance ascending
    eligible_donors.sort(key=lambda d: (-d["rank_score"], d["distance_km"]))

    return {
        "requesting_hospital": {
            "id": req_hospital.id,
            "name": req_hospital.name,
            "h3_index": req_h3,
            "latitude": req_hospital.latitude,
            "longitude": req_hospital.longitude,
        },
        "medicine": {
            "id": medicine.id,
            "name": medicine.name,
            "unit": medicine.unit,
        },
        "radius_km": radius_km,
        "h3_resolution": settings.H3_RESOLUTION,
        "h3_k_ring": k,
        "h3_cells_searched": sorted(list(neighbor_cells)),
        "donors": eligible_donors,
        "unsuitable_reasons": unsuitable_reasons,
    }
