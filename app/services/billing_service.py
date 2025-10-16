# app/services/billing_service.py
import httpx
from typing import Dict, List, Any, Optional
from datetime import datetime
from sqlalchemy.orm import Session
from app.models.billing_model import BillingProfile


class BillingService:
    """Service to fetch data and calculate bills based on billing profiles"""
    
    def __init__(self, db: Session):
        self.db = db
    
    async def fetch_data_from_source(
        self, 
        data_source_url: str,
        headers: Optional[Dict[str, str]] = None,
        query_params: Optional[Dict[str, Any]] = None,
        request_body: Optional[Dict[str, Any]] = None,
        method: str = "GET",
        timeout: float = 30.0
    ) -> List[Dict[str, Any]]:
        """
        Fetch data from the client's API endpoint
        
        Args:
            data_source_url: The API endpoint URL
            headers: Optional headers for authentication
            query_params: Optional query parameters
            request_body: Optional request body for POST requests
            method: HTTP method (GET or POST)
            timeout: Request timeout in seconds
            
        Returns:
            List of data records from the API
        """
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                # Prepare request kwargs
                request_kwargs = {
                    "headers": headers or {},
                    "params": query_params or {}
                }
                
                # Make request based on method
                if method.upper() == "POST":
                    request_kwargs["json"] = request_body or {}
                    response = await client.post(data_source_url, **request_kwargs)
                else:
                    response = await client.get(data_source_url, **request_kwargs)
                
                # Check response status
                if response.status_code == 422:
                    error_detail = response.json() if response.content else {}
                    raise Exception(
                        f"422 Unprocessable Entity from {data_source_url}. "
                        f"The API might be expecting specific parameters or request body. "
                        f"Error details: {error_detail}"
                    )
                
                response.raise_for_status()
                
                data = response.json()
                
                # Handle different response formats
                if isinstance(data, list):
                    return data
                elif isinstance(data, dict):
                    # Check common response patterns
                    if 'data' in data:
                        return data['data'] if isinstance(data['data'], list) else [data['data']]
                    elif 'records' in data:
                        return data['records'] if isinstance(data['records'], list) else [data['records']]
                    elif 'results' in data:
                        return data['results'] if isinstance(data['results'], list) else [data['results']]
                    elif 'items' in data:
                        return data['items'] if isinstance(data['items'], list) else [data['items']]
                    else:
                        return [data]
                else:
                    return [data]
                    
        except httpx.HTTPStatusError as e:
            raise Exception(
                f"Failed to fetch data from {data_source_url}: "
                f"Status {e.response.status_code}. Response: {e.response.text[:200]}"
            )
        except httpx.HTTPError as e:
            raise Exception(f"HTTP error fetching data from {data_source_url}: {str(e)}")
        except Exception as e:
            raise Exception(f"Error processing data from source: {str(e)}")
    
    def calculate_bill(
        self,
        billing_profile: BillingProfile,
        data_records: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Calculate the total bill based on billing policy
        
        Args:
            billing_profile: The billing profile with calculation details
            data_records: List of data records fetched from API
            
        Returns:
            Dictionary containing bill calculation details
        """
        record_count = len(data_records)
        
        # Calculate based on billing policy
        if billing_profile.billing_policy == "per_record":
            subtotal = record_count * billing_profile.rate_per_unit
        elif billing_profile.billing_policy == "whole":
            subtotal = billing_profile.rate_per_unit
        else:
            raise ValueError(f"Invalid billing policy: {billing_profile.billing_policy}")
        
        # Add maintenance charges
        maintenance = billing_profile.maintenance_charges or 0.0
        
        # Calculate totals
        total_before_tax = subtotal + maintenance
        
        # Calculate GST (18% - standard rate in India)
        # You can make this configurable if needed
        gst_rate = 0.18
        cgst = total_before_tax * (gst_rate / 2)  # 9% CGST
        sgst = total_before_tax * (gst_rate / 2)  # 9% SGST
        total_gst = cgst + sgst
        
        grand_total = total_before_tax + total_gst
        
        return {
            "billing_profile_id": billing_profile.id,
            "business_name": billing_profile.business_name,
            "billing_date": datetime.now().isoformat(),
            
            # From (Your Company)
            "from_company": {
                "legal_name": billing_profile.from_legal_name,
                "email": billing_profile.from_billing_email,
                "phone": billing_profile.from_phone_number,
                "gst_number": billing_profile.from_gst_number,
                "address": billing_profile.from_billing_address,
            },
            
            # To (Client)
            "to_client": {
                "name": billing_profile.client_name,
                "email": billing_profile.client_billing_email,
                "phone": billing_profile.client_phone_number,
                "gst_number": billing_profile.client_gst_number,
                "address": billing_profile.client_billing_address,
            },
            
            # Calculation details
            "calculation": {
                "billing_policy": billing_profile.billing_policy,
                "record_count": record_count,
                "rate_per_unit": billing_profile.rate_per_unit,
                "subtotal": round(subtotal, 2),
                "maintenance_charges": round(maintenance, 2),
                "total_before_tax": round(total_before_tax, 2),
                "cgst": round(cgst, 2),
                "sgst": round(sgst, 2),
                "total_gst": round(total_gst, 2),
                "grand_total": round(grand_total, 2),
            },
            
            # Data summary
            "data_summary": {
                "total_records": record_count,
                "data_source": billing_profile.data_source_url,
                "sample_records": data_records[:5] if data_records else [],  # First 5 records as sample
            }
        }
    
    async def generate_bill(
        self,
        billing_profile_id: int,
        api_headers: Optional[Dict[str, str]] = None,
        query_params: Optional[Dict[str, Any]] = None,
        request_body: Optional[Dict[str, Any]] = None,
        http_method: str = "GET",
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        auto_date_range: bool = True
    ) -> Dict[str, Any]:
        """
        Complete billing process: fetch data and calculate bill
        
        Args:
            billing_profile_id: ID of the billing profile to use
            api_headers: Optional headers for API authentication
            query_params: Optional query parameters for the API call
            request_body: Optional request body for POST requests
            http_method: HTTP method to use (GET or POST)
            start_date: Optional start date (ISO format: YYYY-MM-DD)
            end_date: Optional end date (ISO format: YYYY-MM-DD)
            auto_date_range: If True, automatically use previous month's date range
            
        Returns:
            Complete bill details
        """
        # Get billing profile
        billing_profile = self.db.query(BillingProfile).filter(
            BillingProfile.id == billing_profile_id
        ).first()
        
        if not billing_profile:
            raise ValueError(f"Billing profile with ID {billing_profile_id} not found")
        
        if not billing_profile.data_source_url:
            raise ValueError("Data source URL not configured for this billing profile")
        
        # Automatically calculate date range if not provided
        if auto_date_range and not start_date and not end_date:
            from datetime import datetime
            from dateutil.relativedelta import relativedelta
            
            # Get previous month's date range
            today = datetime.now()
            first_day_current_month = today.replace(day=1)
            last_day_previous_month = first_day_current_month - relativedelta(days=1)
            first_day_previous_month = last_day_previous_month.replace(day=1)
            
            start_date = first_day_previous_month.strftime("%Y-%m-%d")
            end_date = last_day_previous_month.strftime("%Y-%m-%d")
        
        # Initialize params if not provided
        if query_params is None:
            query_params = {}
        if request_body is None:
            request_body = {}
        
        # Add date range to params
        if start_date and end_date:
            if http_method.upper() == "POST":
                request_body["start_date"] = start_date
                request_body["end_date"] = end_date
            else:
                query_params["start_date"] = start_date
                query_params["end_date"] = end_date
        
        # Fetch data from client's API
        data_records = await self.fetch_data_from_source(
            billing_profile.data_source_url,
            headers=api_headers,
            query_params=query_params,
            request_body=request_body,
            method=http_method
        )
        
        # Calculate bill
        bill = self.calculate_bill(billing_profile, data_records)
        
        # Add date range to bill details
        bill["billing_period"] = {
            "start_date": start_date,
            "end_date": end_date
        }
        
        return bill
    
    def get_billing_profile(self, billing_profile_id: int) -> Optional[BillingProfile]:
        """Get billing profile by ID"""
        return self.db.query(BillingProfile).filter(
            BillingProfile.id == billing_profile_id
        ).first()
    
    def list_billing_profiles(self) -> List[BillingProfile]:
        """List all billing profiles"""
        return self.db.query(BillingProfile).all()