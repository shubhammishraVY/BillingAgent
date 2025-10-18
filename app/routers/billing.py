# app/api/billing.py
from fastapi import APIRouter, Request, Depends, HTTPException, Query
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from typing import Optional, Dict, Any
from pydantic import BaseModel

from app.db import SessionLocal
from app.models.billing_model import BillingProfile
from app.services.unified_billing_service import UnifiedBillingService

router = APIRouter(tags=["billing"])
templates = Jinja2Templates(directory="app/templates")


# ============================================================================
# DEPENDENCIES
# ============================================================================

def get_db():
    """Database session dependency"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_unified_service(db: Session = Depends(get_db)) -> UnifiedBillingService:
    """Get unified billing service instance"""
    return UnifiedBillingService(db)


# ============================================================================
# REQUEST MODELS
# ============================================================================

class CreateProfileRequest(BaseModel):
    """Request model for creating a billing profile from wizard"""
    wizard_config: Dict[str, Any]
    analysis_results: Dict[str, Any]
    company_info: Dict[str, str]
    client_info: Dict[str, str]
    business_name: str


class GenerateBillRequest(BaseModel):
    """Request model for generating a bill"""
    profile_id: int
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    api_headers: Optional[Dict[str, str]] = None


# ============================================================================
# UI ROUTES (Serve HTML Pages)
# ============================================================================

@router.get("/onboarding", response_class=HTMLResponse)
async def show_onboarding(request: Request):
    """Display the onboarding form (collects company & client info)"""
    return templates.TemplateResponse("onboarding.html", {"request": request})

@router.get("/data-discovery", response_class=HTMLResponse)
async def show_data_discovery(request: Request):
    """Display the data discovery page (Phase 1)"""
    return templates.TemplateResponse("data_discovery.html", {"request": request})


@router.get("/wizard", response_class=HTMLResponse)
async def show_wizard(request: Request):
    """Display the billing configuration wizard (Phase 2)"""
    return templates.TemplateResponse("wizard.html", {"request": request})


@router.get("/profiles", response_class=HTMLResponse)
async def show_profiles_page(request: Request):
    """Display the billing profiles management page"""
    return templates.TemplateResponse("profiles.html", {"request": request})


# ============================================================================
# BILLING PROFILE MANAGEMENT API
# ============================================================================

@router.get("/api/profiles", response_class=JSONResponse)
async def list_profiles(db: Session = Depends(get_db)):
    """List all billing profiles"""
    try:
        profiles = db.query(BillingProfile).all()
        
        profile_list = []
        for p in profiles:
            try:
                profile_data = {
                    "id": p.id,
                    "business_name": p.business_name,
                    "client_name": p.client_name,
                    "data_source_type": p.data_source_type,
                    "billing_policy": p.billing_policy,
                    "rate_per_unit": float(p.rate_per_unit) if p.rate_per_unit else 0.0,
                    "selected_field": p.billable_field,  # Your model uses billable_field
                    "billable_field": p.billable_field,
                    "config_source": p.config_source if p.config_source else 'wizard',
                    "created_at": p.created_at.isoformat() if p.created_at else None
                }
                profile_list.append(profile_data)
            except Exception as e:
                print(f"Error processing profile {p.id}: {str(e)}")
                import traceback
                traceback.print_exc()
                continue
        
        return {
            "success": True,
            "profiles": profile_list
        }
        
    except Exception as e:
        import traceback
        print("=" * 50)
        print("ERROR IN /api/profiles:")
        traceback.print_exc()
        print("=" * 50)
        raise HTTPException(status_code=500, detail=f"Error listing profiles: {str(e)}")


@router.get("/api/profiles/{profile_id}", response_class=JSONResponse)
async def get_profile(profile_id: int, db: Session = Depends(get_db)):
    """Get a specific billing profile with full details"""
    try:
        profile = db.query(BillingProfile).filter(BillingProfile.id == profile_id).first()
        
        if not profile:
            raise HTTPException(status_code=404, detail="Billing profile not found")
        
        return {
            "success": True,
            "profile": {
                "id": profile.id,
                "business_name": profile.business_name,
                
                # Data source info
                "data_source": {
                    "type": profile.data_source_type,
                    "url": profile.data_source_url,
                    "config": profile.data_source_config
                },
                
                # Company info (From) - FIXED to match your model
                "company": {
                    "name": profile.from_company_name,
                    "email": profile.from_email,
                    "phone": profile.from_phone,
                    "gst": profile.from_gst_number,
                    "address": profile.from_address,
                },
                
                # Client info (To) - FIXED to match your model
                "client": {
                    "name": profile.client_name,
                    "email": profile.client_email,
                    "phone": profile.client_phone,
                    "gst": profile.client_gst_number,
                    "address": profile.client_address,
                },
                
                # Field configuration - FIXED to match your model
                "configuration": {
                    "billable_field": profile.billable_field,
                    "field_type": profile.field_type,
                    "unit_conversion": {
                        "from": profile.unit_from,
                        "to": profile.unit_to,
                        "multiplier": profile.unit_multiplier
                    },
                    "aggregation_method": profile.aggregation_method,
                    "discovered_fields": profile.discovered_fields,
                },
                
                # Billing details - FIXED to match your model
                "billing": {
                    "policy": profile.billing_policy,
                    "rate_per_unit": float(profile.rate_per_unit),
                    "maintenance_fee": float(profile.maintenance_fee) if profile.maintenance_fee else 0.0,
                    "pricing_tiers": profile.pricing_tiers,
                },
                
                # Metadata
                "metadata": {
                    "config_source": profile.config_source,
                    "ai_confidence": profile.ai_confidence,
                },
                
                "created_at": profile.created_at.isoformat() if profile.created_at else None,
            }
        }
        
    except HTTPException:
        raise
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Error fetching profile: {str(e)}")


@router.delete("/api/profiles/{profile_id}", response_class=JSONResponse)
async def delete_profile(profile_id: int, db: Session = Depends(get_db)):
    """Delete a billing profile"""
    try:
        profile = db.query(BillingProfile).filter(BillingProfile.id == profile_id).first()
        
        if not profile:
            raise HTTPException(status_code=404, detail="Billing profile not found")
        
        db.delete(profile)
        db.commit()
        
        return {
            "success": True,
            "message": f"Profile {profile_id} deleted successfully"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Error deleting profile: {str(e)}")


# ============================================================================
# BILL GENERATION API
# ============================================================================

@router.post("/api/generate-bill", response_class=JSONResponse)
async def generate_bill(
    request: GenerateBillRequest,
    service: UnifiedBillingService = Depends(get_unified_service)
):
    """
    Generate a bill for a billing profile
    Uses the unified service with discovered field configuration
    """
    try:
        bill = await service.generate_bill(
            profile_id=request.profile_id,
            start_date=request.start_date,
            end_date=request.end_date
        )
        
        return {
            "success": True,
            "bill": bill
        }
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Error generating bill: {str(e)}")


@router.get("/api/generate-bill/{profile_id}", response_class=JSONResponse)
async def generate_bill_get(
    profile_id: int,
    start_date: Optional[str] = Query(None, description="Start date (YYYY-MM-DD)"),
    end_date: Optional[str] = Query(None, description="End date (YYYY-MM-DD)"),
    service: UnifiedBillingService = Depends(get_unified_service)
):
    """
    Generate a bill using GET request (for simple testing)
    """
    try:
        bill = await service.generate_bill(
            profile_id=profile_id,
            start_date=start_date,
            end_date=end_date
        )
        
        return {
            "success": True,
            "bill": bill
        }
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Error generating bill: {str(e)}")


# ============================================================================
# TESTING & DEBUG API
# ============================================================================

@router.get("/api/test-data-fetch/{profile_id}", response_class=JSONResponse)
async def test_data_fetch(
    profile_id: int,
    service: UnifiedBillingService = Depends(get_unified_service),
    db: Session = Depends(get_db)
):
    """
    Test endpoint to see what data is being fetched for a profile
    Useful for debugging data source issues
    """
    try:
        profile = db.query(BillingProfile).filter(BillingProfile.id == profile_id).first()
        
        if not profile:
            raise HTTPException(status_code=404, detail="Profile not found")
        
        # Fetch sample data
        source_config = profile.data_source_config or {}
        
        records, metadata = await service.data_source_service.fetch_sample_data(
            source_type=profile.data_source_type,
            source_config=source_config,
            sample_size=10
        )
        
        return {
            "success": True,
            "profile_id": profile_id,
            "data_source": {
                "type": profile.data_source_type,
                "url": profile.data_source_url,
            },
            "metadata": metadata,
            "sample_records": records[:5],
            "total_records_fetched": len(records),
            "configuration": {
                "billable_field": profile.billable_field,
                "unit_conversion": {
                    "from": profile.unit_from,
                    "to": profile.unit_to,
                    "multiplier": profile.unit_multiplier
                },
                "aggregation_method": profile.aggregation_method,
            }
        }
        
    except HTTPException:
        raise
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Error testing data fetch: {str(e)}")


@router.get("/api/preview-calculation/{profile_id}", response_class=JSONResponse)
async def preview_calculation(
    profile_id: int,
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
    service: UnifiedBillingService = Depends(get_unified_service)
):
    """
    Preview bill calculation without generating the actual bill
    Shows step-by-step breakdown for debugging
    """
    try:
        bill = await service.generate_bill(
            profile_id=profile_id,
            start_date=start_date,
            end_date=end_date
        )
        
        # Add extra debugging info
        calculation = bill.get('calculation', {})
        
        return {
            "success": True,
            "profile_id": profile_id,
            "billing_period": bill.get('billing_period'),
            "breakdown": {
                "field_used": calculation.get('field_used'),
                "total_records": calculation.get('total_records'),
                "total_units": calculation.get('total_units'),
                "aggregation_method": calculation.get('aggregation_method'),
                "rate_per_unit": calculation.get('rate_per_unit'),
                "subtotal": calculation.get('subtotal'),
                "maintenance": calculation.get('maintenance'),
                "total_before_tax": calculation.get('total_before_tax'),
                "cgst": calculation.get('cgst'),
                "sgst": calculation.get('sgst'),
                "grand_total": calculation.get('grand_total'),
            },
            "configuration_used": bill.get('configuration_info')
        }
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Error previewing calculation: {str(e)}")


# ============================================================================
# HEALTH CHECK
# ============================================================================

@router.get("/api/health", response_class=JSONResponse)
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "service": "unified-billing-service",
        "version": "2.0"
    }