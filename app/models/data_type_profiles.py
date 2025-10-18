# app/models/data_type_profiles.py
"""
Data Type Profile System - Pre-configured billing configurations for different data types
This eliminates the need for complex AI analysis every time
"""

# Pre-configured profiles for common data types
DATA_TYPE_PROFILES = {
    "call_logs": {
        "billable_field": "duration",
        "multiplier": 0.0167,  # seconds to minutes (1/60)
        "aggregation_method": "sum",
        "recommended_billing_policy": "usage_based",
        "description": "Telecom call logs with duration in seconds"
    },
    "call_logs_minutes": {
        "billable_field": "billed_minutes",
        "multiplier": 1.0,
        "aggregation_method": "sum",
        "recommended_billing_policy": "usage_based",
        "description": "Call logs with pre-calculated minutes"
    },
    "transactions": {
        "billable_field": "amount",
        "multiplier": 0.01,  # cents to dollars
        "aggregation_method": "sum",
        "recommended_billing_policy": "usage_based",
        "description": "Financial transactions with amount in cents"
    },
    "transactions_dollars": {
        "billable_field": "amount",
        "multiplier": 1.0,
        "aggregation_method": "sum",
        "recommended_billing_policy": "usage_based",
        "description": "Transactions with amount in dollars"
    },
    "api_calls": {
        "billable_field": "",
        "multiplier": 1.0,
        "aggregation_method": "count",
        "recommended_billing_policy": "per_record",
        "description": "API requests - count based"
    },
    "storage_usage_mb": {
        "billable_field": "storage_mb",
        "multiplier": 0.001,  # MB to GB
        "aggregation_method": "max",
        "recommended_billing_policy": "usage_based",
        "description": "Storage usage in MB, billed per GB"
    },
    "storage_usage_gb": {
        "billable_field": "storage_gb",
        "multiplier": 1.0,
        "aggregation_method": "max",
        "recommended_billing_policy": "usage_based",
        "description": "Storage usage in GB"
    },
    "units_sold": {
        "billable_field": "quantity",
        "multiplier": 1.0,
        "aggregation_method": "sum",
        "recommended_billing_policy": "usage_based",
        "description": "Product units sold"
    },
}


def get_profile_config(data_type: str) -> dict:
    """Get configuration for a data type"""
    return DATA_TYPE_PROFILES.get(data_type, {})


def list_available_profiles() -> list:
    """List all available data type profiles"""
    return [
        {
            "data_type": key,
            "description": value["description"],
            "billable_field": value["billable_field"],
            "multiplier": value["multiplier"],
            "aggregation_method": value["aggregation_method"],
            "recommended_billing_policy": value["recommended_billing_policy"]
        }
        for key, value in DATA_TYPE_PROFILES.items()
    ]


def apply_profile_to_billing_config(data_type: str, billing_profile) -> bool:
    """
    Apply a data type profile to a billing profile
    
    Returns:
        True if profile was applied, False if profile doesn't exist
    """
    profile = get_profile_config(data_type)
    if not profile:
        return False
    
    billing_profile.data_type = data_type
    billing_profile.field_mapping = {
        "billable_field": profile["billable_field"],
        "multiplier": profile["multiplier"]
    }
    billing_profile.aggregation_config = {
        "method": profile["aggregation_method"]
    }
    billing_profile.billing_policy = profile["recommended_billing_policy"]
    
    return True