# app/routers/wizard.py
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from typing import Dict, Any, Optional, List
import json
from sqlalchemy.orm import Session
from app.services.wizard_service import WizardService

router = APIRouter(prefix="/api/wizard", tags=["wizard"])
wizard_service = WizardService()

def get_db():
    """Database dependency"""
    from app.db import SessionLocal
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


class StepRequest(BaseModel):
    step: str
    analysis_results: Optional[Dict[str, Any]] = {}
    wizard_config: Optional[Dict[str, Any]] = {}
    sample_data: Optional[List[Dict[str, Any]]] = []

@router.post("/step/field-selection")
async def get_field_selection_step(request: StepRequest):
    """
    Step 1: Get field selection options
    """
    try:
        options = wizard_service.get_field_selection_options(
            request.analysis_results
        )
        return {"success": True, "data": options}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/step/unit-conversion")
async def get_unit_conversion_step(request: StepRequest):
    """
    Step 2: Get unit conversion options
    """
    try:
        selected_field = request.wizard_config.get('billable_field')
        if not selected_field:
            raise HTTPException(status_code=400, detail="billable_field required")
        
        # Find field info
        fields = request.analysis_results.get('fields', [])
        field_info = next(
            (f for f in fields if f['name'] == selected_field),
            None
        )
        
        if not field_info and selected_field != '__record_count__':
            raise HTTPException(status_code=404, detail="Field not found")
        
        options = wizard_service.get_unit_conversion_options(
            selected_field,
            field_info or {},
            request.analysis_results
        )
        
        return {"success": True, "data": options}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/step/aggregation-method")
async def get_aggregation_step(request: StepRequest):
    """
    Step 3: Get aggregation method options
    """
    try:
        selected_field = request.wizard_config.get('billable_field')
        if not selected_field:
            raise HTTPException(status_code=400, detail="billable_field required")
        
        fields = request.analysis_results.get('fields', [])
        field_info = next(
            (f for f in fields if f['name'] == selected_field),
            {}
        )
        
        options = wizard_service.get_aggregation_options(
            selected_field,
            field_info
        )
        
        return {"success": True, "data": options}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/step/billing-policy")
async def get_billing_policy_step(request: StepRequest):
    """
    Step 4: Get billing policy options
    """
    try:
        options = wizard_service.get_billing_policy_options()
        return {"success": True, "data": options}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/step/additional-charges")
async def get_additional_charges_step(request: StepRequest):
    """
    Step 5: Get additional charges options
    """
    try:
        options = wizard_service.get_additional_charges_options()
        return {"success": True, "data": options}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/step/date-filtering")
async def get_date_filtering_step(request: StepRequest):
    """
    Step 6: Get date filtering options
    """
    try:
        options = wizard_service.get_date_filtering_options(
            request.analysis_results
        )
        return {"success": True, "data": options}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/step/preview")
async def get_preview_step(request: StepRequest):
    """
    Step 7: Generate preview with sample calculation
    """
    try:
        preview = wizard_service.generate_preview(
            request.wizard_config,
            request.analysis_results,
            request.sample_data
        )
        return {"success": True, "data": preview}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/save-configuration")
async def save_wizard_configuration(
    request: StepRequest,
    db: Session = Depends(get_db)
):
    """
    Save the final wizard configuration as a billing profile
    Combines: analysis results + wizard config + onboarding data
    """
    try:
        from app.models.billing_model import BillingProfile
        
        wizard_config = request.wizard_config
        analysis_results = request.analysis_results
        

        # Get company & client info from wizard_config
        # (This will be passed from frontend after retrieving from sessionStorage)
        company_info = wizard_config.get('company_info', {})
        client_info = wizard_config.get('client_info', {})
        business_name = wizard_config.get('business_name', 'Unnamed Profile')
        
        # Validate required data
        if not company_info or not client_info:
            raise HTTPException(
                status_code=400, 
                detail="Missing company or client information. Please complete onboarding first."
            )
        
        # Extract field configuration
        billable_field = wizard_config.get('billable_field')
        unit_conversion = wizard_config.get('unit_conversion', {})
        
        # Create billing profile
        profile = BillingProfile(
            # Business info
            business_name=business_name,
            
            # Data source (from analysis)
            data_source_type=analysis_results.get('metadata', {}).get('source_type', 'csv'),
            data_source_url=analysis_results.get('metadata', {}).get('url'),
            data_source_config=analysis_results.get('source_config'),
            
            # Field configuration
            discovered_fields=analysis_results.get('analysis', {}).get('fields',[]),
            billable_field=billable_field,
            field_type=wizard_config.get('field_type', 'number'),
            
            # Unit conversion
            unit_from=unit_conversion.get('from_unit'),
            unit_to=unit_conversion.get('to_unit'),
            unit_multiplier=unit_conversion.get('multiplier', 1.0),
            
            # Aggregation
            aggregation_method=wizard_config.get('aggregation_method', 'sum'),
            
            # Billing configuration
            billing_policy=wizard_config.get('billing_policy', 'usage_based'),
            rate_per_unit=wizard_config.get('rate_per_unit', 0.0),
            
            # Additional charges
            maintenance_fee=wizard_config.get('maintenance_fee', 0.0),
            discount_type=wizard_config.get('discount', {}).get('type'),
            discount_value=wizard_config.get('discount', {}).get('value', 0.0),
            credit_amount=wizard_config.get('credit', 0.0),
            minimum_charge=wizard_config.get('minimum_charge'),
            
            # Tax
            tax_rate=wizard_config.get('tax', {}).get('rate', 0.0),
            tax_split_gst=wizard_config.get('tax', {}).get('split', False),
            
            # Tiers
            pricing_tiers=wizard_config.get('pricing_tiers'),
            
            # Date filtering
            date_field=wizard_config.get('date_field'),
            billing_period=wizard_config.get('billing_period', 'previous_month'),
            
            # Company info (From)
            from_company_name=company_info.get('name'),
            from_email=company_info.get('email'),
            from_phone=company_info.get('phone'),
            from_gst_number=company_info.get('gst_number'),
            from_address=company_info.get('address'),
            
            # Client info (To)
            client_name=client_info.get('name'),
            client_email=client_info.get('email'),
            client_phone=client_info.get('phone'),
            client_gst_number=client_info.get('gst_number'),
            client_address=client_info.get('address'),
            
            # Metadata
            config_source='wizard',
            ai_suggested_field=analysis_results.get('analysis',{}).get('suggestions', {}).get('billable_field', {}).get('field_name'),
            ai_confidence=analysis_results.get('analysis',{}).get('suggestions', {}).get('billable_field', {}).get('confidence')
        )
        
        # Save to database
        db.add(profile)
        db.commit()
        db.refresh(profile)
        
        return {
            "success": True,
            "message": "Configuration saved successfully!",
            "profile_id": profile.id,
            "profile": profile.to_dict()
        }
        
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Error saving configuration: {str(e)}")


