# app/routers/unified_billing.py
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.db import SessionLocal
from app.services.unified_billing_service import UnifiedBillingService

router = APIRouter(prefix="/api/unified-billing", tags=["Unified Billing"])

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

@router.post("/analyze")
async def analyze_data_source(request_data: dict, db: Session = Depends(get_db)):
    """
    Step 1 & 2: Analyze data source and get AI suggestions
    
    Body:
    {
      "source_type": "json_api",
      "source_config": {
        "url": "https://api.example.com/data",
        "auth_token": "Bearer xxx"
      }
    }
    """
    service = UnifiedBillingService(db)
    
    try:
        result = await service.analyze_and_suggest(
            source_type=request_data['source_type'],
            source_config=request_data['source_config']
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/create-profile")
async def create_billing_profile(request_data: dict, db: Session = Depends(get_db)):
    """
    Step 3: Create billing profile from analysis
    
    Body:
    {
      "analysis_result": {...},  # From /analyze endpoint
      "selected_field": "duration",
      "user_overrides": {
        "unit_conversion": {...},  # Optional
        "aggregation_method": "sum"  # Optional
      },
      "company_info": {...},
      "client_info": {...},
      "billing_config": {...}
    }
    """
    service = UnifiedBillingService(db)
    
    try:
        profile = service.create_profile_from_analysis(
            analysis_result=request_data['analysis_result'],
            selected_field=request_data['selected_field'],
            user_overrides=request_data.get('user_overrides', {}),
            company_info=request_data['company_info'],
            client_info=request_data['client_info'],
            billing_config=request_data['billing_config']
        )
        
        return {
            "success": True,
            "profile_id": profile.id,
            "message": "Billing profile created successfully"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/generate-bill/{profile_id}")
async def generate_bill(
    profile_id: int,
    request_data: dict,
    db: Session = Depends(get_db)
):
    """
    Step 4: Generate bill using profile configuration
    
    Body:
    {
      "start_date": "2024-01-01",
      "end_date": "2024-01-31"
    }
    """
    service = UnifiedBillingService(db)
    
    try:
        bill = await service.generate_bill(
            profile_id=profile_id,
            start_date=request_data['start_date'],
            end_date=request_data['end_date']
        )
        return bill
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))