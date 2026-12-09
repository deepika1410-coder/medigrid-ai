from datetime import date, datetime, timedelta
from typing import Dict, List, Optional, Tuple
import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression
from sqlalchemy.orm import Session

from ..models import (
    ConsumptionHistory,
    Hospital,
    HospitalMedicineSetting,
    InventoryBatch,
    Medicine,
    Supplier,
    TransferProposal,
)


def compute_demand_forecast(
    db: Session,
    hospital_id: int,
    medicine_id: int,
    lookback_days: int = 30,
    reference_date: Optional[date] = None,
) -> Dict:
    """
    Compute moving-average demand forecast and linear trend using Pandas, NumPy,
    and Scikit-learn LinearRegression over the last `lookback_days` of consumption.
    """
    today = reference_date or date.today()
    start_date = today - timedelta(days=lookback_days - 1)

    records = (
        db.query(ConsumptionHistory)
        .filter(
            ConsumptionHistory.hospital_id == hospital_id,
            ConsumptionHistory.medicine_id == medicine_id,
            ConsumptionHistory.recorded_date >= start_date,
            ConsumptionHistory.recorded_date <= today,
        )
        .all()
    )

    date_index = pd.date_range(start=start_date, end=today, freq="D")
    daily_series = pd.Series(0.0, index=date_index)

    for rec in records:
        ts = pd.Timestamp(rec.recorded_date)
        if ts in daily_series.index:
            daily_series.loc[ts] += float(rec.quantity)

    total_consumed = float(daily_series.sum())
    if total_consumed <= 0:
        return {
            "avg_daily_consumption": 0.0,
            "ma_7": 0.0,
            "ma_14": 0.0,
            "ma_30": 0.0,
            "trend_slope": 0.0,
            "total_30d_consumption": 0.0,
            "insufficient_data": True,
            "forecast_note": "Insufficient historical consumption data in the last 30 days; fallback daily rate = 0.0 units/day.",
            "daily_series": [
                {"date": d.strftime("%Y-%m-%d"), "quantity": float(v)}
                for d, v in daily_series.items()
            ],
        }

    ma_7 = float(daily_series.tail(7).mean())
    ma_14 = float(daily_series.tail(14).mean())
    ma_30 = float(daily_series.mean())

    # Weighted moving average favoring recent 7-day and 14-day demand
    weighted_daily = round(0.5 * ma_7 + 0.3 * ma_14 + 0.2 * ma_30, 2)

    # Simple linear trend via scikit-learn for directional insight
    X = np.arange(len(daily_series)).reshape(-1, 1)
    y = daily_series.values
    model = LinearRegression()
    model.fit(X, y)
    slope = round(float(model.coef_[0]), 4)

    return {
        "avg_daily_consumption": weighted_daily,
        "ma_7": round(ma_7, 2),
        "ma_14": round(ma_14, 2),
        "ma_30": round(ma_30, 2),
        "trend_slope": slope,
        "total_30d_consumption": round(total_consumed, 2),
        "insufficient_data": False,
        "forecast_note": (
            f"Weighted moving average (50% 7-day, 30% 14-day, 20% 30-day) = {weighted_daily:.2f} units/day; "
            f"linear trend slope = {slope:+.4f} units/day²."
        ),
        "daily_series": [
            {"date": d.strftime("%Y-%m-%d"), "quantity": round(float(v), 2)}
            for d, v in daily_series.items()
        ],
    }


