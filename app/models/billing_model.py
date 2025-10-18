# app/models/billing_model.py
from sqlalchemy import Column, Integer, String, Float, JSON, DateTime, Text, Boolean
from sqlalchemy.ext.declarative import declarative_base
from datetime import datetime
from app.db import Base

class BillingProfile(Base):
    """
    Clean billing profile model for unified approach
    No legacy fields - fresh start
    """
    __tablename__ = "billing_profiles"
    
    # ========================================================================
    # PRIMARY KEY
    # ========================================================================
    id = Column(Integer, primary_key=True, index=True)
    
    # ========================================================================
    # BUSINESS INFO
    # ========================================================================
    business_name = Column(String(255), nullable=False)
    
    # ========================================================================
    # DATA SOURCE (From Phase 1 - Data Discovery)
    # ========================================================================
    data_source_type = Column(String(50), nullable=False)
    # Values: 'json_api', 'csv', 'excel', 'json_file'
    
    data_source_url = Column(String(500), nullable=True)
    # API URL or file identifier
    
    data_source_config = Column(JSON, nullable=True)
    # Stores: file_content, headers, auth, etc.
    
    # ========================================================================
    # FIELD CONFIGURATION (From Phase 2 - Wizard)
    # ========================================================================
    discovered_fields = Column(JSON, nullable=False)
    # All fields found during analysis with their metadata
    
    billable_field = Column(String(100), nullable=False)
    # The field selected for billing (can be '__record_count__')
    
    field_type = Column(String(50), nullable=False)
    # 'number', 'count', 'date', 'string'
    
    # Unit Conversion
    unit_from = Column(String(50), nullable=True)
    unit_to = Column(String(50), nullable=True)
    unit_multiplier = Column(Float, nullable=False, default=1.0)
    
    # Aggregation
    aggregation_method = Column(String(50), nullable=False, default='sum')
    # 'sum', 'count', 'average', 'max', 'min'
    
    # ========================================================================
    # BILLING CONFIGURATION
    # ========================================================================
    billing_policy = Column(String(50), nullable=False)
    # 'usage_based', 'per_record', 'flat_rate', 'tiered'
    
    rate_per_unit = Column(Float, nullable=False, default=0.0)
    
    # Additional Charges
    maintenance_fee = Column(Float, nullable=True, default=0.0)
    discount_type = Column(String(20), nullable=True)  # 'fixed_amount', 'percentage'
    discount_value = Column(Float, nullable=True, default=0.0)
    credit_amount = Column(Float, nullable=True, default=0.0)
    minimum_charge = Column(Float, nullable=True)
    
    # Tax Configuration
    tax_rate = Column(Float, nullable=True, default=0.0)
    tax_split_gst = Column(Boolean, default=False)  # True = CGST + SGST split
    
    # Tiered Pricing (JSON array)
    pricing_tiers = Column(JSON, nullable=True)
    # [{"min": 0, "max": 1000, "rate": 1.0}, ...]
    
    # ========================================================================
    # DATE FILTERING
    # ========================================================================
    date_field = Column(String(100), nullable=True)
    date_format = Column(String(50), nullable=True)
    billing_period = Column(String(50), nullable=False, default='previous_month')
    # 'previous_month', 'current_month', 'custom', 'client_specified'
    
    # ========================================================================
    # COMPANY INFO (From - Your Company)
    # ========================================================================
    from_company_name = Column(String(255), nullable=False)
    from_email = Column(String(255), nullable=False)
    from_phone = Column(String(50), nullable=True)
    from_gst_number = Column(String(50), nullable=True)
    from_address = Column(Text, nullable=False)
    
    # ========================================================================
    # CLIENT INFO (To - Your Client)
    # ========================================================================
    client_name = Column(String(255), nullable=False)
    client_email = Column(String(255), nullable=False)
    client_phone = Column(String(50), nullable=True)
    client_gst_number = Column(String(50), nullable=True)
    client_address = Column(Text, nullable=False)
    
    # ========================================================================
    # METADATA
    # ========================================================================
    config_source = Column(String(50), nullable=True, default='wizard')
    # 'wizard', 'api', 'import'
    
    ai_suggested_field = Column(String(100), nullable=True)
    # Track what AI suggested vs what user selected
    
    ai_confidence = Column(Float, nullable=True)
    # AI confidence score (0-1) if AI was used
    
    # ========================================================================
    # TIMESTAMPS
    # ========================================================================
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    
    def __repr__(self):
        return f"<BillingProfile(id={self.id}, business={self.business_name}, client={self.client_name})>"
    
    def to_dict(self):
        """Convert to dictionary for JSON responses"""
        return {
            "id": self.id,
            "business_name": self.business_name,
            "data_source": {
                "type": self.data_source_type,
                "url": self.data_source_url,
            },
            "configuration": {
                "billable_field": self.billable_field,
                "field_type": self.field_type,
                "unit_conversion": {
                    "from": self.unit_from,
                    "to": self.unit_to,
                    "multiplier": self.unit_multiplier
                },
                "aggregation_method": self.aggregation_method,
            },
            "billing": {
                "policy": self.billing_policy,
                "rate_per_unit": self.rate_per_unit,
                "maintenance_fee": self.maintenance_fee,
            },
            "company": {
                "name": self.from_company_name,
                "email": self.from_email,
                "phone": self.from_phone,
                "gst": self.from_gst_number,
                "address": self.from_address,
            },
            "client": {
                "name": self.client_name,
                "email": self.client_email,
                "phone": self.client_phone,
                "gst": self.client_gst_number,
                "address": self.client_address,
            },
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }