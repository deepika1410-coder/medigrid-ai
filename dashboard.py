from datetime import date, timedelta
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..auth import get_current_user
from ..database import get_db
from ..models import (
    ConsumptionHistory,
    Hospital,
    HospitalMedicineSetting,
    InventoryBatch,
    Medicine,
    MedicineRequest,
    MedicineSaleTransaction,
    StockTransaction,
    TransferProposal,
    User,
)
from ..services.geospatial import find_eligible_donors
from ..services.intelligence import compute_medicine_intelligence

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard & Reports"])


@router.get("/overview")
def get_hospital_overview(
    window_days: int = Query(default=30, ge=7, le=180),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    hospital_id = current_user.hospital_id
    today = date.today()

    total_hospitals = db.query(Hospital).count()

    b_ids = {r[0] for r in db.query(InventoryBatch.medicine_id).filter(InventoryBatch.hospital_id == hospital_id).distinct().all()}
    s_ids = {r[0] for r in db.query(HospitalMedicineSetting.medicine_id).filter(HospitalMedicineSetting.hospital_id == hospital_id).distinct().all()}
    med_ids = sorted(b_ids | s_ids)

    intels = [compute_medicine_intelligence(db, hospital_id, mid, window_days=window_days) for mid in med_ids]

    critical_alerts = [i for i in intels if i["shortage_risk_level"] == "CRITICAL"]
    near_expiry_count = sum(1 for i in intels if i["near_expiry_stock"] > 0)
    pending_proposals = (
        db.query(TransferProposal)
        .filter(
            (TransferProposal.requesting_hospital_id == hospital_id) | (TransferProposal.donor_hospital_id == hospital_id),
            TransferProposal.status == "Pending",
        )
        .count()
    )

    # Inventory Health Breakdown
    healthy_count = sum(1 for i in intels if i["stock_status"] == "Healthy")
    low_count = sum(1 for i in intels if i["stock_status"] == "Low Stock")
    critical_count = sum(1 for i in intels if i["stock_status"] == "Critical")
    near_expiry_meds = sum(1 for i in intels if i["stock_status"] == "Near Expiry")
    expired_meds = sum(1 for i in intels if i["expired_stock"] > 0)
    below_min_now = sum(1 for i in intels if i["usable_stock"] < i["minimum_safety_stock"])
    projected_violations = sum(1 for i in intels if i["projected_usable_stock"] < i["minimum_safety_stock"])

    total_physical_units = round(sum(i["physical_stock"] for i in intels), 2)
    total_usable_units = round(sum(i["usable_stock"] for i in intels), 2)
    total_expired_units = round(sum(i["expired_stock"] for i in intels), 2)

    # Demand & Sales Trend over last 14 days
    start_14 = today - timedelta(days=13)
    cons_rows = (
        db.query(ConsumptionHistory)
        .filter(ConsumptionHistory.hospital_id == hospital_id, ConsumptionHistory.recorded_date >= start_14)
        .all()
    )
    sales_rows = (
        db.query(MedicineSaleTransaction)
        .filter(MedicineSaleTransaction.hospital_id == hospital_id, MedicineSaleTransaction.sale_date >= start_14)
        .all()
    )
    trend_map = {}
    for d_off in range(14):
        d_str = (start_14 + timedelta(days=d_off)).isoformat()
        trend_map[d_str] = {"date": d_str, "consumption": 0.0, "sales": 0.0}
    for c in cons_rows:
        k = c.recorded_date.isoformat()
        if k in trend_map:
            trend_map[k]["consumption"] = round(trend_map[k]["consumption"] + float(c.quantity), 2)
    for s in sales_rows:
        k = s.sale_date.isoformat()
        if k in trend_map:
            trend_map[k]["sales"] = round(trend_map[k]["sales"] + float(s.quantity_sold), 2)

    # Recent Activities (Stock Transactions, Requests, Proposals)
    tx_rows = (
        db.query(StockTransaction, Medicine)
        .join(Medicine, StockTransaction.medicine_id == Medicine.id)
        .filter(StockTransaction.hospital_id == hospital_id)
        .order_by(StockTransaction.transaction_date.desc(), StockTransaction.id.desc())
        .limit(8)
        .all()
    )
    activities = [
        {
            "id": f"tx-{tx.id}",
            "type": tx.transaction_type,
            "title": f"{tx.transaction_type}: {med.name} ({tx.quantity_change:+.0f} {med.unit})",
            "detail": tx.notes or "",
            "timestamp": tx.transaction_date.isoformat(),
        }
        for tx, med in tx_rows
    ]

    prop_rows = (
        db.query(TransferProposal, Medicine)
        .join(Medicine, TransferProposal.medicine_id == Medicine.id)
        .filter(
            (TransferProposal.requesting_hospital_id == hospital_id) | (TransferProposal.donor_hospital_id == hospital_id)
        )
        .order_by(TransferProposal.created_at.desc())
        .limit(5)
        .all()
    )
    for p, med in prop_rows:
        activities.append(
            {
                "id": f"prop-{p.id}",
                "type": f"PROPOSAL_{p.status.upper()}",
                "title": f"Transfer Proposal #{p.id} ({p.status}): {med.name} ({p.proposed_quantity:.0f} {med.unit})",
                "detail": p.recommendation_reason[:140] + "...",
                "timestamp": (p.completed_at or p.reviewed_at or p.created_at).isoformat(),
            }
        )
    activities.sort(key=lambda a: a["timestamp"], reverse=True)

    # Redistribution Opportunities for critical/high medicines
    opportunities = []
    for item in sorted(intels, key=lambda x: (x["shortage_risk_level"] != "CRITICAL", -x["stock_deficit"])):
        if item["shortage_risk_level"] in ("CRITICAL", "HIGH"):
            match = find_eligible_donors(
                db, hospital_id, item["medicine_id"], required_quantity=max(item["stock_deficit"], 20.0), radius_km=25.0
            )
            for donor in match["donors"][:2]:
                opportunities.append(
                    {
                        "medicine_id": item["medicine_id"],
                        "medicine_name": item["medicine_name"],
                        "unit": item["unit"],
                        "requester_deficit": item["stock_deficit"],
                        "donor_hospital_id": donor["hospital_id"],
                        "donor_hospital_name": donor["hospital_name"],
                        "transferable_quantity": donor["transferable_surplus"],
                        "recommended_quantity": donor["recommended_transfer_qty"],
                        "expiry_date": donor["primary_batch"]["expiry_date"],
                        "expiry_suitability": donor["expiry_suitability"],
                        "distance_km": donor["distance_km"],
                    }
                )
        if len(opportunities) >= 6:
            break

    # Minimum Stock Monitoring breakdown
    min_stock_monitoring = {
        "below_minimum_now": [
            {
                "medicine_id": i["medicine_id"],
                "medicine_name": i["medicine_name"],
                "usable_stock": i["usable_stock"],
                "physical_stock": i["physical_stock"],
                "minimum_safety_stock": i["minimum_safety_stock"],
                "stock_deficit": i["stock_deficit"],
                "unit": i["unit"],
            }
            for i in intels
            if i["usable_stock"] < i["minimum_safety_stock"]
        ],
        "projected_violations": [
            {
                "medicine_id": i["medicine_id"],
                "medicine_name": i["medicine_name"],
                "usable_stock": i["usable_stock"],
                "projected_usable_stock": i["projected_usable_stock"],
                "minimum_safety_stock": i["minimum_safety_stock"],
                "expired_unused_in_window": i["expired_unused_in_window"],
                "unit": i["unit"],
            }
            for i in intels
            if i["usable_stock"] >= i["minimum_safety_stock"] and i["projected_usable_stock"] < i["minimum_safety_stock"]
        ],
        "sufficient_stock": [
            {
                "medicine_id": i["medicine_id"],
                "medicine_name": i["medicine_name"],
                "usable_stock": i["usable_stock"],
                "projected_usable_stock": i["projected_usable_stock"],
                "minimum_safety_stock": i["minimum_safety_stock"],
                "unit": i["unit"],
            }
            for i in intels
            if i["usable_stock"] >= i["minimum_safety_stock"] and i["projected_usable_stock"] >= i["minimum_safety_stock"]
        ],
    }

    return {
        "kpis": {
            "total_hospitals": total_hospitals,
            "total_medicines_tracked": len(intels),
            "critical_shortage_alerts": len(critical_alerts),
            "medicines_approaching_expiry": near_expiry_count,
            "pending_redistribution_proposals": pending_proposals,
        },
        "inventory_health": {
            "healthy_stock": healthy_count,
            "low_stock": low_count,
            "critical_stock": critical_count,
            "near_expiry_stock": near_expiry_meds,
            "medicines_with_expired_batches": expired_meds,
            "below_minimum_safety_stock": below_min_now,
            "projected_minimum_stock_violations": projected_violations,
            "total_physical_units": total_physical_units,
            "total_usable_units": total_usable_units,
            "total_expired_units": total_expired_units,
        },
        "critical_alerts": [
            {
                "medicine_id": i["medicine_id"],
                "medicine_name": i["medicine_name"],
                "unit": i["unit"],
                "usable_stock": i["usable_stock"],
                "physical_stock": i["physical_stock"],
                "minimum_safety_stock": i["minimum_safety_stock"],
                "days_remaining": i["days_of_cover"],
                "predicted_stockout_date": i["predicted_stockout_date"],
                "severity": i["shortage_risk_level"],
                "reason": i["reason"],
            }
            for i in sorted(intels, key=lambda x: (x["shortage_risk_level"] != "CRITICAL", x["shortage_risk_level"] != "HIGH"))
            if i["shortage_risk_level"] in ("CRITICAL", "HIGH")
        ],
        "demand_trend": list(trend_map.values()),
        "recent_activities": activities[:10],
        "redistribution_opportunities": opportunities,
        "minimum_stock_monitoring": min_stock_monitoring,
    }


@router.get("/reports")
def get_analytics_reports(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Summary analytics for Reports page."""
    hospital_id = current_user.hospital_id
    b_ids = {r[0] for r in db.query(InventoryBatch.medicine_id).filter(InventoryBatch.hospital_id == hospital_id).distinct().all()}
    s_ids = {r[0] for r in db.query(HospitalMedicineSetting.medicine_id).filter(HospitalMedicineSetting.hospital_id == hospital_id).distinct().all()}
    med_ids = sorted(b_ids | s_ids)

    intels = [compute_medicine_intelligence(db, hospital_id, mid, window_days=30) for mid in med_ids]

    category_breakdown = {}
    for i in intels:
        cat = i["category"]
        entry = category_breakdown.setdefault(cat, {"category": cat, "physical": 0.0, "usable": 0.0, "safety": 0.0, "count": 0})
        entry["physical"] = round(entry["physical"] + i["physical_stock"], 2)
        entry["usable"] = round(entry["usable"] + i["usable_stock"], 2)
        entry["safety"] = round(entry["safety"] + i["minimum_safety_stock"], 2)
        entry["count"] += 1

    proposals = (
        db.query(TransferProposal)
        .filter(
            (TransferProposal.requesting_hospital_id == hospital_id) | (TransferProposal.donor_hospital_id == hospital_id)
        )
        .all()
    )
    proposal_stats = {
        "Pending": sum(1 for p in proposals if p.status == "Pending"),
        "Approved": sum(1 for p in proposals if p.status == "Approved"),
        "Completed": sum(1 for p in proposals if p.status == "Completed"),
        "Rejected": sum(1 for p in proposals if p.status == "Rejected"),
        "total_units_redistributed": round(sum(float(p.proposed_quantity) for p in proposals if p.status == "Completed"), 2),
    }

    sales = (
        db.query(MedicineSaleTransaction)
        .filter(MedicineSaleTransaction.hospital_id == hospital_id)
        .all()
    )
    total_sales_units = round(sum(float(s.quantity_sold) for s in sales), 2)
    total_sales_revenue = round(sum(float(s.total_amount) for s in sales), 2)

    return {
        "category_breakdown": list(category_breakdown.values()),
        "proposal_stats": proposal_stats,
        "sales_summary": {
            "total_transactions": len(sales),
            "total_units_sold": total_sales_units,
            "total_revenue_inr": total_sales_revenue,
        },
        "inventory_snapshot": intels,
    }
