# app/routers/data_discovery.py
from fastapi import APIRouter, UploadFile, File, Form, HTTPException
from fastapi.responses import JSONResponse
from typing import Optional
import json

from app.services.data_source_service import DataSourceService
from app.services.field_analysis_service import FieldAnalysisService


router = APIRouter(prefix="/api/data-discovery", tags=["Data Discovery"])

# Initialize services
data_source_service = DataSourceService()
field_analysis_service = FieldAnalysisService()


@router.get("/supported-formats")
async def get_supported_formats():
    """Get list of supported data source formats"""
    return {
        "formats": data_source_service.get_supported_formats(),
        "message": "These data sources are supported for billing"
    }


@router.post("/analyze-api")
async def analyze_api_source(
    url: str = Form(...),
    auth_token: Optional[str] = Form(None),
    sample_size: int = Form(10)
):
    """
    Analyze data from a JSON API endpoint
    
    Steps:
    1. Fetch sample data from API
    2. Analyze field structure
    3. Provide intelligent suggestions
    """
    try:
        # Fetch sample data
        config = {
            'url': url,
            'auth_token': auth_token,
            'auto_calculate_dates': True
        }
        
        sample_records, metadata = await data_source_service.fetch_sample_data(
            source_type='json_api',
            source_config=config,
            sample_size=sample_size
        )
        
        if not sample_records:
            raise HTTPException(status_code=400, detail="No data returned from API")
        
        # Analyze fields
        analysis = field_analysis_service.analyze_fields(sample_records)
        
        return {
            "success": True,
            "metadata": metadata,
            "sample_data": sample_records[:3],  # Return 3 samples for preview
            "analysis": analysis,
            "message": f"Successfully analyzed {len(sample_records)} records",
            "source_config": config
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error analyzing API: {str(e)}")


@router.post("/analyze-csv")
async def analyze_csv_source(
    file: UploadFile = File(...),
    sample_size: int = Form(10)
):
    """
    Analyze data from uploaded CSV file
    
    Steps:
    1. Read CSV file
    2. Extract sample records
    3. Analyze field structure
    4. Provide suggestions
    """
    try:
        # Read file content
        content = await file.read()
        content_str = content.decode('utf-8')
        
        config = {
            'file_content': content_str,
            'encoding': 'utf-8',
            'delimiter': ','
        }
        
        # Fetch sample data
        sample_records, metadata = await data_source_service.fetch_sample_data(
            source_type='csv',
            source_config=config,
            sample_size=sample_size
        )
        
        if not sample_records:
            raise HTTPException(status_code=400, detail="No data found in CSV")
        
        # Analyze fields
        analysis = field_analysis_service.analyze_fields(sample_records)

        return {
            "success": True,
            "metadata": metadata,
            "sample_data": sample_records[:3],
            "analysis": analysis,
            "message": f"Successfully analyzed CSV with {metadata['total_records']} records",
            "source_config": config
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error analyzing CSV: {str(e)}")


@router.post("/analyze-excel")
async def analyze_excel_source(
    file: UploadFile = File(...),
    sheet_name: Optional[str] = Form(None),
    sample_size: int = Form(10)
):
    """
    Analyze data from uploaded Excel file
    
    Steps:
    1. Read Excel file
    2. Extract data from specified sheet
    3. Analyze field structure
    4. Provide suggestions
    """
    try:
        # Read file content
        content = await file.read()
        
        config = {
            'file_content': content,
            'sheet_name': sheet_name if sheet_name else 0
        }
        
        # Fetch sample data
        sample_records, metadata = await data_source_service.fetch_sample_data(
            source_type='excel',
            source_config=config,
            sample_size=sample_size
        )
        
        if not sample_records:
            raise HTTPException(status_code=400, detail="No data found in Excel file")
        
        # Analyze fields
        analysis = field_analysis_service.analyze_fields(sample_records)
        
        return {
            "success": True,
            "metadata": metadata,
            "sample_data": sample_records[:3],
            "analysis": analysis,
            "message": f"Successfully analyzed Excel file with {metadata['total_records']} records",
            "source_config": config
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error analyzing Excel: {str(e)}")


@router.post("/analyze-json-file")
async def analyze_json_file_source(
    file: UploadFile = File(...),
    sample_size: int = Form(10)
):
    """
    Analyze data from uploaded JSON file
    
    Steps:
    1. Read JSON file
    2. Extract records
    3. Analyze field structure
    4. Provide suggestions
    """
    try:
        # Read file content
        content = await file.read()
        content_str = content.decode('utf-8')
        
        config = {
            'file_content': content_str
        }
        
        # Fetch sample data
        sample_records, metadata = await data_source_service.fetch_sample_data(
            source_type='json_file',
            source_config=config,
            sample_size=sample_size
        )
        
        if not sample_records:
            raise HTTPException(status_code=400, detail="No data found in JSON file")
        
        # Analyze fields
        analysis = field_analysis_service.analyze_fields(sample_records)
        
        return {
            "success": True,
            "metadata": metadata,
            "sample_data": sample_records[:3],
            "analysis": analysis,
            "message": f"Successfully analyzed JSON file with {metadata['total_records']} records",
            "source_config": config
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error analyzing JSON: {str(e)}")


@router.post("/quick-analysis")
async def quick_analysis(request_data: dict):
    """
    Quick analysis endpoint - accepts any data format
    Useful for testing or when format is already known
    
    Body:
    {
        "source_type": "json_api" | "csv" | "excel" | "json_file",
        "config": {...},
        "sample_size": 10
    }
    """
    try:
        source_type = request_data.get('source_type')
        config = request_data.get('config', {})
        sample_size = request_data.get('sample_size', 10)
        
        if not source_type:
            raise HTTPException(status_code=400, detail="source_type is required")
        
        # Fetch sample data
        sample_records, metadata = await data_source_service.fetch_sample_data(
            source_type=source_type,
            source_config=config,
            sample_size=sample_size
        )
        
        if not sample_records:
            raise HTTPException(status_code=400, detail="No data found")
        
        # Analyze fields
        analysis = field_analysis_service.analyze_fields(sample_records)
        
        return {
            "success": True,
            "metadata": metadata,
            "sample_data": sample_records[:3],
            "analysis": analysis,
            "source_config": config
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error in quick analysis: {str(e)}")


@router.get("/field-suggestions/{field_type}")
async def get_field_suggestions(field_type: str):
    """
    Get suggestions for what to do with a specific field type
    
    Args:
        field_type: 'number', 'date', 'string', 'boolean'
    """
    suggestions = {
        "number": {
            "possible_uses": [
                "billable_field",
                "quantity_multiplier",
                "rate",
                "discount"
            ],
            "aggregation_methods": ["sum", "average", "max", "min", "count"],
            "description": "Numeric fields can be used for billing calculations"
        },
        "date": {
            "possible_uses": [
                "date_filter",
                "billing_period",
                "created_date",
                "due_date"
            ],
            "aggregation_methods": ["min", "max"],
            "description": "Date fields are used for filtering and period definition"
        },
        "string": {
            "possible_uses": [
                "grouping_field",
                "customer_id",
                "category",
                "metadata"
            ],
            "aggregation_methods": ["count", "count_distinct"],
            "description": "String fields are used for grouping and categorization"
        },
        "boolean": {
            "possible_uses": [
                "filter_condition",
                "flag",
                "status"
            ],
            "aggregation_methods": ["count"],
            "description": "Boolean fields are used for filtering and counting"
        }
    }
    
    if field_type not in suggestions:
        raise HTTPException(status_code=400, detail=f"Unknown field type: {field_type}")
    
    return suggestions[field_type]


@router.post("/validate-configuration")
async def validate_configuration(config_data: dict):
    """
    Validate a billing configuration against actual data
    
    Body:
    {
        "source_type": "json_api",
        "source_config": {...},
        "billing_config": {
            "billable_field": "duration",
            "multiplier": 0.0167,
            "aggregation_method": "sum"
        }
    }
    
    Returns:
        Validation result with sample calculation
    """
    try:
        source_type = config_data.get('source_type')
        source_config = config_data.get('source_config', {})
        billing_config = config_data.get('billing_config', {})
        
        # Fetch sample data
        sample_records, metadata = await data_source_service.fetch_sample_data(
            source_type=source_type,
            source_config=source_config,
            sample_size=10
        )
        
        if not sample_records:
            raise HTTPException(status_code=400, detail="No data found")
        
        # Validate that billable field exists
        billable_field = billing_config.get('billable_field')
        if not billable_field:
            raise HTTPException(status_code=400, detail="billable_field is required")
        
        # Check if field exists in data
        if billable_field not in sample_records[0]:
            available_fields = list(sample_records[0].keys())
            raise HTTPException(
                status_code=400,
                detail=f"Field '{billable_field}' not found. Available fields: {available_fields}"
            )
        
        # Perform sample calculation
        multiplier = billing_config.get('multiplier', 1.0)
        aggregation_method = billing_config.get('aggregation_method', 'sum')
        
        values = []
        for record in sample_records:
            value = record.get(billable_field)
            if value is not None:
                try:
                    values.append(float(value) * multiplier)
                except (ValueError, TypeError):
                    pass
        
        if not values:
            raise HTTPException(
                status_code=400,
                detail=f"Field '{billable_field}' does not contain valid numeric values"
            )
        
        # Calculate based on aggregation method
        if aggregation_method == 'sum':
            result = sum(values)
        elif aggregation_method == 'average':
            result = sum(values) / len(values)
        elif aggregation_method == 'max':
            result = max(values)
        elif aggregation_method == 'min':
            result = min(values)
        elif aggregation_method == 'count':
            result = len(values)
        else:
            result = sum(values)
        
        return {
            "success": True,
            "validation": "passed",
            "sample_calculation": {
                "records_analyzed": len(sample_records),
                "values_extracted": len(values),
                "sample_values": values[:5],
                "aggregation_method": aggregation_method,
                "result": round(result, 2)
            },
            "message": "Configuration is valid and working correctly"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Validation error: {str(e)}")


@router.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "services": {
            "data_source_service": "operational",
            "field_analysis_service": "operational"
        },
        "supported_formats": len(data_source_service.get_supported_formats())
    }