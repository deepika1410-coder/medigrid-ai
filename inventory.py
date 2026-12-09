from datetime import date, datetime
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..auth import get_current_user, require_roles
from ..database import get_db
from ..models import (
    ConsumptionHistory,
    HospitalMedicineSetting,
    InventoryBatch,
    Medicine,
    MedicineRequest,
    MedicineSaleTransaction,
    StockTransaction,
    User,
)
from ..services.intelligence import compute_medicine_intelligence
from ..services.notifications import create_notification

router = APIRouter(prefix="/api/inventory", tags=["Medicine Inventory"])


class MedicineCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=160)
    generic_name: str = Field(..., min_length=2, max_length=160)
    category: str = Field(..., min_length=2, max_length=80)
    strength: str = Field(..., min_length=1, max_length=60)
    dosage_form: str = Field(..., min_length=2, max_length=60)
    unit: str = Field(..., min_length=1, max_length=40)
    standard_lead_time_days: int = Field(default=5, ge=1, le=60)
    minimum_safety_stock: float = Field(default=50.0, ge=0)


class MedicineUpdate(BaseModel):
    name: Optional[str] = None
    generic_name: Optional[str] = None
    category: Optional[str] = None
    strength: Optional[str] = None
    dosage_form: Optional[str] = None
    unit: Optional[str] = None
    standard_lead_time_days: Optional[int] = Field(default=None, ge=1, le=60)


class BatchCreate(BaseModel):
    medicine_id: int
    batch_number: str = Field(..., min_length=2, max_length=80)
    initial_quantity: float = Field(..., gt=0)
    date_received: Optional[date] = None
    expiry_date: date
    unit_cost: float = Field(default=0.0, ge=0)


class BatchUpdate(BaseModel):
    remaining_quantity: float = Field(..., ge=0)
    expiry_date: Optional[date] = None
    notes: Optional[str] = None


class SafetyStockUpdate(BaseModel):
    medicine_id: int
    minimum_safety_stock: float = Field(..., ge=0)
    lead_time_days: Optional[int] = Field(default=None, ge=1, le=60)


class SaleOrConsumptionCreate(BaseModel):
    medicine_id: int
    batch_id: Optional[int] = None  # If omitted, FEFO automatically selects earliest-expiring usable batch(es)
    quantity: float = Field(..., gt=0)
    unit_price: float = Field(default=0.0, ge=0)
    transaction_date: Optional[date] = None
    notes: Optional[str] = None


def _recalculate_open_requests_and_alerts(db: Session, hospital_id: int, medicine_id: int):
    intel = compute_medicine_intelligence(db, hospital_id, medicine_id)
    open_reqs = (
        db.query(MedicineRequest)
        .filter(
            MedicineRequest.requesting_hospital_id == hospital_id,
            MedicineRequest.medicine_id == medicine_id,
            MedicineRequest.status.in_(["OPEN", "PROPOSAL_CREATED"]),
        )
        .all()
    )
    for req in open_reqs:
        req.current_physical_stock = intel["physical_stock"]
        req.current_usable_stock = intel["usable_stock"]
        req.projected_usable_stock = intel["projected_usable_stock"]
        req.minimum_safety_stock = intel["minimum_safety_stock"]
        req.stock_deficit = intel["stock_deficit"]
        req.priority = intel["request_priority"]
        req.priority_reason = intel["priority_reason"]

    if intel["shortage_risk_level"] == "CRITICAL":
        create_notification(
            db,
            hospital_id=hospital_id,
            category="CRITICAL_STOCK",
            severity="CRITICAL",
            title=f"Critical Stock Alert: {intel['medicine_name']}",
            message=intel["reason"],
            related_entity_type="medicine",
            related_entity_id=medicine_id,
        )
    elif intel["shortage_risk_level"] == "HIGH":
        create_notification(
            db,
            hospital_id=hospital_id,
            category="MIN_STOCK_VIOLATION",
            severity="HIGH",
            title=f"Safety Stock Violation: {intel['medicine_name']}",
            message=intel["reason"],
            related_entity_type="medicine",
            related_entity_id=medicine_id,
        )
    db.flush()
    return intel


