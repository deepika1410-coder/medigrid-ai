-- MediGrid AI: PostgreSQL + PostGIS Reference Schema
-- Use this schema when deploying with PostgreSQL 15+ and PostGIS 3+
-- In local development without PostgreSQL, SQLAlchemy automatically manages
-- the equivalent relational schema in SQLite (medigrid_local.db) with Uber H3 + Haversine GPS.

CREATE EXTENSION IF NOT EXISTS postgis;

CREATE TABLE IF NOT EXISTS hospitals (
    id SERIAL PRIMARY KEY,
    name VARCHAR(160) NOT NULL,
    code VARCHAR(32) UNIQUE NOT NULL,
    city VARCHAR(80) NOT NULL DEFAULT 'Chennai',
    state VARCHAR(80) NOT NULL DEFAULT 'Tamil Nadu',
    address VARCHAR(255) NOT NULL,
    latitude DOUBLE PRECISION NOT NULL,
    longitude DOUBLE PRECISION NOT NULL,
    location GEOGRAPHY(POINT, 4326) GENERATED ALWAYS AS (
        ST_SetSRID(ST_MakePoint(longitude, latitude), 4326)::geography
    ) STORED,
    h3_index VARCHAR(24) NOT NULL,
    bed_capacity INTEGER NOT NULL DEFAULT 200,
    is_demo BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_hospitals_location_gist ON hospitals USING GIST (location);
CREATE INDEX IF NOT EXISTS idx_hospitals_h3 ON hospitals (h3_index);

CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    hospital_id INTEGER NOT NULL REFERENCES hospitals(id) ON DELETE CASCADE,
    full_name VARCHAR(120) NOT NULL,
    email VARCHAR(160) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    role VARCHAR(40) NOT NULL CHECK (role IN ('Hospital Admin', 'Pharmacy Staff', 'Inventory Manager')),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS suppliers (
    id SERIAL PRIMARY KEY,
    name VARCHAR(160) NOT NULL,
    contact_email VARCHAR(160) NOT NULL,
    phone VARCHAR(40) NOT NULL,
    city VARCHAR(80) NOT NULL,
    avg_lead_time_days INTEGER NOT NULL DEFAULT 5,
    reliability_score DOUBLE PRECISION NOT NULL DEFAULT 0.94,
    is_demo BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS medicines (
    id SERIAL PRIMARY KEY,
    name VARCHAR(160) NOT NULL,
    generic_name VARCHAR(160) NOT NULL,
    category VARCHAR(80) NOT NULL,
    strength VARCHAR(60) NOT NULL,
    dosage_form VARCHAR(60) NOT NULL,
    unit VARCHAR(40) NOT NULL,
    standard_lead_time_days INTEGER NOT NULL DEFAULT 5,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS hospital_medicine_settings (
    id SERIAL PRIMARY KEY,
    hospital_id INTEGER NOT NULL REFERENCES hospitals(id) ON DELETE CASCADE,
    medicine_id INTEGER NOT NULL REFERENCES medicines(id) ON DELETE CASCADE,
    minimum_safety_stock DOUBLE PRECISION NOT NULL DEFAULT 50,
    supplier_id INTEGER REFERENCES suppliers(id),
    lead_time_days INTEGER NOT NULL DEFAULT 5,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (hospital_id, medicine_id)
);

CREATE TABLE IF NOT EXISTS inventory_batches (
    id SERIAL PRIMARY KEY,
    hospital_id INTEGER NOT NULL REFERENCES hospitals(id) ON DELETE CASCADE,
    medicine_id INTEGER NOT NULL REFERENCES medicines(id) ON DELETE CASCADE,
    batch_number VARCHAR(80) NOT NULL,
    initial_quantity DOUBLE PRECISION NOT NULL,
    remaining_quantity DOUBLE PRECISION NOT NULL CHECK (remaining_quantity >= 0),
    reserved_quantity DOUBLE PRECISION NOT NULL DEFAULT 0 CHECK (reserved_quantity >= 0),
    date_received DATE NOT NULL,
    expiry_date DATE NOT NULL,
    status VARCHAR(32) NOT NULL DEFAULT 'ACTIVE',
    unit_cost DOUBLE PRECISION NOT NULL DEFAULT 0,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (hospital_id, medicine_id, batch_number)
);

CREATE TABLE IF NOT EXISTS stock_transactions (
    id SERIAL PRIMARY KEY,
    hospital_id INTEGER NOT NULL REFERENCES hospitals(id) ON DELETE CASCADE,
    medicine_id INTEGER NOT NULL REFERENCES medicines(id) ON DELETE CASCADE,
    batch_id INTEGER REFERENCES inventory_batches(id) ON DELETE SET NULL,
    transaction_type VARCHAR(32) NOT NULL,
    quantity_change DOUBLE PRECISION NOT NULL,
    balance_after DOUBLE PRECISION NOT NULL,
    reference_type VARCHAR(40),
    reference_id INTEGER,
    notes TEXT,
    performed_by_user_id INTEGER REFERENCES users(id),
    transaction_date TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS consumption_history (
    id SERIAL PRIMARY KEY,
    hospital_id INTEGER NOT NULL REFERENCES hospitals(id) ON DELETE CASCADE,
    medicine_id INTEGER NOT NULL REFERENCES medicines(id) ON DELETE CASCADE,
    batch_id INTEGER REFERENCES inventory_batches(id) ON DELETE SET NULL,
    quantity DOUBLE PRECISION NOT NULL CHECK (quantity > 0),
    recorded_date DATE NOT NULL,
    source VARCHAR(32) NOT NULL DEFAULT 'MANUAL_LOG',
    notes TEXT,
    recorded_by_user_id INTEGER REFERENCES users(id),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS medicine_sales_transactions (
    id SERIAL PRIMARY KEY,
    hospital_id INTEGER NOT NULL REFERENCES hospitals(id) ON DELETE CASCADE,
    medicine_id INTEGER NOT NULL REFERENCES medicines(id) ON DELETE CASCADE,
    batch_id INTEGER NOT NULL REFERENCES inventory_batches(id) ON DELETE RESTRICT,
    quantity_sold DOUBLE PRECISION NOT NULL CHECK (quantity_sold > 0),
    unit_price DOUBLE PRECISION NOT NULL DEFAULT 0,
    total_amount DOUBLE PRECISION NOT NULL DEFAULT 0,
    sale_date DATE NOT NULL,
    recorded_by_user_id INTEGER REFERENCES users(id),
    notes TEXT,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS medicine_requests (
    id SERIAL PRIMARY KEY,
    requesting_hospital_id INTEGER NOT NULL REFERENCES hospitals(id) ON DELETE CASCADE,
    medicine_id INTEGER NOT NULL REFERENCES medicines(id) ON DELETE CASCADE,
    requested_quantity DOUBLE PRECISION NOT NULL CHECK (requested_quantity > 0),
    current_physical_stock DOUBLE PRECISION NOT NULL,
    current_usable_stock DOUBLE PRECISION NOT NULL,
    projected_usable_stock DOUBLE PRECISION NOT NULL,
    minimum_safety_stock DOUBLE PRECISION NOT NULL,
    stock_deficit DOUBLE PRECISION NOT NULL,
    priority VARCHAR(20) NOT NULL CHECK (priority IN ('CRITICAL', 'HIGH', 'LOW')),
    priority_reason TEXT NOT NULL,
    status VARCHAR(32) NOT NULL DEFAULT 'OPEN',
    requested_by_user_id INTEGER REFERENCES users(id),
    request_date TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS transfer_proposals (
    id SERIAL PRIMARY KEY,
    request_id INTEGER NOT NULL REFERENCES medicine_requests(id) ON DELETE CASCADE,
    requesting_hospital_id INTEGER NOT NULL REFERENCES hospitals(id),
    donor_hospital_id INTEGER NOT NULL REFERENCES hospitals(id),
    medicine_id INTEGER NOT NULL REFERENCES medicines(id),
    batch_id INTEGER NOT NULL REFERENCES inventory_batches(id),
    batch_number VARCHAR(80) NOT NULL,
    batch_expiry_date DATE NOT NULL,
    requested_quantity DOUBLE PRECISION NOT NULL,
    proposed_quantity DOUBLE PRECISION NOT NULL CHECK (proposed_quantity > 0),
    distance_km DOUBLE PRECISION NOT NULL,
    h3_ring_distance INTEGER NOT NULL DEFAULT 0,
    donor_usable_before DOUBLE PRECISION NOT NULL,
    donor_safety_stock DOUBLE PRECISION NOT NULL,
    donor_usable_after DOUBLE PRECISION NOT NULL,
    request_priority VARCHAR(20) NOT NULL,
    recommendation_reason TEXT NOT NULL,
    status VARCHAR(24) NOT NULL DEFAULT 'Pending' CHECK (status IN ('Pending', 'Approved', 'Rejected', 'Completed')),
    created_by_user_id INTEGER REFERENCES users(id),
    reviewed_by_user_id INTEGER REFERENCES users(id),
    reviewed_at TIMESTAMP,
    completed_at TIMESTAMP,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS notifications (
    id SERIAL PRIMARY KEY,
    hospital_id INTEGER NOT NULL REFERENCES hospitals(id) ON DELETE CASCADE,
    user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
    category VARCHAR(40) NOT NULL,
    severity VARCHAR(20) NOT NULL DEFAULT 'INFO',
    title VARCHAR(180) NOT NULL,
    message TEXT NOT NULL,
    related_entity_type VARCHAR(40),
    related_entity_id INTEGER,
    is_read BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
