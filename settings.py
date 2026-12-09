from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..auth import get_current_user, require_roles
from ..database import get_database_mode, get_db
from ..models import Hospital, Supplier, User
from ..seed import seed_database
from ..services.geospatial import latlng_to_h3

router = APIRouter(prefix="/api/settings", tags=["Settings"])


class HospitalProfileUpdate(BaseModel):
    name: str = Field(..., min_length=3, max_length=160)
    address: str = Field(..., min_length=5, max_length=255)
    bed_capacity: int = Field(..., ge=10, le=5000)


@router.get("/hospital")
def get_hospital_settings(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    hosp = db.query(Hospital).filter(Hospital.id == current_user.hospital_id).first()
    suppliers = db.query(Supplier).all()
    return {
        "hospital": {
            "id": hosp.id,
            "name": hosp.name,
            "code": hosp.code,
            "city": hosp.city,
            "state": hosp.state,
            "address": hosp.address,
            "latitude": hosp.latitude,
            "longitude": hosp.longitude,
            "h3_index": hosp.h3_index,
            "bed_capacity": hosp.bed_capacity,
            "is_demo": hosp.is_demo,
        },
        "suppliers": [
            {
                "id": s.id,
                "name": s.name,
                "contact_email": s.contact_email,
                "phone": s.phone,
                "city": s.city,
                "avg_lead_time_days": s.avg_lead_time_days,
                "reliability_score": s.reliability_score,
            }
            for s in suppliers
        ],
        "database_mode": get_database_mode(),
    }


@router.put("/hospital")
def update_hospital_settings(
    payload: HospitalProfileUpdate,
    current_user: User = Depends(require_roles("Hospital Admin")),
    db: Session = Depends(get_db),
):
    hosp = db.query(Hospital).filter(Hospital.id == current_user.hospital_id).first()
    hosp.name = payload.name.strip()
    hosp.address = payload.address.strip()
    hosp.bed_capacity = payload.bed_capacity
    hosp.h3_index = latlng_to_h3(hosp.latitude, hosp.longitude)
    db.commit()
    return {"message": "Hospital profile updated."}


@router.post("/demo-reset")
def reset_demo_database(
    current_user: User = Depends(require_roles("Hospital Admin")),
    db: Session = Depends(get_db),
):
    result = seed_database(db, force_reset=True)
    return result
