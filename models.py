from datetime import datetime, date
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship
from .database import Base


class Hospital(Base):
    __tablename__ = "hospitals"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(160), nullable=False)
    code = Column(String(32), unique=True, nullable=False, index=True)
    city = Column(String(80), nullable=False, default="Chennai")
    state = Column(String(80), nullable=False, default="Tamil Nadu")
    address = Column(String(255), nullable=False)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    h3_index = Column(String(24), nullable=False, index=True)
    bed_capacity = Column(Integer, nullable=False, default=200)
    is_demo = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)

    users = relationship("User", back_populates="hospital")
    batches = relationship("InventoryBatch", back_populates="hospital")
    medicine_settings = relationship("HospitalMedicineSetting", back_populates="hospital")


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    hospital_id = Column(Integer, ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=False, index=True)
    full_name = Column(String(120), nullable=False)
    email = Column(String(160), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(40), nullable=False)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)

    hospital = relationship("Hospital", back_populates="users")


class Supplier(Base):
    __tablename__ = "suppliers"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(160), nullable=False)
    contact_email = Column(String(160), nullable=False)
    phone = Column(String(40), nullable=False)
    city = Column(String(80), nullable=False)
    avg_lead_time_days = Column(Integer, nullable=False, default=5)
    reliability_score = Column(Float, nullable=False, default=0.94)
    is_demo = Column(Boolean, nullable=False, default=True)


class Medicine(Base):
    __tablename__ = "medicines"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(160), nullable=False, index=True)
    generic_name = Column(String(160), nullable=False)
    category = Column(String(80), nullable=False, index=True)
    strength = Column(String(60), nullable=False)
    dosage_form = Column(String(60), nullable=False)
    unit = Column(String(40), nullable=False)
    standard_lead_time_days = Column(Integer, nullable=False, default=5)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)

    batches = relationship("InventoryBatch", back_populates="medicine")
    hospital_settings = relationship("HospitalMedicineSetting", back_populates="medicine")


class HospitalMedicineSetting(Base):
    __tablename__ = "hospital_medicine_settings"
    __table_args__ = (
        UniqueConstraint("hospital_id", "medicine_id", name="uq_hospital_medicine"),
    )

    id = Column(Integer, primary_key=True, index=True)
    hospital_id = Column(Integer, ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=False, index=True)
    medicine_id = Column(Integer, ForeignKey("medicines.id", ondelete="CASCADE"), nullable=False, index=True)
    minimum_safety_stock = Column(Float, nullable=False, default=50.0)
    supplier_id = Column(Integer, ForeignKey("suppliers.id"), nullable=True)
    lead_time_days = Column(Integer, nullable=False, default=5)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    hospital = relationship("Hospital", back_populates="medicine_settings")
    medicine = relationship("Medicine", back_populates="hospital_settings")
    supplier = relationship("Supplier")


class InventoryBatch(Base):
    __tablename__ = "inventory_batches"
    __table_args__ = (
        UniqueConstraint("hospital_id", "medicine_id", "batch_number", name="uq_hospital_med_batch"),
        CheckConstraint("remaining_quantity >= 0", name="ck_batch_remaining_non_negative"),
        CheckConstraint("reserved_quantity >= 0", name="ck_batch_reserved_non_negative"),
    )

    id = Column(Integer, primary_key=True, index=True)
    hospital_id = Column(Integer, ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=False, index=True)
    medicine_id = Column(Integer, ForeignKey("medicines.id", ondelete="CASCADE"), nullable=False, index=True)
    batch_number = Column(String(80), nullable=False, index=True)
    initial_quantity = Column(Float, nullable=False)
    remaining_quantity = Column(Float, nullable=False)
    reserved_quantity = Column(Float, nullable=False, default=0.0)
    date_received = Column(Date, nullable=False, default=date.today)
    expiry_date = Column(Date, nullable=False, index=True)
    status = Column(String(32), nullable=False, default="ACTIVE")
    unit_cost = Column(Float, nullable=False, default=0.0)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    hospital = relationship("Hospital", back_populates="batches")
    medicine = relationship("Medicine", back_populates="batches")


class StockTransaction(Base):
    __tablename__ = "stock_transactions"

    id = Column(Integer, primary_key=True, index=True)
    hospital_id = Column(Integer, ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=False, index=True)
    medicine_id = Column(Integer, ForeignKey("medicines.id", ondelete="CASCADE"), nullable=False, index=True)
    batch_id = Column(Integer, ForeignKey("inventory_batches.id", ondelete="SET NULL"), nullable=True)
    transaction_type = Column(String(32), nullable=False)
    quantity_change = Column(Float, nullable=False)
    balance_after = Column(Float, nullable=False)
    reference_type = Column(String(40), nullable=True)
    reference_id = Column(Integer, nullable=True)
    notes = Column(Text, nullable=True)
    performed_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    transaction_date = Column(DateTime, nullable=False, default=datetime.utcnow, index=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)


