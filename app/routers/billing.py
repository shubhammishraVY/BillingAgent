# app/routers/billing.py
from fastapi import APIRouter, Request, Form, Depends, HTTPException, Header, Query
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from typing import Optional
import json
from app.db import SessionLocal
from app.models.billing_model import BillingProfile
from app.services.config_billing_service import ConfigBillingService

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")

# Dependency
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@router.get("/billing-form", response_class=HTMLResponse)
async def get_form(request: Request):
    return templates.TemplateResponse("billing_form.html", {"request": request})


@router.post("/billing-form-enhanced", response_class=HTMLResponse)
async def submit_enhanced_form(
    request: Request,
    business_name: str = Form(...),
    data_source_url: str = Form(...),

    # From (Your Company)
    from_legal_name: str = Form(...),
    from_billing_email: str = Form(...),
    from_phone_number: str = Form(None),
    from_gst_number: str = Form(None),
    from_billing_address: str = Form(...),

    # Client (To)
    client_name: str = Form(...),
    client_billing_email: str = Form(...),
    client_phone_number: str = Form(None),
    client_gst_number: str = Form(None),
    client_billing_address: str = Form(...),

    # Data Configuration
    data_type: str = Form(...),
    billable_field: str = Form(""),
    aggregation_method: str = Form(...),
    multiplier: float = Form(1.0),

    # Billing Policy
    billing_policy: str = Form(...),
    rate_per_unit: float = Form(...),
    maintenance_charges: float = Form(0.0),
    pricing_tiers: str = Form(None),

    db: Session = Depends(get_db),
):
    """Create a billing profile with configuration"""
    
    # Parse pricing tiers if provided
    tiers_json = None
    if pricing_tiers and pricing_tiers.strip():
        try:
            tiers_json = json.loads(pricing_tiers)
        except json.JSONDecodeError:
            return templates.TemplateResponse(
                "billing_form.html",
                {
                    "request": request,
                    "error": "Invalid pricing tiers JSON format"
                }
            )
    
    # Build field mapping
    field_mapping = {
        "billable_field": billable_field,
        "multiplier": multiplier
    }
    
    # Build aggregation config
    aggregation_config = {
        "method": aggregation_method
    }
    
    # Create billing profile
    billing_profile = BillingProfile(
        business_name=business_name,
        data_source_url=data_source_url,

        from_legal_name=from_legal_name,
        from_billing_email=from_billing_email,
        from_phone_number=from_phone_number,
        from_gst_number=from_gst_number,
        from_billing_address=from_billing_address,

        client_name=client_name,
        client_billing_email=client_billing_email,
        client_phone_number=client_phone_number,
        client_gst_number=client_gst_number,
        client_billing_address=client_billing_address,

        billing_policy=billing_policy,
        rate_per_unit=rate_per_unit,
        maintenance_charges=maintenance_charges,
        
        # New configuration fields
        data_type=data_type,
        field_mapping=field_mapping,
        aggregation_config=aggregation_config,
        pricing_tiers=tiers_json,
    )

    db.add(billing_profile)
    db.commit()
    db.refresh(billing_profile)

    return templates.TemplateResponse(
        "billing_form.html",
        {
            "request": request,
            "success": True,
            "billing": billing_profile,
        },
    )


# ======== BILL GENERATION ENDPOINTS ========

@router.get("/billing-profiles", response_class=JSONResponse)
async def list_billing_profiles(db: Session = Depends(get_db)):
    """List all billing profiles"""
    service = ConfigBillingService(db)
    profiles = service.list_billing_profiles()
    
    return [
        {
            "id": p.id,
            "business_name": p.business_name,
            "client_name": p.client_name,
            "data_type": p.data_type,
            "billing_policy": p.billing_policy,
            "rate_per_unit": p.rate_per_unit,
        }
        for p in profiles
    ]


