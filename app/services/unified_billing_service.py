# app/services/unified_billing_service.py
from app.services.data_source_service import DataSourceService
from app.services.field_analysis_service import FieldAnalysisService
from app.models.billing_model import BillingProfile

class UnifiedBillingService:
    """
    Unified service that combines:
    - Data discovery
    - Field analysis
    - Billing configuration
    - Bill generation
    """
    
    def __init__(self, db):
        self.db = db
        self.data_source_service = DataSourceService()
        self.field_analysis_service = FieldAnalysisService()
    
    async def analyze_and_suggest(
        self,
        source_type: str,
        source_config: dict
    ) -> dict:
        """
        Step 1 & 2: Discover data and analyze fields
        Returns AI suggestions for configuration
        """
        # Fetch sample data
        records, metadata = await self.data_source_service.fetch_sample_data(
            source_type=source_type,
            source_config=source_config,
            sample_size=10
        )
        
        # Analyze fields
        analysis = self.field_analysis_service.analyze_fields(records)
        
        return {
            "metadata": metadata,
            "sample_data": records[:3],
            "analysis": analysis,
            "suggestions": analysis['suggestions']
        }
    
    def create_profile_from_analysis(
        self,
        analysis_result: dict,
        selected_field: str,
        user_overrides: dict,
        company_info: dict,
        client_info: dict,
        billing_config: dict
    ) -> BillingProfile:
        """
        Step 3: Create billing profile from analysis
        """
        # Find the selected field's details
        field_info = next(
            (f for f in analysis_result['analysis']['fields'] if f['name'] == selected_field),
            None
        )
        
        if not field_info:
            raise ValueError(f"Selected field '{selected_field}' not found in analysis")
        
        # Get AI suggestions
        suggestions = analysis_result['suggestions']
        
        # Determine configuration source
        if selected_field == suggestions.get('billable_field', {}).get('field_name'):
            config_source = 'ai_suggested'
            ai_confidence = suggestions['billable_field'].get('confidence', 0)
        else:
            config_source = 'manual'
            ai_confidence = None
        
        # Apply user overrides or use suggestions
        unit_conversion = user_overrides.get('unit_conversion') or suggestions.get('unit_conversion')
        aggregation_method = user_overrides.get('aggregation_method') or \
                           suggestions.get('aggregation_method', {}).get('method', 'sum')
        
        # Create billing profile
        profile = BillingProfile(
            business_name=billing_config['business_name'],
            
            # Data source
            data_source_type=analysis_result['metadata']['source_type'],
            data_source_config=analysis_result.get('source_config'),
            data_source_url=analysis_result['metadata'].get('url'),
            
            # Company info
            from_legal_name=company_info['legal_name'],
            from_billing_email=company_info['email'],
            from_phone_number=company_info.get('phone'),
            from_gst_number=company_info.get('gst_number'),
            from_billing_address=company_info['address'],
            
            # Client info
            client_name=client_info['name'],
            client_billing_email=client_info['email'],
            client_phone_number=client_info.get('phone'),
            client_gst_number=client_info.get('gst_number'),
            client_billing_address=client_info['address'],
            
            # Field configuration
            discovered_fields=analysis_result['analysis']['fields'],
            selected_field_name=selected_field,
            field_data_type=field_info['type'],
            unit_conversion=unit_conversion,
            aggregation_method=aggregation_method,
            
            # Configuration metadata
            config_source=config_source,
            ai_confidence=ai_confidence,
            
            # Billing details
            billing_policy=billing_config['billing_policy'],
            rate_per_unit=billing_config['rate_per_unit'],
            maintenance_charges=billing_config.get('maintenance_charges', 0.0),
            pricing_tiers=billing_config.get('pricing_tiers')
        )
        
        # Save
        self.db.add(profile)
        self.db.commit()
        self.db.refresh(profile)
        
        return profile
    
    async def generate_bill(self, profile_id: int, start_date: str, end_date: str) -> dict:
        """
        Step 4: Generate bill using discovered configuration
        """
        profile = self.db.query(BillingProfile).filter(
            BillingProfile.id == profile_id
        ).first()
        
        if not profile:
            raise ValueError(f"Profile {profile_id} not found")
        
        # Fetch data using stored source configuration
        source_config = profile.data_source_config or {}
        source_config['query_params'] = {
            'start_date': start_date,
            'end_date': end_date
        }
        
        records, metadata = await self.data_source_service.fetch_sample_data(
            source_type=profile.data_source_type,
            source_config=source_config,
            sample_size=None  # Fetch all
        )
        
        # Extract billable values
        field_name = profile.selected_field_name
        conversion = profile.unit_conversion or {}
        multiplier = conversion.get('multiplier', 1.0)
        
        values = []
        for record in records:
            value = record.get(field_name)
            if value is not None:
                try:
                    values.append(float(value) * multiplier)
                except (ValueError, TypeError):
                    pass
        
        # Aggregate
        if profile.aggregation_method == 'sum':
            total_units = sum(values)
        elif profile.aggregation_method == 'count':
            total_units = len(values)
        elif profile.aggregation_method == 'average':
            total_units = sum(values) / len(values) if values else 0
        elif profile.aggregation_method == 'max':
            total_units = max(values) if values else 0
        else:
            total_units = sum(values)
        
        # Calculate cost
        if profile.billing_policy == 'usage_based':
            subtotal = total_units * profile.rate_per_unit
        elif profile.billing_policy == 'per_record':
            subtotal = len(records) * profile.rate_per_unit
        else:
            subtotal = profile.rate_per_unit
        
        # Add maintenance and tax
        maintenance = profile.maintenance_charges or 0.0
        total_before_tax = subtotal + maintenance
        
        gst_rate = 0.18
        cgst = total_before_tax * (gst_rate / 2)
        sgst = total_before_tax * (gst_rate / 2)
        grand_total = total_before_tax + cgst + sgst
        
        return {
            "profile_id": profile.id,
            "business_name": profile.business_name,
            "billing_period": {"start": start_date, "end": end_date},
            "calculation": {
                "field_used": field_name,
                "total_records": len(records),
                "total_units": round(total_units, 2),
                "aggregation_method": profile.aggregation_method,
                "rate_per_unit": profile.rate_per_unit,
                "subtotal": round(subtotal, 2),
                "maintenance": round(maintenance, 2),
                "total_before_tax": round(total_before_tax, 2),
                "cgst": round(cgst, 2),
                "sgst": round(sgst, 2),
                "grand_total": round(grand_total, 2)
            },
            "configuration_info": {
                "config_source": profile.config_source,
                "ai_confidence": profile.ai_confidence
            }
        }