def _deduct_batches_fefo(
    db: Session,
    hospital_id: int,
    medicine_id: int,
    quantity: float,
    batch_id: Optional[int] = None,
) -> List[tuple]:
    """
    Deduct stock using FEFO (First Expiry, First Out) on unexpired batches,
    or from a specific batch if batch_id is specified. Prevents negative stock
    and respects reserved quantities for approved transfers.
    """
    today = date.today()
    if batch_id is not None:
        batch = (
            db.query(InventoryBatch)
            .filter(
                InventoryBatch.id == batch_id,
                InventoryBatch.hospital_id == hospital_id,
                InventoryBatch.medicine_id == medicine_id,
            )
            .first()
        )
        if not batch:
            raise HTTPException(status_code=404, detail="Batch not found for this hospital and medicine.")
        if batch.expiry_date <= today:
            raise HTTPException(status_code=400, detail=f"Batch {batch.batch_number} is expired ({batch.expiry_date}) and cannot be dispensed.")
        avail = float(batch.remaining_quantity) - float(batch.reserved_quantity)
        if quantity > avail:
            raise HTTPException(
                status_code=400,
                detail=f"Insufficient unreserved quantity in batch {batch.batch_number}. Available: {avail:.2f}, requested: {quantity:.2f}.",
            )
        batch.remaining_quantity = round(float(batch.remaining_quantity) - quantity, 2)
        db.flush()
        return [(batch, quantity)]

    # FEFO across all unexpired batches
    batches = (
        db.query(InventoryBatch)
        .filter(
            InventoryBatch.hospital_id == hospital_id,
            InventoryBatch.medicine_id == medicine_id,
            InventoryBatch.expiry_date > today,
        )
        .order_by(InventoryBatch.expiry_date.asc())
        .all()
    )
    total_avail = sum(max(0.0, float(b.remaining_quantity) - float(b.reserved_quantity)) for b in batches)
    if quantity > total_avail + 1e-6:
        raise HTTPException(
            status_code=400,
            detail=f"Insufficient usable unreserved stock for FEFO deduction. Available: {total_avail:.2f}, requested: {quantity:.2f}.",
        )

    deductions = []
    remaining_to_deduct = quantity
    for b in batches:
        if remaining_to_deduct <= 1e-6:
            break
        avail = max(0.0, float(b.remaining_quantity) - float(b.reserved_quantity))
        if avail <= 0:
            continue
        take = round(min(avail, remaining_to_deduct), 2)
        b.remaining_quantity = round(float(b.remaining_quantity) - take, 2)
        remaining_to_deduct = round(remaining_to_deduct - take, 2)
        deductions.append((b, take))
    db.flush()
    return deductions


@router.get("/medicines")
def list_medicines_catalog(
    search: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Medicine)
    if search:
        like = f"%{search.strip()}%"
        q = q.filter((Medicine.name.ilike(like)) | (Medicine.generic_name.ilike(like)) | (Medicine.category.ilike(like)))
    meds = q.order_by(Medicine.name.asc()).all()
    return {
        "medicines": [
            {
                "id": m.id,
                "name": m.name,
                "generic_name": m.generic_name,
                "category": m.category,
                "strength": m.strength,
                "dosage_form": m.dosage_form,
                "unit": m.unit,
                "standard_lead_time_days": m.standard_lead_time_days,
            }
            for m in meds
        ]
    }


@router.post("/medicines", status_code=status.HTTP_201_CREATED)
def add_medicine(
    payload: MedicineCreate,
    current_user: User = Depends(require_roles("Inventory Manager", "Hospital Admin")),
    db: Session = Depends(get_db),
):
    existing = db.query(Medicine).filter(Medicine.name.ilike(payload.name.strip())).first()
    if existing:
        raise HTTPException(status_code=400, detail="A medicine with this name already exists in the catalog.")

    med = Medicine(
        name=payload.name.strip(),
        generic_name=payload.generic_name.strip(),
        category=payload.category.strip(),
        strength=payload.strength.strip(),
        dosage_form=payload.dosage_form.strip(),
        unit=payload.unit.strip(),
        standard_lead_time_days=payload.standard_lead_time_days,
    )
    db.add(med)
    db.flush()

    setting = HospitalMedicineSetting(
        hospital_id=current_user.hospital_id,
        medicine_id=med.id,
        minimum_safety_stock=payload.minimum_safety_stock,
        lead_time_days=payload.standard_lead_time_days,
    )
    db.add(setting)
    db.commit()
    db.refresh(med)
    return compute_medicine_intelligence(db, current_user.hospital_id, med.id)


