# app/models/billing_model.py
from sqlalchemy import Column, String, Float, Integer
from sqlalchemy.dialects.postgresql import JSONB
from app.db import Base

class BillingProfile(Base):
    __tablename__ = "billing_profiles"

    id = Column(Integer, primary_key=True, index=True)
    business_name = Column(String, nullable=False)
    data_source_url = Column(String, nullable=True)

    # From Company Info
    from_legal_name = Column(String, nullable=False)
    from_billing_email = Column(String, nullable=False)
    from_phone_number = Column(String, nullable=True)
    from_gst_number = Column(String, nullable=True)
    from_billing_address = Column(String, nullable=False)

    # Client Info
    client_name = Column(String, nullable=False)
    client_billing_email = Column(String, nullable=False)
    client_phone_number = Column(String, nullable=True)
    client_gst_number = Column(String, nullable=True)
    client_billing_address = Column(String, nullable=False)

    # Billing details
    billing_policy = Column(String, nullable=False)  # usage_based, per_record, whole, tiered
    rate_per_unit = Column(Float, nullable=False)
    maintenance_charges = Column(Float, default=0.0)
    
    # NEW: Configuration fields for generic billing
    data_type = Column(String, default='generic')  # call_logs, transactions, units_sold, etc.
    field_mapping = Column(JSONB, nullable=True)  # {"billable_field": "billed_minutes", "multiplier": 1.0}
    aggregation_config = Column(JSONB, nullable=True)  # {"method": "sum"}
    pricing_tiers = Column(JSONB, nullable=True)  # [{"min": 0, "max": 1000, "rate": 1.0}, ...]