from datetime import date, datetime, timedelta
from sqlalchemy.orm import Session

from .auth import hash_password
from .models import (
    ConsumptionHistory,
    Hospital,
    HospitalMedicineSetting,
    InventoryBatch,
    Medicine,
    MedicineRequest,
    MedicineSaleTransaction,
    Notification,
    StockTransaction,
    Supplier,
    TransferProposal,
    User,
)
from .services.geospatial import latlng_to_h3
from .services.intelligence import compute_medicine_intelligence


def seed_database(db: Session, force_reset: bool = False) -> dict:
    """
    Seed MediGrid AI with clearly labeled DEMO DATA centered around Chennai, Tamil Nadu, India.
    Includes all 6 required demonstration scenarios (A through F).
    """
    if not force_reset and db.query(Hospital).count() > 0:
        return {"seeded": False, "message": "Database already contains records."}

    if force_reset:
        for model in (
            Notification,
            TransferProposal,
            MedicineRequest,
            MedicineSaleTransaction,
            ConsumptionHistory,
            StockTransaction,
            InventoryBatch,
            HospitalMedicineSetting,
            User,
            Medicine,
            Supplier,
            Hospital,
        ):
            db.query(model).delete()
        db.commit()

    today = date.today()
    demo_pw_hash = hash_password("medigrid123")

    # 1. Suppliers (DEMO DATA)
    suppliers_data = [
        ("Coromandel Pharma Distributors (DEMO)", "orders@coromandelpharma.demo", "+91-44-2815-0101", "Chennai", 5, 0.96),
        ("BayMed Critical Logistics (DEMO)", "supply@baymed.demo", "+91-44-2499-0202", "Chennai", 4, 0.94),
        ("Southern ColdChain Meds (DEMO)", "coldchain@southernmeds.demo", "+91-44-2621-0303", "Kanchipuram", 6, 0.92),
    ]
    suppliers = []
    for name, email, phone, city, lead, rel in suppliers_data:
        s = Supplier(name=name, contact_email=email, phone=phone, city=city, avg_lead_time_days=lead, reliability_score=rel, is_demo=True)
        db.add(s)
        suppliers.append(s)
    db.flush()

    # 2. 10 Fictional Chennai Hospitals (DEMO DATA)
    hospitals_data = [
        # (name, code, address, lat, lng, bed_capacity)
        ("Adyar Metro General Hospital (DEMO)", "HOSP-A-ADY", "Lattice Bridge Rd, Adyar, Chennai", 13.0067, 80.2571, 420),
        ("T. Nagar Apex Medical Centre (DEMO)", "HOSP-B-TNG", "Venkatanarayana Rd, T. Nagar, Chennai", 13.0418, 80.2341, 380),
        ("Velachery Care Institute (DEMO)", "HOSP-C-VEL", "Velachery Main Rd, Velachery, Chennai", 12.9791, 80.2212, 310),
        ("Anna Nagar Lifeline Hospital (DEMO)", "HOSP-D-ANN", "2nd Avenue, Anna Nagar, Chennai", 13.0850, 80.2101, 450),
        ("Mylapore Heritage Hospital (DEMO)", "HOSP-E-MYL", "Luz Church Rd, Mylapore, Chennai", 13.0339, 80.2676, 260),
        ("Guindy Trauma & Critical Care (DEMO)", "HOSP-F-GND", "GST Road, Guindy, Chennai", 13.0067, 80.2206, 340),
        ("Porur Multi-Speciality Centre (DEMO)", "HOSP-G-POR", "Mount Poonamallee Rd, Porur, Chennai", 13.0382, 80.1565, 500),
        ("Tambaram South Medical Hub (DEMO)", "HOSP-H-TAM", "Grand Southern Trunk Rd, Tambaram, Chennai", 12.9249, 80.1000, 290),
        ("Perambur Civic Hospital (DEMO)", "HOSP-I-PER", "Paper Mills Rd, Perambur, Chennai", 13.1185, 80.2335, 240),
        ("Sholinganallur Coastal Medicity (DEMO)", "HOSP-J-SHL", "OMR Rajiv Gandhi Salai, Sholinganallur, Chennai", 12.9010, 80.2279, 360),
    ]
    hospitals = []
    for name, code, addr, lat, lng, beds in hospitals_data:
        h = Hospital(
            name=name,
            code=code,
            city="Chennai",
            state="Tamil Nadu",
            address=addr,
            latitude=lat,
            longitude=lng,
            h3_index=latlng_to_h3(lat, lng),
            bed_capacity=beds,
            is_demo=True,
        )
        db.add(h)
        hospitals.append(h)
    db.flush()

    hosp_a, hosp_b, hosp_c, hosp_d = hospitals[0], hospitals[1], hospitals[2], hospitals[3]

    # 3. Demo Users
    users_seed = [
        (hosp_a.id, "Dr. Ananya Ramanathan", "admin.adyar@medigrid.demo", "Hospital Admin"),
        (hosp_a.id, "Karthik Subramanian", "pharmacy.adyar@medigrid.demo", "Pharmacy Staff"),
        (hosp_a.id, "Meera Krishnan", "inventory.adyar@medigrid.demo", "Inventory Manager"),
        (hosp_b.id, "Dr. Vikram Sundaram", "admin.tnagar@medigrid.demo", "Hospital Admin"),
        (hosp_b.id, "Priya Natarajan", "pharmacy.tnagar@medigrid.demo", "Pharmacy Staff"),
        (hosp_b.id, "Arjun Venkataraman", "inventory.tnagar@medigrid.demo", "Inventory Manager"),
        (hosp_c.id, "Dr. Kavitha Balaji", "admin.velachery@medigrid.demo", "Hospital Admin"),
        (hosp_c.id, "Suresh Kumar", "pharmacy.velachery@medigrid.demo", "Pharmacy Staff"),
        (hosp_d.id, "Dr. Rajeshwari Iyer", "admin.annanagar@medigrid.demo", "Hospital Admin"),
        (hospitals[4].id, "Dr. Deepak Narayanan", "admin.mylapore@medigrid.demo", "Hospital Admin"),
        (hospitals[5].id, "Dr. Shalini Menon", "admin.guindy@medigrid.demo", "Hospital Admin"),
        (hospitals[6].id, "Dr. Arvind Raj", "admin.porur@medigrid.demo", "Hospital Admin"),
    ]
    users_by_hosp = {}
    for hid, full_name, email, role in users_seed:
        u = User(hospital_id=hid, full_name=full_name, email=email, password_hash=demo_pw_hash, role=role, is_active=True)
        db.add(u)
        users_by_hosp.setdefault(hid, []).append(u)
    db.flush()

    # 4. 22 Essential Medicines
    medicines_data = [
        # Core Scenario Medicines
        ("Meropenem 1g IV", "Meropenem", "Antibiotics", "1g", "Injection Vial", "Vials", 5),               # 0 - Medicine X (Scenarios A, B, E)
        ("Enoxaparin Sodium 40mg", "Enoxaparin", "Anticoagulant", "40mg/0.4mL", "Pre-filled Syringe", "Syringes", 5),  # 1 - Medicine Y (Scenarios C, F)
        ("Insulin Glargine 100 IU", "Insulin Glargine", "Endocrine", "100 IU/mL", "Prefilled Pen", "Pens", 6),          # 2 - Medicine Z (Scenario D)
        # Additional Critical & Essential Hospital Medicines (22 total)
        ("Ceftriaxone 1g IV", "Ceftriaxone", "Antibiotics", "1g", "Injection Vial", "Vials", 4),
        ("Piperacillin-Tazobactam 4.5g", "Piperacillin + Tazobactam", "Antibiotics", "4.5g", "Injection Vial", "Vials", 5),
        ("Vancomycin 500mg IV", "Vancomycin", "Antibiotics", "500mg", "Injection Vial", "Vials", 5),
        ("Norepinephrine 4mg/4mL", "Norepinephrine Bitartrate", "Critical Care", "4mg/4mL", "Ampoule", "Ampoules", 3),
        ("Epinephrine 1mg/mL", "Adrenaline", "Emergency", "1mg/mL", "Ampoule", "Ampoules", 3),
        ("Atropine Sulphate 0.6mg", "Atropine", "Emergency", "0.6mg/mL", "Ampoule", "Ampoules", 4),
        ("Heparin Sodium 5000 IU", "Unfractionated Heparin", "Anticoagulant", "5000 IU/5mL", "Vial", "Vials", 4),
        ("Paracetamol 1g IV", "Acetaminophen", "Analgesic", "1000mg/100mL", "Infusion Bottle", "Bottles", 3),
        ("Pantoprazole 40mg IV", "Pantoprazole", "Gastrointestinal", "40mg", "Injection Vial", "Vials", 4),
        ("Ondansetron 4mg/2mL", "Ondansetron", "Antiemetic", "4mg/2mL", "Ampoule", "Ampoules", 4),
        ("Furosemide 20mg/2mL", "Furosemide", "Cardiovascular", "20mg/2mL", "Ampoule", "Ampoules", 4),
        ("Amiodarone 150mg/3mL", "Amiodarone", "Cardiovascular", "150mg/3mL", "Ampoule", "Ampoules", 5),
        ("Salbutamol Nebuliser 2.5mg", "Albuterol", "Respiratory", "2.5mg/2.5mL", "Respule", "Respules", 4),
        ("Budesonide Respules 0.5mg", "Budesonide", "Respiratory", "0.5mg/2mL", "Respule", "Respules", 5),
        ("Human Albumin 20% 100mL", "Human Albumin", "Critical Care", "20%", "Infusion Bottle", "Bottles", 7),
        ("Ringer Lactate 500mL", "Compound Sodium Lactate", "IV Fluids", "500mL", "IV Bag", "Bags", 3),
        ("Normal Saline 0.9% 500mL", "Sodium Chloride", "IV Fluids", "0.9%", "IV Bag", "Bags", 3),
        ("Metformin SR 500mg", "Metformin", "Endocrine", "500mg", "Tablet Strip (10s)", "Strips", 4),
        ("Atorvastatin 20mg", "Atorvastatin", "Cardiovascular", "20mg", "Tablet Strip (10s)", "Strips", 4),
    ]
    medicines = []
    for name, gen, cat, strength, form, unit, lead in medicines_data:
        m = Medicine(name=name, generic_name=gen, category=cat, strength=strength, dosage_form=form, unit=unit, standard_lead_time_days=lead)
        db.add(m)
        medicines.append(m)
    db.flush()

    med_x = medicines[0]  # Meropenem 1g IV
    med_y = medicines[1]  # Enoxaparin Sodium 40mg
    med_z = medicines[2]  # Insulin Glargine 100 IU

    def add_setting(hosp_id: int, med_id: int, safety: float, lead: int = 5, sup_idx: int = 0):
        s = HospitalMedicineSetting(
            hospital_id=hosp_id,
            medicine_id=med_id,
            minimum_safety_stock=safety,
            supplier_id=suppliers[sup_idx % len(suppliers)].id,
            lead_time_days=lead,
        )
        db.add(s)
        return s

    def add_batch(hosp_id: int, med_id: int, batch_no: str, init_qty: float, rem_qty: float, recv_days_ago: int, exp_days_ahead: int, cost: float = 120.0):
        b = InventoryBatch(
            hospital_id=hosp_id,
            medicine_id=med_id,
            batch_number=batch_no,
            initial_quantity=init_qty,
            remaining_quantity=rem_qty,
            reserved_quantity=0.0,
            date_received=today - timedelta(days=recv_days_ago),
            expiry_date=today + timedelta(days=exp_days_ahead),
            status="EXPIRED" if exp_days_ahead <= 0 else ("NEAR_EXPIRY" if exp_days_ahead <= 30 else "ACTIVE"),
            unit_cost=cost,
        )
        db.add(b)
        db.flush()
        db.add(
            StockTransaction(
                hospital_id=hosp_id,
                medicine_id=med_id,
                batch_id=b.id,
                transaction_type="RECEIPT",
                quantity_change=rem_qty,
                balance_after=rem_qty,
                reference_type="INITIAL_SEED",
                notes=f"Initial demo batch {batch_no}",
                transaction_date=datetime.utcnow() - timedelta(days=recv_days_ago),
            )
        )
        return b

    def add_daily_consumption(hosp_id: int, med_id: int, batch_id: int, daily_qty: float, days: int = 30, with_sales: bool = False, unit_price: float = 180.0):
        if daily_qty <= 0:
            return
        for d in range(days, 0, -1):
            # Mild realistic variation around daily_qty
            factor = 0.85 if d % 3 == 0 else (1.15 if d % 4 == 0 else 1.0)
            q = round(daily_qty * factor, 2)
            rec_day = today - timedelta(days=d - 1)
            db.add(
                ConsumptionHistory(
                    hospital_id=hosp_id,
                    medicine_id=med_id,
                    batch_id=batch_id,
                    quantity=q,
                    recorded_date=rec_day,
                    source="SALE_SYNC" if (with_sales and d % 2 == 0) else "HISTORICAL_SEED",
                    notes="Demo 30-day consumption baseline",
                )
            )
            if with_sales and d % 2 == 0:
                db.add(
                    MedicineSaleTransaction(
                        hospital_id=hosp_id,
                        medicine_id=med_id,
                        batch_id=batch_id,
                        quantity_sold=q,
                        unit_price=unit_price,
                        total_amount=round(q * unit_price, 2),
                        sale_date=rec_day,
                        notes="Pharmacy dispensing sale (DEMO)",
                    )
                )

    # =========================================================================
    # SCENARIO A, B, E: Medicine X (Meropenem 1g IV)
    # =========================================================================
    # Hospital A (Adyar): Physical 30, Safety 80 -> Deficit 50, high demand (6.5/day) -> CRITICAL
    add_setting(hosp_a.id, med_x.id, safety=80, lead=5, sup_idx=0)
    b_ax = add_batch(hosp_a.id, med_x.id, "MER-ADY-2026A", 120, 30, recv_days_ago=25, exp_days_ahead=140, cost=450)
    add_daily_consumption(hosp_a.id, med_x.id, b_ax.id, daily_qty=6.5, days=30, with_sales=True, unit_price=520)

    # Hospital B (T. Nagar): Usable 120, Safety 80 -> Sufficient stock (LOW priority if requested), Surplus for Scenario E!
    add_setting(hosp_b.id, med_x.id, safety=80, lead=5, sup_idx=0)
    b_bx = add_batch(hosp_b.id, med_x.id, "MER-TNG-2026B", 150, 120, recv_days_ago=20, exp_days_ahead=180, cost=450)
    add_daily_consumption(hosp_b.id, med_x.id, b_bx.id, daily_qty=0.8, days=30, with_sales=True, unit_price=520)

    # Mylapore (Hosp E) also has moderate Meropenem surplus (usable 135 vs safety 70)
    add_setting(hospitals[4].id, med_x.id, safety=70, lead=5, sup_idx=1)
    b_ex = add_batch(hospitals[4].id, med_x.id, "MER-MYL-2026C", 160, 135, recv_days_ago=18, exp_days_ahead=160, cost=450)
    add_daily_consumption(hospitals[4].id, med_x.id, b_ex.id, daily_qty=1.2, days=30, with_sales=False)

    # =========================================================================
    # SCENARIO C & F: Medicine Y (Enoxaparin Sodium 40mg)
    # =========================================================================
    # Hospital C (Velachery): Physical 100 = Batch 1 (40 exp in 15d) + Batch 2 (60 exp in 90d), Safety 80!
    add_setting(hosp_c.id, med_y.id, safety=80, lead=5, sup_idx=1)
    b_cy1 = add_batch(hosp_c.id, med_y.id, "ENX-VEL-B1", 60, 40, recv_days_ago=45, exp_days_ahead=15, cost=320)
    b_cy2 = add_batch(hosp_c.id, med_y.id, "ENX-VEL-B2", 60, 60, recv_days_ago=10, exp_days_ahead=90, cost=320)
    add_daily_consumption(hosp_c.id, med_y.id, b_cy1.id, daily_qty=1.5, days=30, with_sales=True, unit_price=390)

    # Scenario F: NO nearby hospital has eligible transferable surplus of Medicine Y!
    # Give nearby hospitals stock <= safety stock OR short expiry (<10 days) so all donors are unsuitable
    for idx, h in enumerate(hospitals):
        if h.id == hosp_c.id:
            continue
        if idx in (0, 1, 4, 5):  # nearby within 10km
            add_setting(h.id, med_y.id, safety=70, lead=5, sup_idx=1)
            if idx == 1:
                # T. Nagar has 85 units vs 70 safety, BUT only expiring in 8 days (unsuitable shelf life < 15d!)
                b = add_batch(h.id, med_y.id, f"ENX-{h.code}-SHORT", 85, 85, 50, 8, 320)
                add_daily_consumption(h.id, med_y.id, b.id, daily_qty=0.5, days=30)
            else:
                b = add_batch(h.id, med_y.id, f"ENX-{h.code}-01", 55, 45, 20, 110, 320)
                add_daily_consumption(h.id, med_y.id, b.id, daily_qty=2.0, days=30)

    # =========================================================================
    # SCENARIO D: Medicine Z (Insulin Glargine 100 IU)
    # =========================================================================
    # Hospital D (Anna Nagar): 150 units usable, Safety 100 -> Eligible transferable surplus = 50 units!
    add_setting(hosp_d.id, med_z.id, safety=100, lead=6, sup_idx=2)
    add_batch(hosp_d.id, med_z.id, "INS-ANN-B1", 70, 70, 15, 95, 580)
    add_batch(hosp_d.id, med_z.id, "INS-ANN-B2", 80, 80, 5, 190, 580)
    # Zero local consumption at depot hospital D so transferable surplus = exact 50 units (documented fallback)

    # Hospital A also low on Insulin Glargine (35 usable vs 80 safety) so Anna Nagar is a donor!
    add_setting(hosp_a.id, med_z.id, safety=80, lead=6, sup_idx=2)
    b_az = add_batch(hosp_a.id, med_z.id, "INS-ADY-01", 80, 35, 30, 120, 580)
    add_daily_consumption(hosp_a.id, med_z.id, b_az.id, daily_qty=3.0, days=30, with_sales=True, unit_price=650)

    # =========================================================================
    # Rich Inventory across remaining 19 medicines & 10 hospitals
    # =========================================================================
    for m_idx, med in enumerate(medicines[3:], start=3):
        for h_idx, hosp in enumerate(hospitals):
            # Distribute medicines across hospitals realistically (each hospital stocks ~14-18 of the 22 meds)
            if (m_idx + h_idx) % 5 == 4 and h_idx >= 4:
                continue

            safety = 60.0 + ((m_idx % 4) * 20.0)
            add_setting(hosp.id, med.id, safety=safety, lead=med.standard_lead_time_days, sup_idx=m_idx)

            # Vary stock conditions: critical, healthy, surplus, near-expiry, expired batch
            pattern = (m_idx * 3 + h_idx) % 6
            if hosp.id == hosp_a.id and m_idx in (3, 6, 10):
                # Make Hospital A have clear demo alerts & healthy items for Dashboard 1
                if m_idx == 3:  # Ceftriaxone: critical + 1 expired batch so physical != usable!
                    add_batch(hosp.id, med.id, f"B-{hosp.code}-{med.id}-EXP", 30, 20, 180, -5, 95)
                    b = add_batch(hosp.id, med.id, f"B-{hosp.code}-{med.id}-A1", 80, 25, 25, 95, 95)
                    add_daily_consumption(hosp.id, med.id, b.id, daily_qty=4.2, days=30, with_sales=True, unit_price=130)
                elif m_idx == 6:  # Norepinephrine: near-expiry surplus
                    b1 = add_batch(hosp.id, med.id, f"B-{hosp.code}-{med.id}-NE", 90, 75, 45, 20, 140)
                    b2 = add_batch(hosp.id, med.id, f"B-{hosp.code}-{med.id}-OK", 80, 80, 10, 180, 140)
                    add_daily_consumption(hosp.id, med.id, b1.id, daily_qty=1.8, days=30, with_sales=True, unit_price=190)
                else:  # Paracetamol: healthy high stock
                    b = add_batch(hosp.id, med.id, f"B-{hosp.code}-{med.id}-H1", 260, 210, 12, 220, 55)
                    add_daily_consumption(hosp.id, med.id, b.id, daily_qty=5.0, days=30, with_sales=True, unit_price=75)
            elif pattern == 0:
                # Critical stock
                qty = max(10.0, safety * 0.35)
                b = add_batch(hosp.id, med.id, f"B-{hosp.code}-{med.id}-C1", qty * 2, qty, 25, 110, 110)
                add_daily_consumption(hosp.id, med.id, b.id, daily_qty=max(1.5, qty / 6.0), days=30, with_sales=(h_idx < 3))
            elif pattern == 1:
                # Strong surplus donor
                qty = safety + 90.0
                b = add_batch(hosp.id, med.id, f"B-{hosp.code}-{med.id}-S1", qty + 20, qty, 15, 200, 110)
                add_daily_consumption(hosp.id, med.id, b.id, daily_qty=1.2, days=30, with_sales=(h_idx < 3))
            elif pattern == 2:
                # Expiry-aware split batches
                b1 = add_batch(hosp.id, med.id, f"B-{hosp.code}-{med.id}-E1", 45, 35, 50, 18, 110)
                add_batch(hosp.id, med.id, f"B-{hosp.code}-{med.id}-E2", 80, 80, 10, 140, 110)
                add_daily_consumption(hosp.id, med.id, b1.id, daily_qty=1.0, days=30)
            else:
                # Healthy stock
                qty = safety * 1.8
                b = add_batch(hosp.id, med.id, f"B-{hosp.code}-{med.id}-H1", qty + 30, qty, 14, 175, 110)
                add_daily_consumption(hosp.id, med.id, b.id, daily_qty=2.0, days=30, with_sales=(h_idx == 0))

    db.flush()

    # =========================================================================
    # Initial Medicine Requests & Transfer Proposal (ready for demo & Scenario E)
    # =========================================================================
    intel_ax = compute_medicine_intelligence(db, hosp_a.id, med_x.id)
    req_ax = MedicineRequest(
        requesting_hospital_id=hosp_a.id,
        medicine_id=med_x.id,
        requested_quantity=45.0,
        current_physical_stock=intel_ax["physical_stock"],
        current_usable_stock=intel_ax["usable_stock"],
        projected_usable_stock=intel_ax["projected_usable_stock"],
        minimum_safety_stock=intel_ax["minimum_safety_stock"],
        stock_deficit=intel_ax["stock_deficit"],
        priority=intel_ax["request_priority"],
        priority_reason=intel_ax["priority_reason"],
        status="PROPOSAL_CREATED",
        requested_by_user_id=users_by_hosp[hosp_a.id][0].id,
        request_date=datetime.utcnow() - timedelta(hours=4),
    )
    db.add(req_ax)
    db.flush()

    # Create a pending Transfer Proposal from Hospital B (T. Nagar) -> Hospital A (Adyar)
    # Note: Hospital B has 120 usable, 80 safety, ~108.8 14d projected -> 25 units safe transfer
    intel_bx = compute_medicine_intelligence(db, hosp_b.id, med_x.id)
    proposal_ab = TransferProposal(
        request_id=req_ax.id,
        requesting_hospital_id=hosp_a.id,
        donor_hospital_id=hosp_b.id,
        medicine_id=med_x.id,
        batch_id=b_bx.id,
        batch_number=b_bx.batch_number,
        batch_expiry_date=b_bx.expiry_date,
        requested_quantity=45.0,
        proposed_quantity=25.0,
        distance_km=4.63,
        h3_ring_distance=2,
        donor_usable_before=intel_bx["usable_stock"],
        donor_safety_stock=intel_bx["minimum_safety_stock"],
        donor_usable_after=round(intel_bx["usable_stock"] - 25.0, 2),
        request_priority=req_ax.priority,
        recommendation_reason=(
            "Scenario E Demo Proposal: Adyar Metro General Hospital is facing critical Meropenem 1g IV shortage "
            "(30 usable vs 80 safety). T. Nagar Apex Medical Centre (4.63 km away) has 120 usable units and can "
            "safely transfer 25 units while retaining 95 units (>= 80 safety stock)."
        ),
        status="Pending",
        created_by_user_id=users_by_hosp[hosp_a.id][0].id,
    )
    db.add(proposal_ab)

    # Also seed a Medicine Request at Hospital C for Scenario C/F (Enoxaparin)
    intel_cy = compute_medicine_intelligence(db, hosp_c.id, med_y.id)
    req_cy = MedicineRequest(
        requesting_hospital_id=hosp_c.id,
        medicine_id=med_y.id,
        requested_quantity=40.0,
        current_physical_stock=intel_cy["physical_stock"],
        current_usable_stock=intel_cy["usable_stock"],
        projected_usable_stock=intel_cy["projected_usable_stock"],
        minimum_safety_stock=intel_cy["minimum_safety_stock"],
        stock_deficit=intel_cy["stock_deficit"],
        priority=intel_cy["request_priority"],
        priority_reason=intel_cy["priority_reason"],
        status="OPEN",
        requested_by_user_id=users_by_hosp[hosp_c.id][0].id,
        request_date=datetime.utcnow() - timedelta(hours=2),
    )
    db.add(req_cy)

    # Seed Initial Notifications
    notifications_seed = [
        (
            hosp_a.id,
            "CRITICAL_STOCK",
            "CRITICAL",
            "Critical Shortage Alert: Meropenem 1g IV",
            "Usable stock is 30 Vials vs 80 Minimum Safety Stock (4.6 days of cover). Redistribution proposal generated from T. Nagar Apex Medical Centre.",
            "medicine",
            med_x.id,
        ),
        (
            hosp_a.id,
            "EXPIRY_ALERT",
            "HIGH",
            "Expired & Near-Expiry Stock Detected: Ceftriaxone 1g IV",
            "20 Vials in an expired batch excluded from usable stock. Remaining usable stock (25 Vials) is below safety stock (80).",
            "medicine",
            medicines[3].id,
        ),
        (
            hosp_a.id,
            "EXPIRY_SURPLUS",
            "WARNING",
            "Potential Expiry Surplus: Norepinephrine 4mg/4mL",
            "Batch expiring in 20 days has projected unused surplus at current consumption. Consider regional redistribution.",
            "medicine",
            medicines[6].id,
        ),
        (
            hosp_b.id,
            "TRANSFER_PROPOSAL",
            "HIGH",
            "Incoming Transfer Proposal #1 Pending Approval",
            "Adyar Metro General Hospital requests 25 Vials of Meropenem 1g IV (Batch MER-TNG-2026B). Donor safety stock remains compliant (95 >= 80).",
            "proposal",
            1,
        ),
        (
            hosp_c.id,
            "EXPIRY_MIN_STOCK_RISK",
            "HIGH",
            "Expiry-Aware Safety Stock Warning: Enoxaparin Sodium 40mg",
            "Physical stock is 100 Syringes, but 40 Syringes expire in 15 days. Projected usable stock drops below 80 safety threshold.",
            "medicine",
            med_y.id,
        ),
    ]
    for hid, cat, sev, title, msg, rel_type, rel_id in notifications_seed:
        db.add(
            Notification(
                hospital_id=hid,
                category=cat,
                severity=sev,
                title=title,
                message=msg,
                related_entity_type=rel_type,
                related_entity_id=rel_id,
            )
        )

    db.commit()
    return {
        "seeded": True,
        "hospitals": len(hospitals),
        "medicines": len(medicines),
        "message": "Seeded Chennai demo healthcare network with Scenarios A-F.",
    }