@router.put("/medicines/{medicine_id}")
def update_medicine(
    medicine_id: int,
    payload: MedicineUpdate,
    current_user: User = Depends(require_roles("Inventory Manager", "Hospital Admin")),
    db: Session = Depends(get_db),
):
    med = db.query(Medicine).filter(Medicine.id == medicine_id).first()
    if not med:
        raise HTTPException(status_code=404, detail="Medicine not found.")
    for field in ("name", "generic_name", "category", "strength", "dosage_form", "unit", "standard_lead_time_days"):
        val = getattr(payload, field)
        if val is not None:
            setattr(med, field, val.strip() if isinstance(val, str) else val)
    db.commit()
    return compute_medicine_intelligence(db, current_user.hospital_id, med.id)


@router.get("")
def get_hospital_inventory(
    search: Optional[str] = None,
    category: Optional[str] = None,
    status_filter: Optional[str] = Query(default=None, alias="status"),
    window_days: int = Query(default=30, ge=7, le=180),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    hospital_id = current_user.hospital_id
    # Include all medicines that either have batches OR settings for this hospital
    batch_med_ids = {
        row[0] for row in db.query(InventoryBatch.medicine_id).filter(InventoryBatch.hospital_id == hospital_id).distinct().all()
    }
    setting_med_ids = {
        row[0]
        for row in db.query(HospitalMedicineSetting.medicine_id)
        .filter(HospitalMedicineSetting.hospital_id == hospital_id)
        .distinct()
        .all()
    }
    med_ids = sorted(batch_med_ids | setting_med_ids)

    meds = db.query(Medicine).filter(Medicine.id.in_(med_ids)).order_by(Medicine.name.asc()).all() if med_ids else []
    items = []
    for med in meds:
        if search:
            q = search.strip().lower()
            if q not in med.name.lower() and q not in med.generic_name.lower() and q not in med.category.lower():
                continue
        if category and category != "ALL" and med.category.lower() != category.lower():
            continue
        intel = compute_medicine_intelligence(db, hospital_id, med.id, window_days=window_days)
        if status_filter and status_filter != "ALL" and intel["stock_status"].lower() != status_filter.lower():
            continue
        items.append(intel)

    return {"hospital_id": hospital_id, "window_days": window_days, "items": items}


@router.post("/batches", status_code=status.HTTP_201_CREATED)
def add_batch(
    payload: BatchCreate,
    current_user: User = Depends(require_roles("Inventory Manager", "Hospital Admin", "Pharmacy Staff")),
    db: Session = Depends(get_db),
):
    med = db.query(Medicine).filter(Medicine.id == payload.medicine_id).first()
    if not med:
        raise HTTPException(status_code=404, detail="Medicine not found.")

    dup = (
        db.query(InventoryBatch)
        .filter(
            InventoryBatch.hospital_id == current_user.hospital_id,
            InventoryBatch.medicine_id == payload.medicine_id,
            InventoryBatch.batch_number == payload.batch_number.strip(),
        )
        .first()
    )
    if dup:
        raise HTTPException(status_code=400, detail=f"Batch '{payload.batch_number}' already exists for this medicine at your hospital.")

    # Ensure HospitalMedicineSetting exists
    setting = (
        db.query(HospitalMedicineSetting)
        .filter(
            HospitalMedicineSetting.hospital_id == current_user.hospital_id,
            HospitalMedicineSetting.medicine_id == payload.medicine_id,
        )
        .first()
    )
    if not setting:
        db.add(
            HospitalMedicineSetting(
                hospital_id=current_user.hospital_id,
                medicine_id=payload.medicine_id,
                minimum_safety_stock=50.0,
                lead_time_days=med.standard_lead_time_days,
            )
        )

    today = date.today()
    days_rem = (payload.expiry_date - today).days
    batch_status = "EXPIRED" if days_rem <= 0 else ("NEAR_EXPIRY" if days_rem <= 30 else "ACTIVE")

    batch = InventoryBatch(
        hospital_id=current_user.hospital_id,
        medicine_id=payload.medicine_id,
        batch_number=payload.batch_number.strip(),
        initial_quantity=payload.initial_quantity,
        remaining_quantity=payload.initial_quantity,
        reserved_quantity=0.0,
        date_received=payload.date_received or today,
        expiry_date=payload.expiry_date,
        status=batch_status,
        unit_cost=payload.unit_cost,
    )
    db.add(batch)
    db.flush()

    db.add(
        StockTransaction(
            hospital_id=current_user.hospital_id,
            medicine_id=payload.medicine_id,
            batch_id=batch.id,
            transaction_type="RECEIPT",
            quantity_change=payload.initial_quantity,
            balance_after=payload.initial_quantity,
            reference_type="BATCH_ADD",
            reference_id=batch.id,
            notes=f"Added batch {batch.batch_number} (expires {batch.expiry_date})",
            performed_by_user_id=current_user.id,
        )
    )
    intel = _recalculate_open_requests_and_alerts(db, current_user.hospital_id, payload.medicine_id)
    db.commit()
    return {"message": "Batch added successfully.", "inventory": intel}


@router.put("/batches/{batch_id}")
def update_batch_stock(
    batch_id: int,
    payload: BatchUpdate,
    current_user: User = Depends(require_roles("Inventory Manager", "Hospital Admin", "Pharmacy Staff")),
    db: Session = Depends(get_db),
):
    batch = (
        db.query(InventoryBatch)
        .filter(InventoryBatch.id == batch_id, InventoryBatch.hospital_id == current_user.hospital_id)
        .first()
    )
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found for your hospital.")
    if payload.remaining_quantity < float(batch.reserved_quantity):
        raise HTTPException(
            status_code=400,
            detail=f"Remaining quantity cannot be lower than reserved transfer quantity ({batch.reserved_quantity:.2f}).",
        )

    diff = round(payload.remaining_quantity - float(batch.remaining_quantity), 2)
    batch.remaining_quantity = round(payload.remaining_quantity, 2)
    if payload.expiry_date is not None:
        batch.expiry_date = payload.expiry_date
    days_rem = (batch.expiry_date - date.today()).days
    batch.status = "EXPIRED" if days_rem <= 0 else ("NEAR_EXPIRY" if days_rem <= 30 else "ACTIVE")

    db.add(
        StockTransaction(
            hospital_id=current_user.hospital_id,
            medicine_id=batch.medicine_id,
            batch_id=batch.id,
            transaction_type="ADJUSTMENT",
            quantity_change=diff,
            balance_after=batch.remaining_quantity,
            reference_type="BATCH_UPDATE",
            reference_id=batch.id,
            notes=payload.notes or f"Manual stock adjustment on batch {batch.batch_number}",
            performed_by_user_id=current_user.id,
        )
    )
    intel = _recalculate_open_requests_and_alerts(db, current_user.hospital_id, batch.medicine_id)
    db.commit()
    return {"message": "Batch updated.", "inventory": intel}


@router.put("/safety-stock")
def update_safety_stock(
    payload: SafetyStockUpdate,
    current_user: User = Depends(require_roles("Inventory Manager", "Hospital Admin")),
    db: Session = Depends(get_db),
):
    med = db.query(Medicine).filter(Medicine.id == payload.medicine_id).first()
    if not med:
        raise HTTPException(status_code=404, detail="Medicine not found.")

    setting = (
        db.query(HospitalMedicineSetting)
        .filter(
            HospitalMedicineSetting.hospital_id == current_user.hospital_id,
            HospitalMedicineSetting.medicine_id == payload.medicine_id,
        )
        .first()
    )
    if not setting:
        setting = HospitalMedicineSetting(
            hospital_id=current_user.hospital_id,
            medicine_id=payload.medicine_id,
            minimum_safety_stock=payload.minimum_safety_stock,
            lead_time_days=payload.lead_time_days or med.standard_lead_time_days,
        )
        db.add(setting)
    else:
        setting.minimum_safety_stock = payload.minimum_safety_stock
        if payload.lead_time_days is not None:
            setting.lead_time_days = payload.lead_time_days

    db.flush()
    intel = _recalculate_open_requests_and_alerts(db, current_user.hospital_id, payload.medicine_id)
    db.commit()
    return {"message": "Minimum safety stock updated.", "inventory": intel}


@router.post("/sales", status_code=status.HTTP_201_CREATED)
def record_medicine_sale(
    payload: SaleOrConsumptionCreate,
    current_user: User = Depends(require_roles("Pharmacy Staff", "Inventory Manager", "Hospital Admin")),
    db: Session = Depends(get_db),
):
    sale_date = payload.transaction_date or date.today()
    deductions = _deduct_batches_fefo(
        db,
        hospital_id=current_user.hospital_id,
        medicine_id=payload.medicine_id,
        quantity=payload.quantity,
        batch_id=payload.batch_id,
    )

    for batch, qty in deductions:
        unit_price = payload.unit_price if payload.unit_price > 0 else round(float(batch.unit_cost) * 1.15, 2)
        sale = MedicineSaleTransaction(
            hospital_id=current_user.hospital_id,
            medicine_id=payload.medicine_id,
            batch_id=batch.id,
            quantity_sold=qty,
            unit_price=unit_price,
            total_amount=round(qty * unit_price, 2),
            sale_date=sale_date,
            recorded_by_user_id=current_user.id,
            notes=payload.notes or f"Dispensed from batch {batch.batch_number} (FEFO)",
        )
        db.add(sale)
        db.add(
            ConsumptionHistory(
                hospital_id=current_user.hospital_id,
                medicine_id=payload.medicine_id,
                batch_id=batch.id,
                quantity=qty,
                recorded_date=sale_date,
                source="SALE_SYNC",
                notes=payload.notes or f"Sale from batch {batch.batch_number}",
                recorded_by_user_id=current_user.id,
            )
        )
        db.add(
            StockTransaction(
                hospital_id=current_user.hospital_id,
                medicine_id=payload.medicine_id,
                batch_id=batch.id,
                transaction_type="SALE",
                quantity_change=-qty,
                balance_after=batch.remaining_quantity,
                reference_type="MEDICINE_SALE",
                notes=payload.notes or f"Medicine sale ({qty} units from {batch.batch_number})",
                performed_by_user_id=current_user.id,
            )
        )

    intel = _recalculate_open_requests_and_alerts(db, current_user.hospital_id, payload.medicine_id)
    db.commit()
    return {
        "message": f"Recorded sale of {payload.quantity:.2f} units across {len(deductions)} batch(es).",
        "batches_affected": [{"batch_number": b.batch_number, "quantity_deducted": q, "remaining_quantity": b.remaining_quantity} for b, q in deductions],
        "inventory": intel,
    }


@router.post("/consumption", status_code=status.HTTP_201_CREATED)
def record_medicine_consumption(
    payload: SaleOrConsumptionCreate,
    current_user: User = Depends(require_roles("Pharmacy Staff", "Inventory Manager", "Hospital Admin")),
    db: Session = Depends(get_db),
):
    rec_date = payload.transaction_date or date.today()
    deductions = _deduct_batches_fefo(
        db,
        hospital_id=current_user.hospital_id,
        medicine_id=payload.medicine_id,
        quantity=payload.quantity,
        batch_id=payload.batch_id,
    )

    for batch, qty in deductions:
        db.add(
            ConsumptionHistory(
                hospital_id=current_user.hospital_id,
                medicine_id=payload.medicine_id,
                batch_id=batch.id,
                quantity=qty,
                recorded_date=rec_date,
                source="MANUAL_LOG",
                notes=payload.notes or f"Ward consumption from batch {batch.batch_number}",
                recorded_by_user_id=current_user.id,
            )
        )
        db.add(
            StockTransaction(
                hospital_id=current_user.hospital_id,
                medicine_id=payload.medicine_id,
                batch_id=batch.id,
                transaction_type="CONSUMPTION",
                quantity_change=-qty,
                balance_after=batch.remaining_quantity,
                reference_type="CONSUMPTION_LOG",
                notes=payload.notes or f"Internal consumption ({qty} units from {batch.batch_number})",
                performed_by_user_id=current_user.id,
            )
        )

    intel = _recalculate_open_requests_and_alerts(db, current_user.hospital_id, payload.medicine_id)
    db.commit()
    return {
        "message": f"Recorded consumption of {payload.quantity:.2f} units across {len(deductions)} batch(es).",
        "batches_affected": [{"batch_number": b.batch_number, "quantity_deducted": q, "remaining_quantity": b.remaining_quantity} for b, q in deductions],
        "inventory": intel,
    }


@router.get("/transactions")
def get_stock_transactions(
    medicine_id: Optional[int] = None,
    limit: int = Query(default=60, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = (
        db.query(StockTransaction, Medicine, InventoryBatch)
        .join(Medicine, StockTransaction.medicine_id == Medicine.id)
        .outerjoin(InventoryBatch, StockTransaction.batch_id == InventoryBatch.id)
        .filter(StockTransaction.hospital_id == current_user.hospital_id)
    )
    if medicine_id:
        q = q.filter(StockTransaction.medicine_id == medicine_id)
    rows = q.order_by(StockTransaction.transaction_date.desc(), StockTransaction.id.desc()).limit(limit).all()

    return {
        "transactions": [
            {
                "id": st.id,
                "medicine_id": st.medicine_id,
                "medicine_name": med.name,
                "batch_number": batch.batch_number if batch else None,
                "transaction_type": st.transaction_type,
                "quantity_change": st.quantity_change,
                "balance_after": st.balance_after,
                "notes": st.notes,
                "transaction_date": st.transaction_date.isoformat(),
            }
            for st, med, batch in rows
        ]
    }
