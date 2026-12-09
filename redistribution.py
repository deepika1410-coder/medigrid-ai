from datetime import date, datetime
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..auth import get_current_user, require_roles
from ..database import get_db
from ..models import (
    Hospital,
    InventoryBatch,
    Medicine,
    MedicineRequest,
    StockTransaction,
    TransferProposal,
    User,
)
from ..services.geospatial import find_eligible_donors, haversine_km
from ..services.intelligence import compute_medicine_intelligence
from ..services.notifications import create_notification

router = APIRouter(prefix="/api/redistribution", tags=["Redistribution Centre"])


class MedicineRequestCreate(BaseModel):
    medicine_id: int
    requested_quantity: float = Field(..., gt=0)


class TransferProposalCreate(BaseModel):
    request_id: int
    donor_hospital_id: int
    batch_id: int
    proposed_quantity: Optional[float] = Field(default=None, gt=0)


class ProposalDecision(BaseModel):
    reason: Optional[str] = None


def _serialize_request(db: Session, req: MedicineRequest) -> dict:
    hosp = db.query(Hospital).filter(Hospital.id == req.requesting_hospital_id).first()
    med = db.query(Medicine).filter(Medicine.id == req.medicine_id).first()
    return {
        "id": req.id,
        "requesting_hospital_id": req.requesting_hospital_id,
        "requesting_hospital_name": hosp.name if hosp else "",
        "medicine_id": req.medicine_id,
        "medicine_name": med.name if med else "",
        "unit": med.unit if med else "",
        "requested_quantity": req.requested_quantity,
        "current_physical_stock": req.current_physical_stock,
        "current_usable_stock": req.current_usable_stock,
        "projected_usable_stock": req.projected_usable_stock,
        "minimum_safety_stock": req.minimum_safety_stock,
        "stock_deficit": req.stock_deficit,
        "priority": req.priority,
        "priority_reason": req.priority_reason,
        "status": req.status,
        "request_date": req.request_date.isoformat(),
    }


def _serialize_proposal(db: Session, p: TransferProposal) -> dict:
    req_h = db.query(Hospital).filter(Hospital.id == p.requesting_hospital_id).first()
    don_h = db.query(Hospital).filter(Hospital.id == p.donor_hospital_id).first()
    med = db.query(Medicine).filter(Medicine.id == p.medicine_id).first()
    return {
        "id": p.id,
        "request_id": p.request_id,
        "requesting_hospital_id": p.requesting_hospital_id,
        "requesting_hospital_name": req_h.name if req_h else "",
        "donor_hospital_id": p.donor_hospital_id,
        "donor_hospital_name": don_h.name if don_h else "",
        "medicine_id": p.medicine_id,
        "medicine_name": med.name if med else "",
        "unit": med.unit if med else "",
        "batch_id": p.batch_id,
        "batch_number": p.batch_number,
        "batch_expiry_date": p.batch_expiry_date.isoformat(),
        "requested_quantity": p.requested_quantity,
        "proposed_quantity": p.proposed_quantity,
        "distance_km": p.distance_km,
        "h3_ring_distance": p.h3_ring_distance,
        "donor_usable_before": p.donor_usable_before,
        "donor_safety_stock": p.donor_safety_stock,
        "donor_usable_after": p.donor_usable_after,
        "request_priority": p.request_priority,
        "recommendation_reason": p.recommendation_reason,
        "status": p.status,
        "reviewed_at": p.reviewed_at.isoformat() if p.reviewed_at else None,
        "completed_at": p.completed_at.isoformat() if p.completed_at else None,
        "created_at": p.created_at.isoformat(),
    }