@router.get("/billing-profiles/{profile_id}", response_class=JSONResponse)
async def get_billing_profile(profile_id: int, db: Session = Depends(get_db)):
    """Get a specific billing profile with full configuration"""
    service = ConfigBillingService(db)
    profile = service.get_billing_profile(profile_id)
    
    if not profile:
        raise HTTPException(status_code=404, detail="Billing profile not found")
    
    return {
        "id": profile.id,
        "business_name": profile.business_name,
        "data_source_url": profile.data_source_url,
        "data_type": profile.data_type,
        
        "from_company": {
            "legal_name": profile.from_legal_name,
            "email": profile.from_billing_email,
            "phone": profile.from_phone_number,
            "gst_number": profile.from_gst_number,
            "address": profile.from_billing_address,
        },
        
        "to_client": {
            "name": profile.client_name,
            "email": profile.client_billing_email,
            "phone": profile.client_phone_number,
            "gst_number": profile.client_gst_number,
            "address": profile.client_billing_address,
        },
        
        "configuration": {
            "field_mapping": profile.field_mapping,
            "aggregation_config": profile.aggregation_config,
            "pricing_tiers": profile.pricing_tiers,
        },
        
        "billing_policy": profile.billing_policy,
        "rate_per_unit": profile.rate_per_unit,
        "maintenance_charges": profile.maintenance_charges,
    }


@router.get("/generate-bill/{profile_id}", response_class=JSONResponse)
async def generate_bill_get(
    profile_id: int,
    db: Session = Depends(get_db),
    start_date: Optional[str] = Query(None, description="Start date (YYYY-MM-DD)"),
    end_date: Optional[str] = Query(None, description="End date (YYYY-MM-DD)"),
    authorization: Optional[str] = Header(None)
):
    """
    Generate a bill (GET method)
    
    If dates not provided, automatically uses previous month.
    """
    try:
        service = ConfigBillingService(db)
        
        # Prepare headers
        api_headers = {}
        if authorization:
            api_headers["Authorization"] = authorization
        
        # Generate bill
        bill = await service.generate_bill(
            profile_id,
            start_date=start_date,
            end_date=end_date,
            api_headers=api_headers
        )
        
        return bill
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error generating bill: {str(e)}")


@router.post("/generate-bill/{profile_id}", response_class=JSONResponse)
async def generate_bill_post(
    profile_id: int,
    request: Request,
    db: Session = Depends(get_db),
    authorization: Optional[str] = Header(None)
):
    """
    Generate a bill (POST method)
    
    Request body (optional):
    {
        "start_date": "2025-09-01",
        "end_date": "2025-09-30"
    }
    """
    try:
        service = ConfigBillingService(db)
        
        # Parse request body if present
        body = {}
        try:
            body = await request.json()
        except:
            pass
        
        start_date = body.get("start_date")
        end_date = body.get("end_date")
        
        # Prepare headers
        api_headers = {}
        if authorization:
            api_headers["Authorization"] = authorization
        
        # Generate bill
        bill = await service.generate_bill(
            profile_id,
            start_date=start_date,
            end_date=end_date,
            api_headers=api_headers
        )
        
        return bill
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error generating bill: {str(e)}")


@router.get("/test-data-fetch/{profile_id}", response_class=JSONResponse)
async def test_data_fetch(
    profile_id: int,
    db: Session = Depends(get_db),
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None)
):
    """
    Test endpoint to see what data is being fetched from the API
    Useful for debugging configuration
    """
    try:
        service = ConfigBillingService(db)
        profile = service.get_billing_profile(profile_id)
        
        if not profile:
            raise HTTPException(status_code=404, detail="Profile not found")
        
        # Fetch data
        query_params = {}
        if start_date:
            query_params["start_date"] = start_date
        if end_date:
            query_params["end_date"] = end_date
        
        data = await service.fetch_data_from_source(
            profile.data_source_url,
            query_params=query_params
        )
        
        return {
            "profile_id": profile_id,
            "data_source_url": profile.data_source_url,
            "query_params": query_params,
            "total_records": len(data),
            "sample_records": data[:5],
            "configuration": {
                "data_type": profile.data_type,
                "field_mapping": profile.field_mapping,
                "aggregation_config": profile.aggregation_config
            }
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))