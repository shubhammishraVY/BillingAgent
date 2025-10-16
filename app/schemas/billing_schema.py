# app/schemas/billing_schema.py
from pydantic import BaseModel, EmailStr

class BillingProfileBase(BaseModel):
    business_name: str
    data_source_url: str | None = None

    from_legal_name: str
    from_billing_email: EmailStr
    from_phone_number: str | None = None
    from_gst_number: str | None = None
    from_billing_address: str

    client_name: str
    client_billing_email: EmailStr
    client_phone_number: str | None = None
    client_gst_number: str | None = None
    client_billing_address: str

    billing_policy: str
    rate_per_unit: float
    maintenance_charges: float | None = 0.0


class BillingProfileCreate(BillingProfileBase):
    pass


class BillingProfileResponse(BillingProfileBase):
    id: int

    class Config:
        orm_mode = True