def simulate_fefo_batches(
    batches: List[InventoryBatch],
    avg_daily_consumption: float,
    window_days: int = 30,
    reference_date: Optional[date] = None,
) -> Dict:
    """
    Simulate FEFO (First Expiry, First Out) consumption day-by-day over `window_days`.
    Determines:
      - expired_stock
      - usable_stock (unexpired minus reserved)
      - projected_usable_stock at end of `window_days`
      - per-batch expected consumption before expiry & potential expiry surplus
    """
    today = reference_date or date.today()
    physical_stock = 0.0
    expired_stock = 0.0
    reserved_stock = 0.0
    usable_stock = 0.0
    near_expiry_stock = 0.0

    active_sim: List[Dict] = []
    batch_results: List[Dict] = []

    sorted_batches = sorted(batches, key=lambda b: b.expiry_date)

    for b in sorted_batches:
        rem = float(b.remaining_quantity or 0.0)
        res = float(b.reserved_quantity or 0.0)
        avail = max(0.0, rem - res)
        days_rem = (b.expiry_date - today).days

        physical_stock += rem
        if days_rem <= 0:
            expired_stock += rem
            batch_results.append(
                {
                    "batch_id": b.id,
                    "batch_number": b.batch_number,
                    "initial_quantity": float(b.initial_quantity),
                    "remaining_quantity": round(rem, 2),
                    "reserved_quantity": round(res, 2),
                    "available_quantity": 0.0,
                    "date_received": b.date_received.isoformat(),
                    "expiry_date": b.expiry_date.isoformat(),
                    "days_remaining": days_rem,
                    "expected_consumption_before_expiry": 0.0,
                    "potential_expiry_surplus": round(rem, 2),
                    "expiry_risk": "EXPIRED",
                    "status": "Expired",
                }
            )
            continue

        reserved_stock += res
        usable_stock += avail
        if days_rem <= window_days:
            near_expiry_stock += avail

        active_sim.append(
            {
                "batch": b,
                "avail_initial": avail,
                "sim_remaining": avail,
                "consumed_in_sim": 0.0,
                "days_rem": days_rem,
                "expired_unused": 0.0,
            }
        )

    # Simulate up to the longest horizon needed to evaluate batch expiry surplus (capped at 365 days)
    max_batch_days = max((item["days_rem"] for item in active_sim), default=0)
    sim_horizon = max(window_days, min(max_batch_days, 365))

    projected_usable_at_window = usable_stock
    min_projected_usable_in_window = usable_stock
    expired_within_window = 0.0

    for day in range(1, sim_horizon + 1):
        # 1. Consume avg_daily_consumption using FEFO across unexpired batches on this day
        demand_left = max(0.0, avg_daily_consumption)
        for item in active_sim:
            if item["days_rem"] >= day and item["sim_remaining"] > 0 and demand_left > 0:
                take = min(item["sim_remaining"], demand_left)
                item["sim_remaining"] -= take
                item["consumed_in_sim"] += take
                demand_left -= take

        # 2. Expire any batch whose shelf life ends on `day`
        for item in active_sim:
            if item["days_rem"] == day and item["sim_remaining"] > 0:
                item["expired_unused"] = item["sim_remaining"]
                if day <= window_days:
                    expired_within_window += item["sim_remaining"]
                item["sim_remaining"] = 0.0

        current_remaining = sum(item["sim_remaining"] for item in active_sim if item["days_rem"] > day)
        if day <= window_days:
            min_projected_usable_in_window = min(min_projected_usable_in_window, current_remaining)
        if day == window_days:
            projected_usable_at_window = current_remaining

    if window_days == 0:
        projected_usable_at_window = usable_stock

    total_expiry_surplus_in_window = 0.0
    for item in active_sim:
        b = item["batch"]
        days_rem = item["days_rem"]
        # Also provide explicit linear formula transparency for batches expiring within 365d
        expected_before_expiry = round(item["consumed_in_sim"], 2)
        if days_rem > 365 and avg_daily_consumption > 0:
            expected_before_expiry = round(min(item["avail_initial"], avg_daily_consumption * days_rem), 2)
        potential_surplus = round(max(0.0, item["avail_initial"] - expected_before_expiry), 2)

        if days_rem <= window_days:
            total_expiry_surplus_in_window += potential_surplus

        if days_rem <= 15 and potential_surplus > 0:
            expiry_risk = "CRITICAL"
        elif days_rem <= 30 and potential_surplus > 0:
            expiry_risk = "HIGH"
        elif days_rem <= window_days:
            expiry_risk = "MEDIUM"
        else:
            expiry_risk = "LOW"

        batch_status = "Near Expiry" if days_rem <= window_days else "Active"
        batch_results.append(
            {
                "batch_id": b.id,
                "batch_number": b.batch_number,
                "initial_quantity": float(b.initial_quantity),
                "remaining_quantity": round(float(b.remaining_quantity), 2),
                "reserved_quantity": round(float(b.reserved_quantity), 2),
                "available_quantity": round(item["avail_initial"], 2),
                "date_received": b.date_received.isoformat(),
                "expiry_date": b.expiry_date.isoformat(),
                "days_remaining": days_rem,
                "expected_consumption_before_expiry": expected_before_expiry,
                "potential_expiry_surplus": potential_surplus,
                "expiry_risk": expiry_risk,
                "status": batch_status,
            }
        )

    return {
        "physical_stock": round(physical_stock, 2),
        "expired_stock": round(expired_stock, 2),
        "reserved_stock": round(reserved_stock, 2),
        "usable_stock": round(usable_stock, 2),
        "near_expiry_stock": round(near_expiry_stock, 2),
        "projected_usable_stock": round(projected_usable_at_window, 2),
        "min_projected_usable_in_window": round(min_projected_usable_in_window, 2),
        "expired_unused_in_window": round(expired_within_window, 2),
        "potential_expiry_surplus_in_window": round(total_expiry_surplus_in_window, 2),
        "batches": batch_results,
    }