@router.get("/requests")
def list_medicine_requests(
    scope: str = Query(default="hospital"),  # hospital | all
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(MedicineRequest)
    if scope != "all":
        q = q.filter(MedicineRequest.requesting_hospital_id == current_user.hospital_id)
    reqs = q.order_by(MedicineRequest.request_date.desc(), MedicineRequest.id.desc()).all()
    # Sort so CRITICAL/HIGH float clearly while keeping latest context
    priority_rank = {"CRITICAL": 0, "HIGH": 1, "LOW": 2}
    serialized = [_serialize_request(db, r) for r in reqs]
    serialized.sort(key=lambda x: (priority_rank.get(x["priority"], 3), x["status"] == "FULFILLED"))
    return {"requests": serialized}


@router.post("/requests", status_code=status.HTTP_201_CREATED)
def create_medicine_request(
    payload: MedicineRequestCreate,
    current_user: User = Depends(require_roles("Hospital Admin", "Inventory Manager", "Pharmacy Staff")),
    db: Session = Depends(get_db),
):
    med = db.query(Medicine).filter(Medicine.id == payload.medicine_id).first()
    if not med:
        raise HTTPException(status_code=404, detail="Medicine not found.")

    intel = compute_medicine_intelligence(db, current_user.hospital_id, payload.medicine_id)
    req = MedicineRequest(
        requesting_hospital_id=current_user.hospital_id,
        medicine_id=payload.medicine_id,
        requested_quantity=payload.requested_quantity,
        current_physical_stock=intel["physical_stock"],
        current_usable_stock=intel["usable_stock"],
        projected_usable_stock=intel["projected_usable_stock"],
        minimum_safety_stock=intel["minimum_safety_stock"],
        stock_deficit=intel["stock_deficit"],
        priority=intel["request_priority"],
        priority_reason=intel["priority_reason"],
        status="OPEN",
        requested_by_user_id=current_user.id,
    )
    db.add(req)
    db.flush()

    severity = "CRITICAL" if req.priority == "CRITICAL" else ("HIGH" if req.priority == "HIGH" else "INFO")
    create_notification(
        db,
        hospital_id=current_user.hospital_id,
        category="NEW_REQUEST",
        severity=severity,
        title=f"{req.priority} Request Created: {med.name} ({payload.requested_quantity:.0f} {med.unit})",
        message=req.priority_reason,
        related_entity_type="request",
        related_entity_id=req.id,
        deduplicate_hours=0,
    )

    matching = find_eligible_donors(
        db,
        requesting_hospital_id=current_user.hospital_id,
        medicine_id=payload.medicine_id,
        required_quantity=payload.requested_quantity,
        radius_km=25.0,
    )
    db.commit()
    db.refresh(req)
    return {
        "request": _serialize_request(db, req),
        "matching": matching,
    }


@router.get("/match/{request_id}")
def match_donors_for_request(
    request_id: int,
    radius_km: float = Query(default=25.0, gt=0, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    req = db.query(MedicineRequest).filter(MedicineRequest.id == request_id).first()
    if not req:
        raise HTTPException(status_code=404, detail="Medicine request not found.")
    if req.requesting_hospital_id != current_user.hospital_id:
        raise HTTPException(status_code=403, detail="You can only view donor matches for your own hospital's requests.")

    # Refresh priority based on latest stock
    intel = compute_medicine_intelligence(db, req.requesting_hospital_id, req.medicine_id)
    req.current_physical_stock = intel["physical_stock"]
    req.current_usable_stock = intel["usable_stock"]
    req.projected_usable_stock = intel["projected_usable_stock"]
    req.minimum_safety_stock = intel["minimum_safety_stock"]
    req.stock_deficit = intel["stock_deficit"]
    req.priority = intel["request_priority"]
    req.priority_reason = intel["priority_reason"]
    db.commit()

    matching = find_eligible_donors(
        db,
        requesting_hospital_id=req.requesting_hospital_id,
        medicine_id=req.medicine_id,
        required_quantity=req.requested_quantity,
        radius_km=radius_km,
    )
    return {"request": _serialize_request(db, req), "matching": matching}


@router.get("/proposals")
def list_transfer_proposals(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List incoming (where current hospital is donor) and outgoing (where current hospital is requester) proposals."""
    proposals = (
        db.query(TransferProposal)
        .filter(
            (TransferProposal.requesting_hospital_id == current_user.hospital_id)
            | (TransferProposal.donor_hospital_id == current_user.hospital_id)
        )
        .order_by(TransferProposal.created_at.desc(), TransferProposal.id.desc())
        .all()
    )
    return {
        "incoming_to_approve": [
            _serialize_proposal(db, p) for p in proposals if p.donor_hospital_id == current_user.hospital_id
        ],
        "outgoing_requests": [
            _serialize_proposal(db, p) for p in proposals if p.requesting_hospital_id == current_user.hospital_id
        ],
        "all": [_serialize_proposal(db, p) for p in proposals],
    }


@router.post("/proposals", status_code=status.HTTP_201_CREATED)
def create_transfer_proposal(
    payload: TransferProposalCreate,
    current_user: User = Depends(require_roles("Hospital Admin", "Inventory Manager")),
    db: Session = Depends(get_db),
):
    req = db.query(MedicineRequest).filter(MedicineRequest.id == payload.request_id).first()
    if not req:
        raise HTTPException(status_code=404, detail="Medicine request not found.")
    if req.requesting_hospital_id != current_user.hospital_id:
        raise HTTPException(status_code=403, detail="Only the requesting hospital can create a proposal for this request.")
    if payload.donor_hospital_id == current_user.hospital_id:
        raise HTTPException(status_code=400, detail="Donor hospital must be different from requesting hospital.")

    matching = find_eligible_donors(
        db,
        requesting_hospital_id=req.requesting_hospital_id,
        medicine_id=req.medicine_id,
        required_quantity=req.requested_quantity,
        radius_km=100.0,
    )
    donor_info = next((d for d in matching["donors"] if d["hospital_id"] == payload.donor_hospital_id), None)
    if not donor_info:
        raise HTTPException(
            status_code=400,
            detail="Selected donor hospital has no eligible transferable surplus above its minimum safety stock.",
        )

    batch_info = next((b for b in donor_info["eligible_batches"] if b["batch_id"] == payload.batch_id), None)
    if not batch_info:
        raise HTTPException(status_code=400, detail="Selected batch is not eligible or insufficient at donor hospital.")

    max_allowed = min(req.requested_quantity, donor_info["transferable_surplus"], batch_info["available_quantity"])
    proposed_qty = payload.proposed_quantity if payload.proposed_quantity is not None else min(req.requested_quantity, max_allowed)
    if proposed_qty > max_allowed + 1e-6:
        raise HTTPException(
            status_code=400,
            detail=f"Proposed quantity ({proposed_qty}) exceeds maximum eligible transferable surplus ({max_allowed:.2f}).",
        )

    donor_after = round(donor_info["donor_usable_stock"] - proposed_qty, 2)
    req_hosp = db.query(Hospital).filter(Hospital.id == req.requesting_hospital_id).first()
    don_hosp = db.query(Hospital).filter(Hospital.id == payload.donor_hospital_id).first()
    med = db.query(Medicine).filter(Medicine.id == req.medicine_id).first()

    proposal = TransferProposal(
        request_id=req.id,
        requesting_hospital_id=req.requesting_hospital_id,
        donor_hospital_id=payload.donor_hospital_id,
        medicine_id=req.medicine_id,
        batch_id=batch_info["batch_id"],
        batch_number=batch_info["batch_number"],
        batch_expiry_date=date.fromisoformat(batch_info["expiry_date"]),
        requested_quantity=req.requested_quantity,
        proposed_quantity=round(proposed_qty, 2),
        distance_km=donor_info["distance_km"],
        h3_ring_distance=donor_info["h3_ring_distance"],
        donor_usable_before=donor_info["donor_usable_stock"],
        donor_safety_stock=donor_info["donor_safety_stock"],
        donor_usable_after=donor_after,
        request_priority=req.priority,
        recommendation_reason=donor_info["explanation"],
        status="Pending",
        created_by_user_id=current_user.id,
    )
    db.add(proposal)
    req.status = "PROPOSAL_CREATED"
    db.flush()

    create_notification(
        db,
        hospital_id=payload.donor_hospital_id,
        category="TRANSFER_PROPOSAL",
        severity="HIGH" if req.priority in ("CRITICAL", "HIGH") else "INFO",
        title=f"Transfer Proposal #{proposal.id} from {req_hosp.name}",
        message=(
            f"Requests {proposed_qty:.0f} {med.unit} of {med.name} (Batch {batch_info['batch_number']}, "
            f"{donor_info['distance_km']} km away). Donor retains {donor_after:.0f} (>= {donor_info['donor_safety_stock']:.0f} safety stock)."
        ),
        related_entity_type="proposal",
        related_entity_id=proposal.id,
        deduplicate_hours=0,
    )
    db.commit()
    db.refresh(proposal)
    return _serialize_proposal(db, proposal)


@router.post("/proposals/{proposal_id}/approve")
def approve_transfer_proposal(
    proposal_id: int,
    payload: Optional[ProposalDecision] = None,
    current_user: User = Depends(require_roles("Hospital Admin")),
    db: Session = Depends(get_db),
):
    proposal = db.query(TransferProposal).filter(TransferProposal.id == proposal_id).first()
    if not proposal:
        raise HTTPException(status_code=404, detail="Transfer proposal not found.")
    if proposal.donor_hospital_id != current_user.hospital_id:
        raise HTTPException(status_code=403, detail="Only an authorized Hospital Admin of the donor hospital can approve this proposal.")
    if proposal.status != "Pending":
        raise HTTPException(status_code=400, detail=f"Proposal is already '{proposal.status}' and cannot be approved.")

    # Revalidate donor stock, safety stock, and batch eligibility before approving!
    batch = db.query(InventoryBatch).filter(InventoryBatch.id == proposal.batch_id).first()
    today = date.today()
    if not batch or batch.expiry_date <= today:
        raise HTTPException(status_code=400, detail="Batch is expired or no longer exists; cannot approve.")

    unreserved = round(float(batch.remaining_quantity) - float(batch.reserved_quantity), 2)
    if proposal.proposed_quantity > unreserved + 1e-6:
        raise HTTPException(
            status_code=400,
            detail=f"Revalidation failed: batch {batch.batch_number} only has {unreserved:.2f} unreserved units.",
        )

    donor_intel = compute_medicine_intelligence(db, proposal.donor_hospital_id, proposal.medicine_id, window_days=14)
    effective_baseline = min(donor_intel["usable_stock"], donor_intel["projected_usable_stock"])
    transferable_surplus = max(0.0, effective_baseline - donor_intel["minimum_safety_stock"])
    if proposal.proposed_quantity > transferable_surplus + 1e-6:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Revalidation failed: transferring {proposal.proposed_quantity:.0f} units would breach donor safety stock "
                f"({donor_intel['minimum_safety_stock']:.0f}). Current transferable surplus is {transferable_surplus:.2f}."
            ),
        )

    # Reserve quantity so it cannot be promised to another request
    batch.reserved_quantity = round(float(batch.reserved_quantity) + proposal.proposed_quantity, 2)
    proposal.status = "Approved"
    proposal.donor_usable_before = donor_intel["usable_stock"]
    proposal.donor_usable_after = round(donor_intel["usable_stock"] - proposal.proposed_quantity, 2)
    proposal.reviewed_by_user_id = current_user.id
    proposal.reviewed_at = datetime.utcnow()

    req = db.query(MedicineRequest).filter(MedicineRequest.id == proposal.request_id).first()
    if req:
        req.status = "APPROVED"

    med = db.query(Medicine).filter(Medicine.id == proposal.medicine_id).first()
    don_h = db.query(Hospital).filter(Hospital.id == proposal.donor_hospital_id).first()

    create_notification(
        db,
        hospital_id=proposal.requesting_hospital_id,
        category="PROPOSAL_APPROVED",
        severity="INFO",
        title=f"Transfer Proposal #{proposal.id} Approved",
        message=(
            f"{don_h.name} approved transfer of {proposal.proposed_quantity:.0f} {med.unit} of {med.name} "
            f"(Batch {proposal.batch_number}). Stock is reserved; ready to mark Completed."
        ),
        related_entity_type="proposal",
        related_entity_id=proposal.id,
        deduplicate_hours=0,
    )
    db.commit()
    db.refresh(proposal)
    return _serialize_proposal(db, proposal)


@router.post("/proposals/{proposal_id}/reject")
def reject_transfer_proposal(
    proposal_id: int,
    payload: Optional[ProposalDecision] = None,
    current_user: User = Depends(require_roles("Hospital Admin")),
    db: Session = Depends(get_db),
):
    proposal = db.query(TransferProposal).filter(TransferProposal.id == proposal_id).first()
    if not proposal:
        raise HTTPException(status_code=404, detail="Transfer proposal not found.")
    if proposal.donor_hospital_id != current_user.hospital_id:
        raise HTTPException(status_code=403, detail="Only an authorized Hospital Admin of the donor hospital can reject this proposal.")
    if proposal.status != "Pending":
        raise HTTPException(status_code=400, detail=f"Proposal is already '{proposal.status}'.")

    proposal.status = "Rejected"
    proposal.reviewed_by_user_id = current_user.id
    proposal.reviewed_at = datetime.utcnow()
    if payload and payload.reason:
        proposal.recommendation_reason = f"{proposal.recommendation_reason} | Rejected note: {payload.reason}"

    req = db.query(MedicineRequest).filter(MedicineRequest.id == proposal.request_id).first()
    if req and req.status == "PROPOSAL_CREATED":
        req.status = "OPEN"

    med = db.query(Medicine).filter(Medicine.id == proposal.medicine_id).first()
    don_h = db.query(Hospital).filter(Hospital.id == proposal.donor_hospital_id).first()

    create_notification(
        db,
        hospital_id=proposal.requesting_hospital_id,
        category="PROPOSAL_REJECTED",
        severity="WARNING",
        title=f"Transfer Proposal #{proposal.id} Rejected",
        message=f"{don_h.name} declined transfer of {proposal.proposed_quantity:.0f} {med.unit} of {med.name}.",
        related_entity_type="proposal",
        related_entity_id=proposal.id,
        deduplicate_hours=0,
    )
    db.commit()
    db.refresh(proposal)
    return _serialize_proposal(db, proposal)


@router.post("/proposals/{proposal_id}/complete")
def complete_transfer_proposal(
    proposal_id: int,
    current_user: User = Depends(require_roles("Hospital Admin")),
    db: Session = Depends(get_db),
):
    """
    Simulated transfer completion: atomically updates donor inventory, receiver inventory,
    records StockTransactions for both hospitals while preserving batch traceability, and sends notifications.
    """
    proposal = db.query(TransferProposal).filter(TransferProposal.id == proposal_id).first()
    if not proposal:
        raise HTTPException(status_code=404, detail="Transfer proposal not found.")
    if current_user.hospital_id not in (proposal.donor_hospital_id, proposal.requesting_hospital_id):
        raise HTTPException(status_code=403, detail="Only donor or requesting Hospital Admin can mark transfer completed.")
    if proposal.status != "Approved":
        raise HTTPException(status_code=400, detail="Only an Approved proposal can be marked Completed.")

    donor_batch = db.query(InventoryBatch).filter(InventoryBatch.id == proposal.batch_id).first()
    if not donor_batch or float(donor_batch.remaining_quantity) < proposal.proposed_quantity - 1e-6:
        raise HTTPException(status_code=400, detail="Donor batch stock insufficient to complete transfer.")

    qty = float(proposal.proposed_quantity)

    # 1. Release reservation & deduct donor batch
    donor_batch.reserved_quantity = round(max(0.0, float(donor_batch.reserved_quantity) - qty), 2)
    donor_batch.remaining_quantity = round(float(donor_batch.remaining_quantity) - qty, 2)

    db.add(
        StockTransaction(
            hospital_id=proposal.donor_hospital_id,
            medicine_id=proposal.medicine_id,
            batch_id=donor_batch.id,
            transaction_type="TRANSFER_OUT",
            quantity_change=-qty,
            balance_after=donor_batch.remaining_quantity,
            reference_type="TRANSFER_PROPOSAL",
            reference_id=proposal.id,
            notes=f"Simulated redistribution transfer out to hospital #{proposal.requesting_hospital_id} (Proposal #{proposal.id})",
            performed_by_user_id=current_user.id,
        )
    )

    # 2. Credit receiving hospital batch while preserving original batch traceability & expiry date
    recv_batch_no = f"{proposal.batch_number}-TR{proposal.id}"
    recv_batch = (
        db.query(InventoryBatch)
        .filter(
            InventoryBatch.hospital_id == proposal.requesting_hospital_id,
            InventoryBatch.medicine_id == proposal.medicine_id,
            InventoryBatch.batch_number == recv_batch_no,
        )
        .first()
    )
    if recv_batch:
        recv_batch.remaining_quantity = round(float(recv_batch.remaining_quantity) + qty, 2)
    else:
        days_rem = (proposal.batch_expiry_date - date.today()).days
        recv_batch = InventoryBatch(
            hospital_id=proposal.requesting_hospital_id,
            medicine_id=proposal.medicine_id,
            batch_number=recv_batch_no,
            initial_quantity=qty,
            remaining_quantity=qty,
            reserved_quantity=0.0,
            date_received=date.today(),
            expiry_date=proposal.batch_expiry_date,
            status="NEAR_EXPIRY" if days_rem <= 30 else "ACTIVE",
            unit_cost=donor_batch.unit_cost,
        )
        db.add(recv_batch)
        db.flush()

    db.add(
        StockTransaction(
            hospital_id=proposal.requesting_hospital_id,
            medicine_id=proposal.medicine_id,
            batch_id=recv_batch.id,
            transaction_type="TRANSFER_IN",
            quantity_change=qty,
            balance_after=recv_batch.remaining_quantity,
            reference_type="TRANSFER_PROPOSAL",
            reference_id=proposal.id,
            notes=f"Simulated redistribution transfer in from hospital #{proposal.donor_hospital_id} (Original Batch {proposal.batch_number})",
            performed_by_user_id=current_user.id,
        )
    )

    proposal.status = "Completed"
    proposal.completed_at = datetime.utcnow()

    req = db.query(MedicineRequest).filter(MedicineRequest.id == proposal.request_id).first()
    if req:
        req.status = "FULFILLED"

    med = db.query(Medicine).filter(Medicine.id == proposal.medicine_id).first()
    req_h = db.query(Hospital).filter(Hospital.id == proposal.requesting_hospital_id).first()
    don_h = db.query(Hospital).filter(Hospital.id == proposal.donor_hospital_id).first()

    for hid in (proposal.requesting_hospital_id, proposal.donor_hospital_id):
        create_notification(
            db,
            hospital_id=hid,
            category="TRANSFER_COMPLETED",
            severity="INFO",
            title=f"Simulated Transfer #{proposal.id} Completed",
            message=(
                f"{qty:.0f} {med.unit} of {med.name} (Batch {proposal.batch_number}) transferred from "
                f"{don_h.name} to {req_h.name}. Both hospital inventories updated."
            ),
            related_entity_type="proposal",
            related_entity_id=proposal.id,
            deduplicate_hours=0,
        )

    db.commit()
    db.refresh(proposal)
    return {
        "message": "Simulated transfer completed; both hospital inventories updated.",
        "proposal": _serialize_proposal(db, proposal),
    }