class ConsumptionHistory(Base):
    __tablename__ = "consumption_history"

    id = Column(Integer, primary_key=True, index=True)
    hospital_id = Column(Integer, ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=False, index=True)
    medicine_id = Column(Integer, ForeignKey("medicines.id", ondelete="CASCADE"), nullable=False, index=True)
    batch_id = Column(Integer, ForeignKey("inventory_batches.id", ondelete="SET NULL"), nullable=True)
    quantity = Column(Float, nullable=False)
    recorded_date = Column(Date, nullable=False, index=True)
    source = Column(String(32), nullable=False, default="MANUAL_LOG")
    notes = Column(Text, nullable=True)
    recorded_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)


class MedicineSaleTransaction(Base):
    __tablename__ = "medicine_sales_transactions"

    id = Column(Integer, primary_key=True, index=True)
    hospital_id = Column(Integer, ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=False, index=True)
    medicine_id = Column(Integer, ForeignKey("medicines.id", ondelete="CASCADE"), nullable=False, index=True)
    batch_id = Column(Integer, ForeignKey("inventory_batches.id", ondelete="RESTRICT"), nullable=False)
    quantity_sold = Column(Float, nullable=False)
    unit_price = Column(Float, nullable=False, default=0.0)
    total_amount = Column(Float, nullable=False, default=0.0)
    sale_date = Column(Date, nullable=False, index=True)
    recorded_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)


class MedicineRequest(Base):
    __tablename__ = "medicine_requests"

    id = Column(Integer, primary_key=True, index=True)
    requesting_hospital_id = Column(Integer, ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=False, index=True)
    medicine_id = Column(Integer, ForeignKey("medicines.id", ondelete="CASCADE"), nullable=False, index=True)
    requested_quantity = Column(Float, nullable=False)
    current_physical_stock = Column(Float, nullable=False)
    current_usable_stock = Column(Float, nullable=False)
    projected_usable_stock = Column(Float, nullable=False)
    minimum_safety_stock = Column(Float, nullable=False)
    stock_deficit = Column(Float, nullable=False)
    priority = Column(String(20), nullable=False)
    priority_reason = Column(Text, nullable=False)
    status = Column(String(32), nullable=False, default="OPEN")
    requested_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    request_date = Column(DateTime, nullable=False, default=datetime.utcnow, index=True)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)


class TransferProposal(Base):
    __tablename__ = "transfer_proposals"

    id = Column(Integer, primary_key=True, index=True)
    request_id = Column(Integer, ForeignKey("medicine_requests.id", ondelete="CASCADE"), nullable=False, index=True)
    requesting_hospital_id = Column(Integer, ForeignKey("hospitals.id"), nullable=False, index=True)
    donor_hospital_id = Column(Integer, ForeignKey("hospitals.id"), nullable=False, index=True)
    medicine_id = Column(Integer, ForeignKey("medicines.id"), nullable=False, index=True)
    batch_id = Column(Integer, ForeignKey("inventory_batches.id"), nullable=False)
    batch_number = Column(String(80), nullable=False)
    batch_expiry_date = Column(Date, nullable=False)
    requested_quantity = Column(Float, nullable=False)
    proposed_quantity = Column(Float, nullable=False)
    distance_km = Column(Float, nullable=False)
    h3_ring_distance = Column(Integer, nullable=False, default=0)
    donor_usable_before = Column(Float, nullable=False)
    donor_safety_stock = Column(Float, nullable=False)
    donor_usable_after = Column(Float, nullable=False)
    request_priority = Column(String(20), nullable=False)
    recommendation_reason = Column(Text, nullable=False)
    status = Column(String(24), nullable=False, default="Pending", index=True)
    created_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    reviewed_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    reviewed_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True, index=True)
    hospital_id = Column(Integer, ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=True)
    category = Column(String(40), nullable=False)
    severity = Column(String(20), nullable=False, default="INFO")
    title = Column(String(180), nullable=False)
    message = Column(Text, nullable=False)
    related_entity_type = Column(String(40), nullable=True)
    related_entity_id = Column(Integer, nullable=True)
    is_read = Column(Boolean, nullable=False, default=False, index=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow, index=True)
