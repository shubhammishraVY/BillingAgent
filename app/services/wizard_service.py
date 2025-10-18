# app/services/wizard_service.py
from typing import Dict, List, Any, Optional
import statistics

class WizardService:
    """
    Guides users through billing configuration step-by-step
    Each step is context-aware based on previous choices
    """
    
    def __init__(self):
        self.steps = [
            'field_selection',
            'unit_conversion',
            'aggregation_method',
            'billing_policy',
            'additional_charges',
            'date_filtering',
            'preview_confirmation'
        ]
    
    def get_field_selection_options(
        self,
        analysis_results: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Step 1: Generate field selection options
        Shows all numeric fields + "count records" option
        """
        fields = analysis_results.get('fields', [])
        suggestions = analysis_results.get('suggestions', {})
        
        # Get numeric fields (billable candidates)
        numeric_fields = [
            f for f in fields 
            if f['type'] == 'number' and f.get('is_billable_candidate', False)
        ]
        
        # Sort by billable confidence
        numeric_fields.sort(
            key=lambda x: x.get('billable_confidence', 0),
            reverse=True
        )
        
        # Format for UI
        options = []
        for field in numeric_fields:
            option = {
                'field_name': field['name'],
                'type': field['type'],
                'stats': {
                    'min': field.get('min'),
                    'max': field.get('max'),
                    'avg': field.get('avg'),
                    'sample_values': field.get('sample_values', [])[:5]
                },
                'confidence': field.get('billable_confidence', 0),
                'is_ai_suggested': False,
                'reason': ''
            }
            
            # Check if this is the AI-suggested field
            ai_suggested_field = suggestions.get('billable_field', {}).get('field_name')
            if field['name'] == ai_suggested_field:
                option['is_ai_suggested'] = True
                option['reason'] = suggestions['billable_field'].get('reason', '')
            
            options.append(option)
        
        # Add "count records" option
        options.append({
            'field_name': '__record_count__',
            'type': 'count',
            'stats': {
                'total_records': analysis_results.get('total_records_analyzed', 0)
            },
            'confidence': 0.5,
            'is_ai_suggested': False,
            'reason': 'Charge per transaction/record regardless of field values'
        })
        
        return {
            'step': 'field_selection',
            'options': options,
            'ai_recommendation': ai_suggested_field if numeric_fields else '__record_count__'
        }
    
    def get_unit_conversion_options(
        self,
        selected_field: str,
        field_info: Dict[str, Any],
        analysis_results: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """
        Step 2: Generate unit conversion options
        Only shown if user selected a numeric field (not count)
        """
        if selected_field == '__record_count__':
            return None  # Skip this step
        
        suggestions = analysis_results.get('suggestions', {})
        unit_conv = suggestions.get('unit_conversion', {})
        
        field_name_lower = selected_field.lower()
        max_val = field_info.get('max', 0)
        
        # Detect likely conversions based on field name and values
        conversions = []
        
        # Duration/Time fields
        if any(keyword in field_name_lower for keyword in ['duration', 'time', 'elapsed']):
            conversions = [
                {
                    'from_unit': 'seconds',
                    'to_unit': 'minutes',
                    'multiplier': 1/60,
                    'is_suggested': max_val > 1000,
                    'reason': 'Large values suggest seconds' if max_val > 1000 else ''
                },
                {
                    'from_unit': 'minutes',
                    'to_unit': 'minutes',
                    'multiplier': 1.0,
                    'is_suggested': 60 < max_val < 1000,
                    'reason': 'Values appear to be in minutes'
                },
                {
                    'from_unit': 'hours',
                    'to_unit': 'minutes',
                    'multiplier': 60.0,
                    'is_suggested': max_val < 60,
                    'reason': 'Small values suggest hours'
                }
            ]
        
        # Amount/Money fields
        elif any(keyword in field_name_lower for keyword in ['amount', 'price', 'cost', 'cents']):
            conversions = [
                {
                    'from_unit': 'cents',
                    'to_unit': 'dollars',
                    'multiplier': 0.01,
                    'is_suggested': max_val > 1000 and not field_info.get('has_decimals', False),
                    'reason': 'Large integers suggest cents'
                },
                {
                    'from_unit': 'dollars',
                    'to_unit': 'dollars',
                    'multiplier': 1.0,
                    'is_suggested': field_info.get('has_decimals', False),
                    'reason': 'Decimal values suggest dollars already'
                }
            ]
        
        # Storage/Size fields
        elif any(keyword in field_name_lower for keyword in ['storage', 'size', 'bytes', 'data']):
            conversions = [
                {
                    'from_unit': 'bytes',
                    'to_unit': 'MB',
                    'multiplier': 1/(1024*1024),
                    'is_suggested': max_val > 1000000,
                    'reason': 'Large values suggest bytes'
                },
                {
                    'from_unit': 'KB',
                    'to_unit': 'MB',
                    'multiplier': 1/1024,
                    'is_suggested': 1000 < max_val < 1000000,
                    'reason': 'Values suggest KB'
                },
                {
                    'from_unit': 'MB',
                    'to_unit': 'GB',
                    'multiplier': 1/1024,
                    'is_suggested': max_val > 1000,
                    'reason': 'Values in thousands suggest MB'
                }
            ]
        
        # Generic numeric field
        else:
            conversions = [
                {
                    'from_unit': 'units',
                    'to_unit': 'units',
                    'multiplier': 1.0,
                    'is_suggested': True,
                    'reason': 'No conversion needed'
                }
            ]
        
        # Add custom option
        conversions.append({
            'from_unit': 'custom',
            'to_unit': 'custom',
            'multiplier': None,
            'is_suggested': False,
            'reason': 'Specify your own conversion multiplier'
        })
        
        return {
            'step': 'unit_conversion',
            'field_name': selected_field,
            'conversions': conversions
        }
    
    def get_aggregation_options(
        self,
        selected_field: str,
        field_info: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Step 3: Generate aggregation method options
        Context-aware based on field type
        """
        if selected_field == '__record_count__':
            # Only count option
            return {
                'step': 'aggregation_method',
                'options': [
                    {
                        'method': 'count',
                        'label': 'Count Records',
                        'description': 'Count total number of records/transactions',
                        'example': 'Example: 157 records = 157 billable units',
                        'is_suggested': True,
                        'reason': 'Only option for record counting'
                    }
                ],
                'ai_recommendation': 'count'
            }
        
        # For numeric fields, offer multiple aggregation methods
        sample_values = field_info.get('sample_values', [120, 450, 80])[:3]
        
        options = [
            {
                'method': 'sum',
                'label': 'Sum (Total)',
                'description': 'Add up all values to get total billable units',
                'example': f"Example: {' + '.join(map(str, sample_values))} = {sum(sample_values)}",
                'is_suggested': True,
                'reason': 'Most common for usage-based billing'
            },
            {
                'method': 'count',
                'label': 'Count Records',
                'description': 'Count number of records, ignore field values',
                'example': f"Example: {len(sample_values)} records = {len(sample_values)} units",
                'is_suggested': False,
                'reason': 'Use if you want to charge per transaction'
            },
            {
                'method': 'average',
                'label': 'Average (Mean)',
                'description': 'Calculate average value across all records',
                'example': f"Example: ({' + '.join(map(str, sample_values))}) / {len(sample_values)} = {statistics.mean(sample_values):.2f}",
                'is_suggested': False,
                'reason': 'Useful for averaging metrics like response time'
            },
            {
                'method': 'max',
                'label': 'Maximum',
                'description': 'Take the highest value from all records',
                'example': f"Example: Max({', '.join(map(str, sample_values))}) = {max(sample_values)}",
                'is_suggested': False,
                'reason': 'Charge based on peak usage'
            },
            {
                'method': 'min',
                'label': 'Minimum',
                'description': 'Take the lowest value from all records',
                'example': f"Example: Min({', '.join(map(str, sample_values))}) = {min(sample_values)}",
                'is_suggested': False,
                'reason': 'Rarely used, but available'
            }
        ]
        
        return {
            'step': 'aggregation_method',
            'options': options,
            'ai_recommendation': 'sum'
        }
    
    def get_billing_policy_options(self) -> Dict[str, Any]:
        """
        Step 4: Generate billing policy options
        """
        return {
            'step': 'billing_policy',
            'options': [
                {
                    'policy': 'usage_based',
                    'label': 'Usage-Based (Pay per unit)',
                    'icon': '💰',
                    'description': 'Charge a fixed rate per billable unit',
                    'example': 'Example: 650 minutes × $0.10/min = $65.00',
                    'requires': ['rate_per_unit'],
                    'supports_tiers': True,
                    'is_suggested': True
                },
                {
                    'policy': 'per_record',
                    'label': 'Per-Record (Pay per transaction)',
                    'icon': '📄',
                    'description': 'Charge a fixed rate per record/transaction',
                    'example': 'Example: 157 calls × $0.50/call = $78.50',
                    'requires': ['rate_per_record'],
                    'supports_tiers': True,
                    'is_suggested': False
                },
                {
                    'policy': 'flat_rate',
                    'label': 'Flat Rate (Fixed fee)',
                    'icon': '💵',
                    'description': 'Charge a fixed monthly/period fee regardless of usage',
                    'example': 'Example: $99.00/month',
                    'requires': ['fixed_amount'],
                    'supports_tiers': False,
                    'is_suggested': False
                },
                {
                    'policy': 'tiered',
                    'label': 'Tiered Pricing (Volume discounts)',
                    'icon': '📊',
                    'description': 'Different rates for different usage levels',
                    'example': 'Example: 0-1000 @ $1.00, 1001-5000 @ $0.80',
                    'requires': ['tiers'],
                    'supports_tiers': True,
                    'is_suggested': False
                }
            ]
        }
    
    def get_additional_charges_options(self) -> Dict[str, Any]:
        """
        Step 5: Additional charges configuration
        """
        return {
            'step': 'additional_charges',
            'options': [
                {
                    'charge_type': 'maintenance_fee',
                    'label': 'Maintenance/Setup Fee',
                    'description': 'Fixed monthly or one-time charge',
                    'input_type': 'amount',
                    'default': 0
                },
                {
                    'charge_type': 'discount',
                    'label': 'Discount',
                    'description': 'Reduce the total bill',
                    'input_type': 'discount',
                    'options': ['fixed_amount', 'percentage'],
                    'default': 0
                },
                {
                    'charge_type': 'credit',
                    'label': 'Credit/Prepayment',
                    'description': 'Apply existing credit balance',
                    'input_type': 'amount',
                    'default': 0
                },
                {
                    'charge_type': 'minimum_charge',
                    'label': 'Minimum Commitment',
                    'description': 'Charge at least this amount even if usage is lower',
                    'input_type': 'amount',
                    'default': None
                },
                {
                    'charge_type': 'tax',
                    'label': 'Tax (GST/VAT)',
                    'description': 'Apply tax on subtotal',
                    'input_type': 'tax',
                    'options': ['single', 'split_gst'],
                    'default': 0
                }
            ]
        }
    
    def get_date_filtering_options(
        self,
        analysis_results: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Step 6: Date field selection
        """
        fields = analysis_results.get('fields', [])
        
        # Get date fields
        date_fields = [f for f in fields if f['type'] == 'date']
        
        options = []
        for field in date_fields:
            options.append({
                'field_name': field['name'],
                'format': field.get('format_detected', 'unknown'),
                'sample_value': field.get('sample_values', [''])[0],
                'is_suggested': False
            })
        
        # Check AI suggestion
        suggestions = analysis_results.get('suggestions', {})
        suggested_date_field = suggestions.get('date_field', {}).get('field_name')
        
        for option in options:
            if option['field_name'] == suggested_date_field:
                option['is_suggested'] = True
        
        return {
            'step': 'date_filtering',
            'options': options,
            'ai_recommendation': suggested_date_field if date_fields else None,
            'period_options': [
                {'value': 'previous_month', 'label': 'Previous Month (default)'},
                {'value': 'current_month', 'label': 'Current Month'},
                {'value': 'custom', 'label': 'Custom Date Range'},
                {'value': 'client_specified', 'label': 'Let client specify when generating'}
            ]
        }
    
    def generate_preview(
        self,
        wizard_config: Dict[str, Any],
        analysis_results: Dict[str, Any],
        sample_data: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Step 7: Generate preview with sample calculation
        """
        # Extract configuration
        selected_field = wizard_config.get('billable_field')
        conversion = wizard_config.get('unit_conversion', {})
        aggregation = wizard_config.get('aggregation_method')
        policy = wizard_config.get('billing_policy')
        rate = wizard_config.get('rate_per_unit', 0)
        
        # Calculate with sample data
        if selected_field == '__record_count__':
            billable_units = len(sample_data)
            calculation_steps = [
                f"{len(sample_data)} records found"
            ]
        else:
            # Extract values from sample data
            values = [
                record.get(selected_field, 0) 
                for record in sample_data 
                if record.get(selected_field) is not None
            ]
            
            # Apply conversion
            multiplier = conversion.get('multiplier', 1.0)
            converted_values = [v * multiplier for v in values]
            
            # Apply aggregation
            if aggregation == 'sum':
                billable_units = sum(converted_values)
            elif aggregation == 'count':
                billable_units = len(converted_values)
            elif aggregation == 'average':
                billable_units = statistics.mean(converted_values) if converted_values else 0
            elif aggregation == 'max':
                billable_units = max(converted_values) if converted_values else 0
            elif aggregation == 'min':
                billable_units = min(converted_values) if converted_values else 0
            else:
                billable_units = 0
            
            calculation_steps = [
                f"{len(sample_data)} records found",
                f"Field: {selected_field}",
                f"Total value: {sum(values):.2f} {conversion.get('from_unit', 'units')}",
                f"Converted: {sum(converted_values):.2f} {conversion.get('to_unit', 'units')}" if multiplier != 1.0 else None,
                f"Aggregated ({aggregation}): {billable_units:.2f}"
            ]
            calculation_steps = [step for step in calculation_steps if step]
        
        # Calculate charges
        usage_charge = billable_units * rate
        maintenance = wizard_config.get('maintenance_fee', 0)
        discount_config = wizard_config.get('discount', {})
        
        if discount_config.get('type') == 'percentage':
            discount = usage_charge * (discount_config.get('value', 0) / 100)
        else:
            discount = discount_config.get('value', 0)
        
        subtotal = usage_charge + maintenance - discount
        
        # Apply minimum charge
        minimum = wizard_config.get('minimum_charge')
        if minimum and subtotal < minimum:
            subtotal = minimum
            calculation_steps.append(f"Minimum charge applied: ${minimum:.2f}")
        
        # Calculate tax
        tax_config = wizard_config.get('tax', {})
        tax_rate = tax_config.get('rate', 0) / 100
        
        if tax_config.get('split', False):
            cgst = subtotal * (tax_rate / 2)
            sgst = subtotal * (tax_rate / 2)
            total_tax = cgst + sgst
            tax_breakdown = {'CGST': cgst, 'SGST': sgst}
        else:
            total_tax = subtotal * tax_rate
            tax_breakdown = {'Tax': total_tax}
        
        grand_total = subtotal + total_tax
        
        return {
            'step': 'preview_confirmation',
            'calculation_steps': calculation_steps,
            'breakdown': {
                'records_found': len(sample_data),
                'billable_units': billable_units,
                'usage_charge': usage_charge,
                'maintenance_fee': maintenance,
                'discount': discount,
                'subtotal': subtotal,
                'tax_breakdown': tax_breakdown,
                'total_tax': total_tax,
                'grand_total': grand_total
            },
            'summary': wizard_config
        }