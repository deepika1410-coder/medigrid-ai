from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..auth import get_current_user
from ..database import get_db
from ..models import Hospital, InventoryBatch, Medicine, User
from ..services.geospatial import find_eligible_donors, h3_cell_boundary, haversine_km
from ..services.intelligence import compute_medicine_intelligence

router = APIRouter(prefix="/api/network", tags=["Hospital Network & Geospatial"])


class NetworkSearchRequest(BaseModel):
    medicine_id: int
    required_quantity: float = Field(..., gt=0)
    radius_km: float = Field(default=20.0, gt=0, le=100)
    min_shelf_life_days: int = Field(default=15, ge=1, le=365)


@router.get("/hospitals")
def list_network_hospitals(
    medicine_id: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    List all registered demo hospitals with coordinates and H3 boundaries.
    Privacy rule: never expose raw internal stock quantities of other hospitals publicly;
    only show availability tier unless authorized surplus matching is requested.
    """
    hospitals = db.query(Hospital).order_by(Hospital.id.asc()).all()
    my_hosp = next((h for h in hospitals if h.id == current_user.hospital_id), None)

    result = []
    for h in hospitals:
        dist = (
            haversine_km(my_hosp.latitude, my_hosp.longitude, h.latitude, h.longitude)
            if my_hosp
            else 0.0
        )
        availability_status = "Network Member"
        has_surplus_badge = False
        if medicine_id:
            intel = compute_medicine_intelligence(db, h.id, medicine_id, window_days=14)
            surplus = max(0.0, min(intel["usable_stock"], intel["projected_usable_stock"]) - intel["minimum_safety_stock"])
            if h.id == current_user.hospital_id:
                availability_status = f"Your Hospital ({intel['stock_status']})"
            elif surplus > 0:
                availability_status = "Eligible Surplus Available"
                has_surplus_badge = True
            elif intel["usable_stock"] > 0:
                availability_status = "Stock Held for Safety Threshold"
            else:
                availability_status = "No Usable Stock"

        result.append(
            {
                "id": h.id,
                "name": h.name,
                "code": h.code,
                "city": h.city,
                "state": h.state,
                "address": h.address,
                "latitude": h.latitude,
                "longitude": h.longitude,
                "h3_index": h.h3_index,
                "h3_boundary": h3_cell_boundary(h.h3_index),
                "bed_capacity": h.bed_capacity,
                "is_demo": h.is_demo,
                "is_current_hospital": h.id == current_user.hospital_id,
                "distance_from_current_km": dist,
                "availability_status": availability_status,
                "has_eligible_surplus": has_surplus_badge,
            }
        )

    return {"hospitals": result, "current_hospital_id": current_user.hospital_id}


@router.post("/search")
def search_nearby_donors(
    payload: NetworkSearchRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    med = db.query(Medicine).filter(Medicine.id == payload.medicine_id).first()
    if not med:
        raise HTTPException(status_code=404, detail="Medicine not found.")

    requester_intel = compute_medicine_intelligence(db, current_user.hospital_id, payload.medicine_id)
    match_result = find_eligible_donors(
        db=db,
        requesting_hospital_id=current_user.hospital_id,
        medicine_id=payload.medicine_id,
        required_quantity=payload.required_quantity,
        radius_km=payload.radius_km,
        min_shelf_life_days=payload.min_shelf_life_days,
    )

    h3_polygons = [
        {"h3_index": cell, "boundary": h3_cell_boundary(cell)}
        for cell in match_result["h3_cells_searched"]
    ]

    return {
        "requester_assessment": {
            "hospital_id": current_user.hospital_id,
            "hospital_name": requester_intel["hospital_name"],
            "medicine_name": requester_intel["medicine_name"],
            "physical_stock": requester_intel["physical_stock"],
            "usable_stock": requester_intel["usable_stock"],
            "minimum_safety_stock": requester_intel["minimum_safety_stock"],
            "stock_deficit": requester_intel["stock_deficit"],
            "request_priority": requester_intel["request_priority"],
            "priority_reason": requester_intel["priority_reason"],
        },
        "h3_resolution": match_result["h3_resolution"],
        "h3_k_ring": match_result["h3_k_ring"],
        "h3_polygons": h3_polygons,
        "radius_km": payload.radius_km,
        "required_quantity": payload.required_quantity,
        "donors": match_result["donors"],
        "unsuitable_reasons": match_result["unsuitable_reasons"],
    }