def compute_medicine_intelligence(
    db: Session,
    hospital_id: int,
    medicine_id: int,
    window_days: int = 30,
    reference_date: Optional[date] = None,
) -> Dict:
    """
    Authoritative backend intelligence calculation combining:
      - Physical vs Usable vs Projected stock
      - Moving-average demand forecast
      - Minimum safety stock comparison
      - Expiry-aware minimum stock check
      - Days of cover & predicted stockout date
      - Shortage risk & request priority classification
    """
    today = reference_date or date.today()
    hospital = db.query(Hospital).filter(Hospital.id == hospital_id).first()
    medicine = db.query(Medicine).filter(Medicine.id == medicine_id).first()
    setting = (
        db.query(HospitalMedicineSetting)
        .filter(
            HospitalMedicineSetting.hospital_id == hospital_id,
            HospitalMedicineSetting.medicine_id == medicine_id,
        )
        .first()
    )

    min_safety_stock = float(setting.minimum_safety_stock) if setting else 50.0
    lead_time_days = int(setting.lead_time_days) if setting else (medicine.standard_lead_time_days if medicine else 5)
    supplier = db.query(Supplier).filter(Supplier.id == setting.supplier_id).first() if (setting and setting.supplier_id) else None

    batches = (
        db.query(InventoryBatch)
        .filter(
            InventoryBatch.hospital_id == hospital_id,
            InventoryBatch.medicine_id == medicine_id,
        )
        .order_by(InventoryBatch.expiry_date.asc())
        .all()
    )

    forecast = compute_demand_forecast(db, hospital_id, medicine_id, lookback_days=30, reference_date=today)
    avg_daily = forecast["avg_daily_consumption"]
    sim = simulate_fefo_batches(batches, avg_daily, window_days=window_days, reference_date=today)

    # Also compute projected usable stock specifically over supplier lead time
    sim_lead = simulate_fefo_batches(batches, avg_daily, window_days=lead_time_days, reference_date=today)
    projected_after_lead_time = sim_lead["projected_usable_stock"]

    usable_stock = sim["usable_stock"]
    physical_stock = sim["physical_stock"]
    projected_usable = sim["projected_usable_stock"]

    # Days of cover & predicted stockout date (accounting for batch expiries!)
    if avg_daily > 0 and usable_stock > 0:
        # Walk day-by-day to find exact day stock hits 0 under FEFO + expiry
        days_of_cover = _compute_fefo_days_of_cover(batches, avg_daily, today)
        predicted_stockout_date = (today + timedelta(days=int(round(days_of_cover)))).isoformat()
    elif usable_stock <= 0:
        days_of_cover = 0.0
        predicted_stockout_date = today.isoformat()
    else:
        days_of_cover = None
        predicted_stockout_date = None

    # Immediate & projected stock deficits
    immediate_deficit = round(max(0.0, min_safety_stock - usable_stock), 2)
    projected_deficit = round(max(0.0, min_safety_stock - projected_usable), 2)
    stock_deficit = max(immediate_deficit, projected_deficit)

    # Expiry-caused shortage risk: currently meets safety stock, but drops below due to expiry + consumption
    expiry_caused_shortage_risk = (
        usable_stock >= min_safety_stock
        and sim["expired_unused_in_window"] > 0
        and projected_usable < min_safety_stock
    )

    # Risk level & explanation
    if usable_stock <= 0 or usable_stock <= 0.5 * min_safety_stock or (days_of_cover is not None and days_of_cover <= lead_time_days):
        risk_level = "CRITICAL"
        if usable_stock <= 0:
            reason = f"Zero usable stock remaining (physical stock: {physical_stock:.0f}, expired: {sim['expired_stock']:.0f}). Immediate replenishment required."
        elif days_of_cover is not None and days_of_cover <= lead_time_days:
            reason = (
                f"Usable stock ({usable_stock:.0f}) covers only {days_of_cover:.1f} days at {avg_daily:.2f}/day, "
                f"which is within the {lead_time_days}-day supplier lead time and below safety stock ({min_safety_stock:.0f})."
            )
        else:
            reason = (
                f"Usable stock ({usable_stock:.0f}) is critically below 50% of minimum safety stock ({min_safety_stock:.0f}); "
                f"deficit = {immediate_deficit:.0f} units."
            )
    elif usable_stock < min_safety_stock or projected_usable < min_safety_stock:
        risk_level = "HIGH"
        if usable_stock < min_safety_stock:
            reason = (
                f"Usable stock ({usable_stock:.0f}) has fallen below minimum safety stock ({min_safety_stock:.0f}) "
                f"with an immediate deficit of {immediate_deficit:.0f} units."
            )
        else:
            reason = (
                f"Expiry-aware projection drops usable stock from {usable_stock:.0f} to {projected_usable:.0f} "
                f"within {window_days} days ({sim['expired_unused_in_window']:.0f} units projected to expire unused), "
                f"violating minimum safety stock ({min_safety_stock:.0f})."
            )
    elif sim["potential_expiry_surplus_in_window"] > 0 or (days_of_cover is not None and days_of_cover <= lead_time_days * 2.5):
        risk_level = "MEDIUM"
        if sim["potential_expiry_surplus_in_window"] > 0:
            reason = (
                f"{sim['potential_expiry_surplus_in_window']:.0f} units across near-expiry batches may expire unused within "
                f"{window_days} days at current consumption ({avg_daily:.2f}/day)."
            )
        else:
            reason = (
                f"Usable stock ({usable_stock:.0f}) meets safety threshold ({min_safety_stock:.0f}), "
                f"with {days_of_cover:.1f} days of cover remaining."
            )
    else:
        risk_level = "LOW"
        reason = (
            f"Usable stock ({usable_stock:.0f}) and {window_days}-day projected stock ({projected_usable:.0f}) "
            f"comfortably exceed minimum safety stock ({min_safety_stock:.0f})."
        )

    # Stock Status badge
    if physical_stock > 0 and usable_stock <= 0:
        stock_status = "Expired"
    elif risk_level == "CRITICAL":
        stock_status = "Critical"
    elif risk_level == "HIGH":
        stock_status = "Low Stock"
    elif sim["potential_expiry_surplus_in_window"] > 0 or sim["near_expiry_stock"] > 0:
        stock_status = "Near Expiry"
    else:
        stock_status = "Healthy"

    # Request Priority Classification
    if risk_level == "CRITICAL":
        request_priority = "CRITICAL"
        priority_reason = f"CRITICAL PRIORITY: {reason}"
    elif risk_level == "HIGH":
        request_priority = "HIGH"
        priority_reason = f"HIGH PRIORITY: {reason}"
    else:
        request_priority = "LOW"
        priority_reason = (
            f"LOW PRIORITY: Usable stock ({usable_stock:.0f}) and projected stock ({projected_usable:.0f}) "
            f"already meet minimum safety stock ({min_safety_stock:.0f}). Immediate replenishment is not required."
        )

    # Recommended replenishment quantity accounts for lead-time demand + safety target
    target_stock = min_safety_stock + (avg_daily * lead_time_days)
    recommended_replenishment_qty = round(max(0.0, target_stock - projected_after_lead_time), 2)
    if request_priority == "LOW":
        recommended_replenishment_qty = 0.0

    # Pending approved inbound transfers for this hospital & medicine
    pending_approved_inbound = (
        db.query(TransferProposal)
        .filter(
            TransferProposal.requesting_hospital_id == hospital_id,
            TransferProposal.medicine_id == medicine_id,
            TransferProposal.status == "Approved",
        )
        .all()
    )
    inbound_approved_qty = round(sum(float(p.proposed_quantity) for p in pending_approved_inbound), 2)

    last_updated = max((b.updated_at for b in batches), default=None)

    return {
        "hospital_id": hospital_id,
        "hospital_name": hospital.name if hospital else "",
        "medicine_id": medicine_id,
        "medicine_name": medicine.name if medicine else "",
        "generic_name": medicine.generic_name if medicine else "",
        "category": medicine.category if medicine else "",
        "strength": medicine.strength if medicine else "",
        "dosage_form": medicine.dosage_form if medicine else "",
        "unit": medicine.unit if medicine else "",
        "window_days": window_days,
        "minimum_safety_stock": round(min_safety_stock, 2),
        "lead_time_days": lead_time_days,
        "supplier_name": supplier.name if supplier else "Regional Pharma Supply (DEMO)",
        "physical_stock": sim["physical_stock"],
        "expired_stock": sim["expired_stock"],
        "reserved_stock": sim["reserved_stock"],
        "usable_stock": usable_stock,
        "near_expiry_stock": sim["near_expiry_stock"],
        "projected_usable_stock": projected_usable,
        "projected_after_lead_time": round(projected_after_lead_time, 2),
        "inbound_approved_qty": inbound_approved_qty,
        "immediate_deficit": immediate_deficit,
        "projected_deficit": projected_deficit,
        "stock_deficit": round(stock_deficit, 2),
        "avg_daily_consumption": avg_daily,
        "forecast": forecast,
        "days_of_cover": round(days_of_cover, 1) if days_of_cover is not None else None,
        "predicted_stockout_date": predicted_stockout_date,
        "shortage_risk_level": risk_level,
        "stock_status": stock_status,
        "expiry_caused_shortage_risk": expiry_caused_shortage_risk,
        "expired_unused_in_window": sim["expired_unused_in_window"],
        "potential_expiry_surplus_in_window": sim["potential_expiry_surplus_in_window"],
        "request_priority": request_priority,
        "priority_reason": priority_reason,
        "recommended_replenishment_qty": recommended_replenishment_qty,
        "reason": reason,
        "batches": sim["batches"],
        "last_updated": last_updated.isoformat() if last_updated else None,
    }


