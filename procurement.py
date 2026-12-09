from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..auth import get_current_user
from ..database import get_db
from ..models import HospitalMedicineSetting, InventoryBatch, TransferProposal, User
from ..services.geospatial import find_eligible_donors
from ..services.intelligence import compute_medicine_intelligence

router = APIRouter(prefix="/api/procurement", tags=["Procurement Planning"])


@router.get("/recommendations")
def get_procurement_recommendations(
    radius_km: float = Query(default=25.0, gt=0, le=100),
    window_days: int = Query(default=30, ge=7, le=180),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    PS 4 – Intelligent Procurement Planning.
    Never recommends procurement if usable & projected stock are sufficient OR if eligible donor redistribution exists.
    Outputs one of three recommendations per medicine: REDISTRIBUTION, PROCUREMENT, or MONITOR.
    """
    hospital_id = current_user.hospital_id
    b_ids = {r[0] for r in db.query(InventoryBatch.medicine_id).filter(InventoryBatch.hospital_id == hospital_id).distinct().all()}
    s_ids = {r[0] for r in db.query(HospitalMedicineSetting.medicine_id).filter(HospitalMedicineSetting.hospital_id == hospital_id).distinct().all()}
    med_ids = sorted(b_ids | s_ids)

    recommendations = []
    for mid in med_ids:
        intel = compute_medicine_intelligence(db, hospital_id, mid, window_days=window_days)

        # Check pending approved inbound transfers
        inbound = (
            db.query(TransferProposal)
            .filter(
                TransferProposal.requesting_hospital_id == hospital_id,
                TransferProposal.medicine_id == mid,
                TransferProposal.status == "Approved",
            )
            .all()
        )
        inbound_qty = round(sum(float(p.proposed_quantity) for p in inbound), 2)
        effective_projected = round(intel["projected_usable_stock"] + inbound_qty, 2)
        effective_projected_lead = round(intel["projected_after_lead_time"] + inbound_qty, 2)

        # 1. MONITOR: Existing usable and projected stock meet safety stock
        if intel["usable_stock"] >= intel["minimum_safety_stock"] and effective_projected >= intel["minimum_safety_stock"]:
            recommendations.append(
                {
                    "medicine_id": mid,
                    "medicine_name": intel["medicine_name"],
                    "category": intel["category"],
                    "unit": intel["unit"],
                    "decision": "MONITOR",
                    "physical_stock": intel["physical_stock"],
                    "usable_stock": intel["usable_stock"],
                    "projected_usable_stock": intel["projected_usable_stock"],
                    "inbound_approved_qty": inbound_qty,
                    "minimum_safety_stock": intel["minimum_safety_stock"],
                    "forecasted_daily_demand": intel["avg_daily_consumption"],
                    "lead_time_days": intel["lead_time_days"],
                    "supplier_name": intel["supplier_name"],
                    "recommended_quantity": 0.0,
                    "reason": (
                        f"Sufficient usable stock ({intel['usable_stock']:.0f}) and {window_days}-day projected stock "
                        f"({effective_projected:.0f}, incl. {inbound_qty:.0f} approved inbound) meet safety stock ({intel['minimum_safety_stock']:.0f}). "
                        f"No procurement or redistribution needed."
                    ),
                }
            )
            continue

        # Shortage / safety-stock deficit exists -> Check nearby donors FIRST!
        target_need = max(intel["stock_deficit"], intel["recommended_replenishment_qty"], 10.0)
        net_need = round(max(0.0, target_need - inbound_qty), 2)
        if net_need <= 0:
            recommendations.append(
                {
                    "medicine_id": mid,
                    "medicine_name": intel["medicine_name"],
                    "category": intel["category"],
                    "unit": intel["unit"],
                    "decision": "MONITOR",
                    "physical_stock": intel["physical_stock"],
                    "usable_stock": intel["usable_stock"],
                    "projected_usable_stock": intel["projected_usable_stock"],
                    "inbound_approved_qty": inbound_qty,
                    "minimum_safety_stock": intel["minimum_safety_stock"],
                    "forecasted_daily_demand": intel["avg_daily_consumption"],
                    "lead_time_days": intel["lead_time_days"],
                    "supplier_name": intel["supplier_name"],
                    "recommended_quantity": 0.0,
                    "reason": f"Approved inbound transfer ({inbound_qty:.0f} {intel['unit']}) covers projected deficit.",
                }
            )
            continue

        donor_search = find_eligible_donors(db, hospital_id, mid, required_quantity=net_need, radius_km=radius_km)
        if donor_search["donors"]:
            top = donor_search["donors"][0]
            recommendations.append(
                {
                    "medicine_id": mid,
                    "medicine_name": intel["medicine_name"],
                    "category": intel["category"],
                    "unit": intel["unit"],
                    "decision": "REDISTRIBUTION",
                    "physical_stock": intel["physical_stock"],
                    "usable_stock": intel["usable_stock"],
                    "projected_usable_stock": intel["projected_usable_stock"],
                    "inbound_approved_qty": inbound_qty,
                    "minimum_safety_stock": intel["minimum_safety_stock"],
                    "forecasted_daily_demand": intel["avg_daily_consumption"],
                    "lead_time_days": intel["lead_time_days"],
                    "supplier_name": intel["supplier_name"],
                    "recommended_quantity": top["recommended_transfer_qty"],
                    "donor_hospital_id": top["hospital_id"],
                    "donor_hospital_name": top["hospital_name"],
                    "donor_transferable_surplus": top["transferable_surplus"],
                    "donor_batch_number": top["primary_batch"]["batch_number"],
                    "donor_batch_expiry": top["primary_batch"]["expiry_date"],
                    "distance_km": top["distance_km"],
                    "reason": (
                        f"Redistribution prioritized over external procurement: {top['hospital_name']} ({top['distance_km']} km away) "
                        f"has {top['transferable_surplus']:.0f} {intel['unit']} eligible surplus (batch {top['primary_batch']['batch_number']}, "
                        f"expires {top['primary_batch']['expiry_date']})."
                    ),
                }
            )
        else:
            # 2. PROCUREMENT: No suitable donor stock available
            target_stock = intel["minimum_safety_stock"] + (intel["avg_daily_consumption"] * intel["lead_time_days"])
            procurement_qty = round(max(intel["stock_deficit"], target_stock - effective_projected_lead), 2)
            unsuitable_summary = (
                "; ".join(f"{u['hospital_name']}: {u['reason']}" for u in donor_search["unsuitable_reasons"][:3])
                if donor_search["unsuitable_reasons"]
                else f"No nearby hospitals within {radius_km} km hold surplus above safety stock."
            )
            recommendations.append(
                {
                    "medicine_id": mid,
                    "medicine_name": intel["medicine_name"],
                    "category": intel["category"],
                    "unit": intel["unit"],
                    "decision": "PROCUREMENT",
                    "physical_stock": intel["physical_stock"],
                    "usable_stock": intel["usable_stock"],
                    "projected_usable_stock": intel["projected_usable_stock"],
                    "inbound_approved_qty": inbound_qty,
                    "minimum_safety_stock": intel["minimum_safety_stock"],
                    "forecasted_daily_demand": intel["avg_daily_consumption"],
                    "lead_time_days": intel["lead_time_days"],
                    "supplier_name": intel["supplier_name"],
                    "recommended_quantity": procurement_qty,
                    "unsuitable_donors": donor_search["unsuitable_reasons"],
                    "reason": (
                        f"Procurement required ({procurement_qty:.0f} {intel['unit']} from {intel['supplier_name']}, "
                        f"{intel['lead_time_days']}d lead time). {intel['reason']} Nearby donor check: {unsuitable_summary}"
                    ),
                }
            )

    order = {"PROCUREMENT": 0, "REDISTRIBUTION": 1, "MONITOR": 2}
    recommendations.sort(key=lambda r: (order.get(r["decision"], 3), -r["recommended_quantity"]))
    return {"radius_km": radius_km, "window_days": window_days, "recommendations": recommendations}
