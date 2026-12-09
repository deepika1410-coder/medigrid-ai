import os
import sys
from datetime import date, timedelta
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.database import Base, get_db
from app.main import app
from app.seed import seed_database


@pytest.fixture()
def client(tmp_path):
    db_path = tmp_path / "test_medigrid.db"
    engine = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    db = TestingSession()
    seed_database(db, force_reset=True)
    db.close()

    def override_get_db():
        s = TestingSession()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def login_as(client: TestClient, email: str) -> dict:
    resp = client.post("/api/auth/login", json={"email": email, "password": "medigrid123"})
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_scenario_a_and_b_and_e_full_redistribution(client: TestClient):
    # Scenario A: Hospital A (Adyar) has 30 units of Meropenem vs 80 safety stock -> CRITICAL
    hdr_a = login_as(client, "admin.adyar@medigrid.demo")
    inv_a = client.get("/api/inventory?search=Meropenem", headers=hdr_a).json()["items"]
    assert len(inv_a) == 1
    mero_a = inv_a[0]
    assert mero_a["physical_stock"] == 30.0
    assert mero_a["usable_stock"] == 30.0
    assert mero_a["minimum_safety_stock"] == 80.0
    assert mero_a["stock_deficit"] >= 50.0
    assert mero_a["request_priority"] == "CRITICAL"

    # Scenario B: Hospital B (T. Nagar) has 120 usable vs 80 safety -> LOW priority if requested
    hdr_b = login_as(client, "admin.tnagar@medigrid.demo")
    inv_b = client.get("/api/inventory?search=Meropenem", headers=hdr_b).json()["items"]
    mero_b = inv_b[0]
    assert mero_b["usable_stock"] == 120.0
    assert mero_b["minimum_safety_stock"] == 80.0
    assert mero_b["request_priority"] == "LOW"

    # Submitting a low-priority request is allowed, NOT rejected, and clearly marked LOW
    low_req = client.post(
        "/api/redistribution/requests",
        json={"medicine_id": mero_b["medicine_id"], "requested_quantity": 20},
        headers=hdr_b,
    )
    assert low_req.status_code == 201
    assert low_req.json()["request"]["priority"] == "LOW"

    # Procurement check at Hospital B for Meropenem must say MONITOR (not PROCUREMENT)
    proc_b = client.get("/api/procurement/recommendations", headers=hdr_b).json()["recommendations"]
    mero_proc_b = next(r for r in proc_b if r["medicine_id"] == mero_b["medicine_id"])
    assert mero_proc_b["decision"] == "MONITOR"

    # Scenario E: Complete Redistribution Workflow using seeded Proposal #1 (Hospital B -> Hospital A for 25 units)
    proposals_b = client.get("/api/redistribution/proposals", headers=hdr_b).json()["incoming_to_approve"]
    pending = next(p for p in proposals_b if p["status"] == "Pending")
    assert pending["proposed_quantity"] == 25.0

    # Hospital A (requester) cannot approve Hospital B's donor proposal (RBAC + hospital isolation)
    forbidden_approve = client.post(f"/api/redistribution/proposals/{pending['id']}/approve", headers=hdr_a)
    assert forbidden_approve.status_code == 403

    # Hospital B Admin approves -> reserves 25 units on donor batch
    approve_res = client.post(f"/api/redistribution/proposals/{pending['id']}/approve", headers=hdr_b)
    assert approve_res.status_code == 200
    assert approve_res.json()["status"] == "Approved"

    # Verify donor usable stock reflects reservation (120 - 25 = 95)
    mero_b_reserved = client.get("/api/inventory?search=Meropenem", headers=hdr_b).json()["items"][0]
    assert mero_b_reserved["reserved_stock"] == 25.0
    assert mero_b_reserved["usable_stock"] == 95.0

    # Complete simulated transfer -> donor physical drops to 95, receiver increases from 30 to 55
    comp_res = client.post(f"/api/redistribution/proposals/{pending['id']}/complete", headers=hdr_b)
    assert comp_res.status_code == 200
    assert comp_res.json()["proposal"]["status"] == "Completed"

    mero_b_after = client.get("/api/inventory?search=Meropenem", headers=hdr_b).json()["items"][0]
    mero_a_after = client.get("/api/inventory?search=Meropenem", headers=hdr_a).json()["items"][0]
    assert mero_b_after["physical_stock"] == 95.0
    assert mero_b_after["reserved_stock"] == 0.0
    assert mero_a_after["physical_stock"] == 55.0
    assert mero_a_after["usable_stock"] == 55.0


def test_scenario_c_and_f_expiry_aware_and_procurement(client: TestClient):
    # Scenario C: Hospital C (Velachery) has Enoxaparin 100 units (40 exp 15d + 60 exp 90d), safety 80
    hdr_c = login_as(client, "admin.velachery@medigrid.demo")
    exp_aware = client.get("/api/intelligence/expiry-aware-min-stock?window_days=30", headers=hdr_c).json()["items"]
    enox = next(i for i in exp_aware if "Enoxaparin" in i["medicine_name"])
    assert enox["physical_stock"] == 100.0
    assert enox["usable_stock"] == 100.0
    assert enox["minimum_safety_stock"] == 80.0
    assert enox["expiry_caused_shortage_risk"] is True
    assert enox["potential_expiry_surplus_in_window"] > 0
    assert enox["projected_usable_stock"] < 80.0

    # Scenario F: No suitable donor for Enoxaparin -> Procurement recommended!
    proc_c = client.get("/api/procurement/recommendations?radius_km=25", headers=hdr_c).json()["recommendations"]
    enox_proc = next(r for r in proc_c if r["medicine_id"] == enox["medicine_id"])
    assert enox_proc["decision"] == "PROCUREMENT"
    assert enox_proc["recommended_quantity"] > 0


def test_scenario_d_donor_eligibility_and_fefo_sales(client: TestClient):
    # Scenario D: Hospital D (Anna Nagar) has 150 Insulin Glargine vs 100 safety -> max 50 transferable
    hdr_a = login_as(client, "admin.adyar@medigrid.demo")
    inv_a = client.get("/api/inventory?search=Insulin", headers=hdr_a).json()["items"][0]

    search = client.post(
        "/api/network/search",
        json={"medicine_id": inv_a["medicine_id"], "required_quantity": 80, "radius_km": 25},
        headers=hdr_a,
    ).json()
    anna = next(d for d in search["donors"] if "Anna Nagar" in d["hospital_name"])
    assert anna["donor_usable_stock"] == 150.0
    assert anna["donor_safety_stock"] == 100.0
    assert anna["transferable_surplus"] == 50.0
    assert anna["recommended_transfer_qty"] == 50.0
    assert anna["donor_stock_after_transfer"] == 100.0

    # FEFO Sale recording at Hospital A (Pharmacy Staff) & negative stock prevention
    hdr_pharm = login_as(client, "pharmacy.adyar@medigrid.demo")
    sale_res = client.post(
        "/api/inventory/sales",
        json={"medicine_id": inv_a["medicine_id"], "quantity": 10},
        headers=hdr_pharm,
    )
    assert sale_res.status_code == 201
    assert sale_res.json()["inventory"]["usable_stock"] == 25.0

    # Attempt to sell more than usable stock -> must fail (prevent negative stock)
    bad_sale = client.post(
        "/api/inventory/sales",
        json={"medicine_id": inv_a["medicine_id"], "quantity": 999},
        headers=hdr_pharm,
    )
    assert bad_sale.status_code == 400
