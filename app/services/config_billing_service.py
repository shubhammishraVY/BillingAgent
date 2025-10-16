# app/services/config_billing_service.py
import httpx
from typing import Dict, List, Any, Optional
from datetime import datetime
from dateutil.relativedelta import relativedelta
from sqlalchemy.orm import Session
from app.models.billing_model import BillingProfile
import math


class ConfigBillingService:
    """Configuration-based billing service - fast, reliable, no AI needed"""
    
    def __init__(self, db: Session):
        self.db = db
    
    async def fetch_data_from_source(
        self,
        data_source_url: str,
        query_params: Optional[Dict[str, Any]] = None,
        headers: Optional[Dict[str, str]] = None,
        timeout: float = 30.0
    ) -> List[Dict[str, Any]]:
        """Fetch data from API endpoint"""
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                response = await client.get(
                    data_source_url,
                    params=query_params or {},
                    headers=headers or {}
                )
                response.raise_for_status()
                data = response.json()
                
                print(" Total calls: ", data["total_calls"])

                # Handle different response formats
                if isinstance(data, list):
                    return data
                elif isinstance(data, dict):
                    # Common API response patterns
                    for key in ['data', 'calls', 'records', 'results', 'items']:
                        if key in data and isinstance(data[key], list):
                            return data[key]
                    return [data]
                return []
        except Exception as e:
            raise Exception(f"Error fetching data: {str(e)}")
    
    def extract_billable_value(
        self,
        record: Dict[str, Any],
        field_path: str,
        multiplier: float = 1.0
    ) -> float:
        """
        Extract billable value from a record
        
        Examples:
        - field_path="billed_minutes" -> record["billed_minutes"]
        - field_path="call.duration" -> record["call"]["duration"]
        """
        if not field_path:
            return 1.0  # Default: count as 1 unit per record
        
        # Navigate nested fields
        value = record
        for key in field_path.split("."):
            if isinstance(value, dict):
                value = value.get(key, 0)
            else:
                value = 0
                break
        
        try:
            return math.ceil(float(value) * multiplier)
        except (ValueError, TypeError):
            return 0.0
    
    def aggregate_values(
        self,
        data_records: List[Dict[str, Any]],
        field_mapping: Dict[str, Any],
        aggregation_config: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Aggregate billable values based on configuration
        """
        billable_field = field_mapping.get("billable_field", "")
        multiplier = field_mapping.get("multiplier", 1.0)
        method = aggregation_config.get("method", "count").lower()
        
        # Extract all billable values
        values = [
            self.extract_billable_value(record, billable_field, multiplier)
            for record in data_records
        ]
        
        # Aggregate based on method
        if method == "sum":
            total = sum(values)
        elif method == "count":
            total = len(values)
        elif method == "average" or method == "avg":
            total = sum(values) / len(values) if values else 0.0
        elif method == "max":
            total = max(values) if values else 0.0
        elif method == "min":
            total = min(values) if values else 0.0
        else:
            total = sum(values)  # default to sum
        
        return {
            "total_units": round(total, 2),
            "record_count": len(values),
            "method": method,
            "sample_values": values[:5]  # First 5 for debugging
        }
    
    def calculate_cost_with_tiers(
        self,
        total_units: float,
        pricing_tiers: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Calculate cost using tiered pricing
        
        Example tiers:
        [
            {"min": 0, "max": 1000, "rate": 1.0},
            {"min": 1000, "max": 5000, "rate": 0.8},
            {"min": 5000, "max": None, "rate": 0.6}
        ]
        """
        if not pricing_tiers:
            return None
        
        # Sort tiers by min value
        sorted_tiers = sorted(pricing_tiers, key=lambda x: x.get("min", 0))
        
        tiers_breakdown = []
        total_cost = 0.0
        remaining_units = total_units
        
        for tier in sorted_tiers:
            if remaining_units <= 0:
                break
            
            tier_min = tier.get("min", 0)
            tier_max = tier.get("max")
            rate = tier.get("rate", 0)
            
            # Calculate units in this tier
            if tier_max is None:
                # Last tier (unlimited)
                units_in_tier = remaining_units
            else:
                tier_range = tier_max - tier_min
                units_in_tier = min(remaining_units, tier_range)
            
            tier_cost = units_in_tier * rate
            total_cost += tier_cost
            
            tiers_breakdown.append({
                "range": f"{tier_min}-{tier_max if tier_max else '∞'}",
                "units": round(units_in_tier, 2),
                "rate": rate,
                "cost": round(tier_cost, 2)
            })
            
            remaining_units -= units_in_tier
        
        return {
            "tiers_breakdown": tiers_breakdown,
            "total_cost": round(total_cost, 2)
        }
    
    async def generate_bill(
        self,
        billing_profile_id: int,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        api_headers: Optional[Dict[str, str]] = None
    ) -> Dict[str, Any]:
        """
        Generate bill using configuration-based approach
        """
        # Get billing profile
        billing_profile = self.db.query(BillingProfile).filter(
            BillingProfile.id == billing_profile_id
        ).first()
        
        if not billing_profile:
            raise ValueError(f"Billing profile with ID {billing_profile_id} not found")
        
        if not billing_profile.data_source_url:
            raise ValueError("Data source URL not configured")
        
        # Auto-calculate dates if not provided
        if not start_date or not end_date:
            today = datetime.now()
            first_day_current_month = today.replace(day=1)
            last_day_previous_month = first_day_current_month - relativedelta(days=1)
            first_day_previous_month = last_day_previous_month.replace(day=1)
            
            start_date = start_date or first_day_previous_month.strftime("%Y-%m-%d")
            end_date = end_date or last_day_previous_month.strftime("%Y-%m-%d")
        
        # Fetch data
        query_params = {"start_date": start_date, "end_date": end_date}
        data_records = await self.fetch_data_from_source(
            billing_profile.data_source_url,
            query_params=query_params,
            headers=api_headers
        )
        
        if not data_records:
            raise ValueError("No data records found for the specified period")
        
        # Get configuration
        field_mapping = billing_profile.field_mapping or {"billable_field": "", "multiplier": 1.0}
        aggregation_config = billing_profile.aggregation_config or {"method": "count"}
        pricing_tiers = billing_profile.pricing_tiers
        
        # Aggregate values
        aggregation_result = self.aggregate_values(
            data_records,
            field_mapping,
            aggregation_config
        )
        
        total_units = aggregation_result["total_units"]
        record_count = aggregation_result["record_count"]
        
        # Calculate cost based on billing policy
        policy = billing_profile.billing_policy
        tier_breakdown = None
        
        if policy == "tiered" and pricing_tiers:
            # Use tiered pricing
            tier_result = self.calculate_cost_with_tiers(total_units, pricing_tiers)
            subtotal = tier_result["total_cost"]
            tier_breakdown = tier_result["tiers_breakdown"]
            
        elif policy == "usage_based":
            # Charge based on total units calculated
            subtotal = total_units * billing_profile.rate_per_unit
            
        elif policy == "per_record":
            # Charge per record/transaction
            subtotal = record_count * billing_profile.rate_per_unit
            
        else:  # "whole" or default
            # Flat rate
            subtotal = billing_profile.rate_per_unit
        
        # Add maintenance charges
        maintenance = billing_profile.maintenance_charges or 0.0
        total_before_tax = subtotal + maintenance
        
        # Calculate GST (18% in India: 9% CGST + 9% SGST)
        gst_rate = 0.18
        cgst = total_before_tax * (gst_rate / 2)
        sgst = total_before_tax * (gst_rate / 2)
        total_gst = cgst + sgst
        grand_total = total_before_tax + total_gst
        
        # Build bill response
        bill = {
            "billing_profile_id": billing_profile.id,
            "business_name": billing_profile.business_name,
            "billing_date": datetime.now().isoformat(),
            "billing_period": {
                "start_date": start_date,
                "end_date": end_date
            },
            
            "from_company": {
                "legal_name": billing_profile.from_legal_name,
                "email": billing_profile.from_billing_email,
                "phone": billing_profile.from_phone_number,
                "gst_number": billing_profile.from_gst_number,
                "address": billing_profile.from_billing_address,
            },
            
            "to_client": {
                "name": billing_profile.client_name,
                "email": billing_profile.client_billing_email,
                "phone": billing_profile.client_phone_number,
                "gst_number": billing_profile.client_gst_number,
                "address": billing_profile.client_billing_address,
            },
            
            "calculation": {
                "data_type": billing_profile.data_type or "generic",
                "billing_policy": policy,
                "total_records": record_count,
                "total_billable_units": total_units,
                "aggregation_method": aggregation_result["method"],
                "rate_per_unit": billing_profile.rate_per_unit,
                "subtotal": round(subtotal, 2),
                "maintenance_charges": round(maintenance, 2),
                "total_before_tax": round(total_before_tax, 2),
                "cgst": round(cgst, 2),
                "sgst": round(sgst, 2),
                "total_gst": round(total_gst, 2),
                "grand_total": round(grand_total, 2),
            },
            
            "data_summary": {
                "data_source": billing_profile.data_source_url,
                "total_records": record_count,
                "sample_records": data_records[:3],
                "aggregation_details": aggregation_result
            }
        }
        
        # Add tier breakdown if applicable
        if tier_breakdown:
            bill["calculation"]["tier_breakdown"] = tier_breakdown
        
        return bill
    
    def get_billing_profile(self, billing_profile_id: int) -> Optional[BillingProfile]:
        """Get billing profile by ID"""
        return self.db.query(BillingProfile).filter(
            BillingProfile.id == billing_profile_id
        ).first()
    
    def list_billing_profiles(self) -> List[BillingProfile]:
        """List all billing profiles"""
        return self.db.query(BillingProfile).all()