from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..auth import (
    VALID_ROLES,
    create_access_token,
    get_current_user,
    hash_password,
    require_roles,
    verify_password,
)
from ..database import get_db
from ..models import Hospital, User
from ..services.geospatial import latlng_to_h3

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


class LoginRequest(BaseModel):
    email: str
    password: str


class RegisterHospitalRequest(BaseModel):
    hospital_name: str = Field(..., min_length=3, max_length=160)
    hospital_code: str = Field(..., min_length=3, max_length=32)
    address: str = Field(..., min_length=5, max_length=255)
    city: str = "Chennai"
    state: str = "Tamil Nadu"
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    bed_capacity: int = Field(default=200, ge=10, le=5000)
    admin_name: str = Field(..., min_length=2, max_length=120)
    admin_email: str = Field(..., min_length=5, max_length=160)
    password: str = Field(..., min_length=6, max_length=128)


class CreateUserRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., min_length=5, max_length=160)
    password: str = Field(..., min_length=6, max_length=128)
    role: str


def _serialize_user(user: User, hospital: Optional[Hospital] = None) -> dict:
    hosp = hospital or user.hospital
    return {
        "id": user.id,
        "full_name": user.full_name,
        "email": user.email,
        "role": user.role,
        "is_active": user.is_active,
        "hospital_id": user.hospital_id,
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
        }
        if hosp
        else None,
    }


@router.get("/demo-accounts")
def list_demo_accounts(db: Session = Depends(get_db)):
    users = (
        db.query(User, Hospital)
        .join(Hospital, User.hospital_id == Hospital.id)
        .filter(User.is_active == True)  # noqa: E712
        .order_by(Hospital.id.asc(), User.id.asc())
        .all()
    )
    return {
        "demo_password_hint": "medigrid123",
        "accounts": [
            {
                "email": u.email,
                "full_name": u.full_name,
                "role": u.role,
                "hospital_id": h.id,
                "hospital_name": h.name,
                "hospital_code": h.code,
            }
            for u, h in users
        ],
    }


@router.post("/login")
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.strip().lower()).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password.")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User account is inactive.")

    token = create_access_token(user)
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": _serialize_user(user),
    }


@router.post("/register-hospital", status_code=status.HTTP_201_CREATED)
def register_hospital(payload: RegisterHospitalRequest, db: Session = Depends(get_db)):
    if db.query(Hospital).filter(Hospital.code == payload.hospital_code.strip().upper()).first():
        raise HTTPException(status_code=400, detail="Hospital code already exists.")
    if db.query(User).filter(User.email == payload.admin_email.strip().lower()).first():
        raise HTTPException(status_code=400, detail="Admin email already registered.")

    hosp = Hospital(
        name=payload.hospital_name.strip(),
        code=payload.hospital_code.strip().upper(),
        city=payload.city.strip(),
        state=payload.state.strip(),
        address=payload.address.strip(),
        latitude=payload.latitude,
        longitude=payload.longitude,
        h3_index=latlng_to_h3(payload.latitude, payload.longitude),
        bed_capacity=payload.bed_capacity,
        is_demo=True,
    )
    db.add(hosp)
    db.flush()

    admin_user = User(
        hospital_id=hosp.id,
        full_name=payload.admin_name.strip(),
        email=payload.admin_email.strip().lower(),
        password_hash=hash_password(payload.password),
        role="Hospital Admin",
        is_active=True,
    )
    db.add(admin_user)
    db.commit()
    db.refresh(admin_user)

    token = create_access_token(admin_user)
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": _serialize_user(admin_user, hosp),
    }


@router.get("/me")
def get_me(current_user: User = Depends(get_current_user)):
    return _serialize_user(current_user)


@router.get("/users")
def list_hospital_users(
    current_user: User = Depends(require_roles("Hospital Admin")),
    db: Session = Depends(get_db),
):
    users = db.query(User).filter(User.hospital_id == current_user.hospital_id).order_by(User.id.asc()).all()
    return {"users": [_serialize_user(u) for u in users]}


@router.post("/users", status_code=status.HTTP_201_CREATED)
def create_hospital_user(
    payload: CreateUserRequest,
    current_user: User = Depends(require_roles("Hospital Admin")),
    db: Session = Depends(get_db),
):
    if payload.role not in VALID_ROLES:
        raise HTTPException(status_code=400, detail=f"Invalid role. Must be one of: {', '.join(VALID_ROLES)}.")
    email = payload.email.strip().lower()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=400, detail="Email already exists.")

    new_user = User(
        hospital_id=current_user.hospital_id,
        full_name=payload.full_name.strip(),
        email=email,
        password_hash=hash_password(payload.password),
        role=payload.role,
        is_active=True,
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return _serialize_user(new_user)