def _compute_fefo_days_of_cover(
    batches: List[InventoryBatch],
    avg_daily_consumption: float,
    today: date,
) -> float:
    if avg_daily_consumption <= 0:
        return 999.0
    sim_items = []
    for b in sorted(batches, key=lambda x: x.expiry_date):
        days_rem = (b.expiry_date - today).days
        avail = max(0.0, float(b.remaining_quantity or 0.0) - float(b.reserved_quantity or 0.0))
        if days_rem > 0 and avail > 0:
            sim_items.append({"avail": avail, "days_rem": days_rem})
    if not sim_items:
        return 0.0

    day = 0
    while day < 365:
        day += 1
        demand_left = avg_daily_consumption
        for item in sim_items:
            if item["days_rem"] >= day and item["avail"] > 0 and demand_left > 0:
                take = min(item["avail"], demand_left)
                item["avail"] -= take
                demand_left -= take
        if demand_left > 1e-6:
            # Stock ran out during `day`
            fraction = 1.0 - (demand_left / avg_daily_consumption)
            return round((day - 1) + fraction, 1)
        # Expire batches ending on `day`
        for item in sim_items:
            if item["days_rem"] == day:
                item["avail"] = 0.0
        if sum(it["avail"] for it in sim_items if it["days_rem"] > day) <= 0:
            return float(day)
    return 365.0
