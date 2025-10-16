# app/services/ai_verification_service.py
import json
import openai
from typing import Dict, Any, Optional, List
from pydantic import BaseModel, Field
from datetime import datetime


class BillingConfigSuggestion(BaseModel):
    """Structured output from AI analysis"""
    data_type: str = Field(description="Type of data: call_logs, transactions, units_sold, api_calls, storage_usage, generic")
    billable_field: str = Field(description="Field containing the billable value")
    multiplier: float = Field(description="Unit conversion multiplier")
    aggregation_method: str = Field(description="How to aggregate: sum, count, average, max, min")
    recommended_billing_policy: str = Field(description="Suggested policy: usage_based, per_record, whole, tiered")
    suggested_rate_per_unit: Optional[float] = Field(description="Suggested rate (if determinable)", default=None)
    confidence_score: float = Field(description="Confidence in analysis (0-1)")
    reasoning: str = Field(description="Explanation of the analysis")
    warnings: List[str] = Field(description="Any warnings or concerns", default_factory=list)
    field_exists: bool = Field(description="Whether the billable_field exists in data")
    suggested_pricing_tiers: Optional[List[Dict[str, Any]]] = Field(description="Suggested tiered pricing if applicable", default=None)


class AIVerificationService:
    """
    AI-powered verification service to validate and suggest billing configurations.
    This service is pluggable and can be enabled/disabled via configuration.
    """
    
    def __init__(self, openai_api_key: Optional[str] = None, enabled: bool = True):
        self.enabled = enabled and openai_api_key is not None
        if self.enabled:
            openai.api_key = openai_api_key
    
    def is_enabled(self) -> bool:
        """Check if AI verification is enabled"""
        return self.enabled
    
    async def analyze_and_verify_config(
        self,
        sample_record: Dict[str, Any],
        current_config: Dict[str, Any],
        business_context: str = ""
    ) -> BillingConfigSuggestion:
        """
        Analyze a sample data record and verify/suggest billing configuration
        
        Args:
            sample_record: One record from the API response
            current_config: Current billing profile configuration
            business_context: Additional context about the business/service
            
        Returns:
            BillingConfigSuggestion with verified/suggested configuration
        """
        if not self.enabled:
            raise Exception("AI verification is not enabled. Set OPENAI_API_KEY to enable.")
        
        # Prepare the prompt
        prompt = self._build_verification_prompt(sample_record, current_config, business_context)
        
        try:
            # Call OpenAI API with structured output
            response = openai.ChatCompletion.create(
                model="gpt-4o",  # or "gpt-4-turbo" or "gpt-3.5-turbo"
                messages=[
                    {
                        "role": "system",
                        "content": """You are an expert billing system analyst. Your job is to:
1. Analyze data structure and identify billable fields
2. Verify if the current billing configuration matches the data
3. Suggest improvements or corrections
4. Provide clear reasoning for your recommendations
5. Flag any mismatches or concerns

Be precise, analytical, and helpful."""
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                response_format={"type": "json_object"},
                temperature=0.3  # Lower temperature for more consistent analysis
            )
            
            # Parse the response
            ai_response = json.loads(response.choices[0].message.content)
            
            # Validate and return structured response
            return BillingConfigSuggestion(**ai_response)
            
        except Exception as e:
            raise Exception(f"AI verification failed: {str(e)}")
    
    def _build_verification_prompt(
        self,
        sample_record: Dict[str, Any],
        current_config: Dict[str, Any],
        business_context: str
    ) -> str:
        """Build the verification prompt for GPT"""
        
        sample_json = json.dumps(sample_record, indent=2)
        config_json = json.dumps(current_config, indent=2)
        
        prompt = f"""
# Billing Configuration Verification Task

## Business Context
{business_context if business_context else "No additional context provided"}

## Sample Data Record
```json
{sample_json}
```

## Current Billing Configuration
```json
{config_json}
```

## Your Task

Analyze the sample data record and verify the billing configuration. Provide your analysis in the following JSON format:

```json
{{
  "data_type": "string - one of: call_logs, transactions, units_sold, api_calls, storage_usage, generic",
  "billable_field": "string - field name containing the billable value",
  "multiplier": number - unit conversion multiplier needed,
  "aggregation_method": "string - one of: sum, count, average, max, min",
  "recommended_billing_policy": "string - one of: usage_based, per_record, whole, tiered",
  "suggested_rate_per_unit": number or null - if you can determine a reasonable rate,
  "confidence_score": number between 0 and 1,
  "reasoning": "string - explain your analysis and recommendations",
  "warnings": ["array of strings - any concerns or mismatches found"],
  "field_exists": boolean - does the billable_field exist in the data?,
  "suggested_pricing_tiers": [array of tier objects] or null
}}
```

## Analysis Guidelines

1. **Data Type Identification:**
   - Look at field names and values
   - Identify the business domain (telecom, finance, storage, etc.)

2. **Billable Field Verification:**
   - Check if the configured billable_field exists in the sample
   - Verify the field contains numeric values
   - Suggest alternatives if the field is missing or incorrect

3. **Multiplier Calculation:**
   - Determine if unit conversion is needed
   - Example: duration in seconds but billing per minute → multiplier = 0.0167 (1/60)
   - Example: amount in cents but billing in dollars → multiplier = 0.01

4. **Aggregation Method:**
   - For time/usage: usually "sum"
   - For counting items: "count"
   - For peak usage: "max"

5. **Billing Policy:**
   - usage_based: when billing per calculated units (minutes, GB, etc.)
   - per_record: when billing per transaction/call
   - whole: flat rate regardless of usage
   - tiered: recommend if volume discounts make sense

6. **Rate Verification:**
   - You cannot determine the actual rate from data alone
   - Set suggested_rate_per_unit to null unless context provides rate info

7. **Warnings:**
   - Flag if billable_field doesn't exist
   - Flag if multiplier seems wrong
   - Flag if aggregation doesn't match data type
   - Flag any configuration mismatches

8. **Tiered Pricing:**
   - Only suggest if it makes sense for the data type
   - Provide reasonable tier breakpoints based on typical usage patterns

## Example Response

For call logs data with duration in seconds:
```json
{{
  "data_type": "call_logs",
  "billable_field": "duration",
  "multiplier": 0.0167,
  "aggregation_method": "sum",
  "recommended_billing_policy": "usage_based",
  "suggested_rate_per_unit": null,
  "confidence_score": 0.95,
  "reasoning": "This is call log data with duration in seconds. To bill per minute, multiply by 0.0167 (1/60). Sum aggregation is appropriate to get total talk time. Usage-based billing makes sense for telecom.",
  "warnings": [],
  "field_exists": true,
  "suggested_pricing_tiers": [
    {{"min": 0, "max": 1000, "rate": "RATE_TBD"}},
    {{"min": 1000, "max": 5000, "rate": "RATE_TBD_DISCOUNTED"}},
    {{"min": 5000, "max": null, "rate": "RATE_TBD_HEAVILY_DISCOUNTED"}}
  ]
}}
```

Now analyze the provided data and configuration.
"""
        return prompt
    
    def compare_configs(
        self,
        current_config: Dict[str, Any],
        ai_suggestion: BillingConfigSuggestion
    ) -> Dict[str, Any]:
        """
        Compare current configuration with AI suggestions and highlight differences
        
        Returns:
            Dictionary with comparison results and recommended actions
        """
        differences = []
        recommendations = []
        
        # Check data_type
        if current_config.get("data_type") != ai_suggestion.data_type:
            differences.append({
                "field": "data_type",
                "current": current_config.get("data_type"),
                "suggested": ai_suggestion.data_type,
                "severity": "medium"
            })
            recommendations.append(f"Consider changing data_type from '{current_config.get('data_type')}' to '{ai_suggestion.data_type}'")
        
        # Check billable_field
        current_field = current_config.get("field_mapping", {}).get("billable_field")
        if current_field != ai_suggestion.billable_field:
            differences.append({
                "field": "billable_field",
                "current": current_field,
                "suggested": ai_suggestion.billable_field,
                "severity": "high" if not ai_suggestion.field_exists else "medium"
            })
            if not ai_suggestion.field_exists:
                recommendations.append(f"⚠️ CRITICAL: Field '{current_field}' does not exist in data. Use '{ai_suggestion.billable_field}' instead.")
            else:
                recommendations.append(f"Consider using '{ai_suggestion.billable_field}' as billable field")
        
        # Check multiplier
        current_multiplier = current_config.get("field_mapping", {}).get("multiplier", 1.0)
        if abs(current_multiplier - ai_suggestion.multiplier) > 0.0001:
            differences.append({
                "field": "multiplier",
                "current": current_multiplier,
                "suggested": ai_suggestion.multiplier,
                "severity": "high"
            })
            recommendations.append(f"Multiplier should be {ai_suggestion.multiplier} (currently {current_multiplier})")
        
        # Check aggregation method
        current_agg = current_config.get("aggregation_config", {}).get("method")
        if current_agg != ai_suggestion.aggregation_method:
            differences.append({
                "field": "aggregation_method",
                "current": current_agg,
                "suggested": ai_suggestion.aggregation_method,
                "severity": "medium"
            })
            recommendations.append(f"Aggregation method should be '{ai_suggestion.aggregation_method}' (currently '{current_agg}')")
        
        # Check billing policy
        if current_config.get("billing_policy") != ai_suggestion.recommended_billing_policy:
            differences.append({
                "field": "billing_policy",
                "current": current_config.get("billing_policy"),
                "suggested": ai_suggestion.recommended_billing_policy,
                "severity": "low"
            })
            recommendations.append(f"Consider '{ai_suggestion.recommended_billing_policy}' billing policy")
        
        return {
            "has_differences": len(differences) > 0,
            "differences": differences,
            "recommendations": recommendations,
            "ai_confidence": ai_suggestion.confidence_score,
            "ai_reasoning": ai_suggestion.reasoning,
            "warnings": ai_suggestion.warnings,
            "suggested_config": {
                "data_type": ai_suggestion.data_type,
                "field_mapping": {
                    "billable_field": ai_suggestion.billable_field,
                    "multiplier": ai_suggestion.multiplier
                },
                "aggregation_config": {
                    "method": ai_suggestion.aggregation_method
                },
                "billing_policy": ai_suggestion.recommended_billing_policy,
                "pricing_tiers": ai_suggestion.suggested_pricing_tiers
            }
        }
    
    def should_update_config(
        self,
        comparison: Dict[str, Any],
        auto_update_threshold: float = 0.8
    ) -> bool:
        """
        Determine if configuration should be auto-updated based on AI suggestions
        
        Args:
            comparison: Result from compare_configs
            auto_update_threshold: Minimum confidence score to auto-update
            
        Returns:
            True if config should be updated automatically
        """
        # Only auto-update if:
        # 1. AI has high confidence (>= threshold)
        # 2. There are critical differences (missing fields, etc.)
        # 3. No severe warnings
        
        high_confidence = comparison["ai_confidence"] >= auto_update_threshold
        has_critical_issues = any(
            d["severity"] == "high" 
            for d in comparison["differences"]
        )
        has_severe_warnings = len(comparison.get("warnings", [])) > 0
        
        return high_confidence and has_critical_issues and not has_severe_warnings