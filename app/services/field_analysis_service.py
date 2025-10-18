# app/services/field_analysis_service.py
import statistics
from typing import Dict, List, Any, Optional
from datetime import datetime
import re
import json

class FieldAnalysisService:
    """
    Intelligent field analyzer - discovers and analyzes data structure
    Provides AI-powered suggestions for billing configuration
    """
    
    def __init__(self):
        # Common field name patterns for suggestions
        self.billable_field_patterns = {
            'duration': ['duration', 'time', 'minutes', 'seconds', 'hours', 'elapsed'],
            'amount': ['amount', 'cost', 'price', 'total', 'value', 'charge', 'fee'],
            'quantity': ['quantity', 'qty', 'count', 'units', 'items', 'volume'],
            'size': ['size', 'bytes', 'mb', 'gb', 'storage', 'space']
        }
        
        self.date_field_patterns = [
            'date', 'time', 'timestamp', 'created', 'updated', 'at', 'on'
        ]
    
    def analyze_fields(self, records: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Analyze all fields in the data and provide insights
        
        Returns:
            {
                "fields": [...],  # Detailed field analysis
                "suggestions": {...}  # AI suggestions for configuration
            }
        """
        if not records:
            raise ValueError("No records provided for analysis")
        
        fields_info = []
        
        # Get all unique keys across records
        all_keys = set()
        for record in records:
            all_keys.update(record.keys())
        
        # Analyze each field
        for field_name in all_keys:
            field_info = self._analyze_single_field(field_name, records)
            fields_info.append(field_info)
        
        # Generate suggestions based on analysis
        suggestions = self._generate_suggestions(fields_info, records)
        
        return {
            "fields": fields_info,
            "suggestions": suggestions,
            "total_fields": len(fields_info),
            "total_records_analyzed": len(records)
        }
    
    def _analyze_single_field(
    self,
    field_name: str,
    records: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Analyze a single field across all records"""
        values = []
        null_count = 0

        # Extract all values for this field
        for record in records:
            value = record.get(field_name)
            if value is None or value == '':
                null_count += 1
            else:
                values.append(value)

        if not values:
            return {
                "name": field_name,
                "type": "unknown",
                "null_count": null_count,
                "sample_values": [],
                "is_billable_candidate": False
            }

        # Detect field type
        field_type = self._detect_field_type(values)

        # Build field info
        field_info = {
            "name": field_name,
            "type": field_type,
            "null_count": null_count,
            "sample_values": values[:5],
            "total_non_null": len(values)
        }

        # Add type-specific analysis
        if field_type == "number":
            field_info.update(self._analyze_numeric_field(values))
            field_info["is_billable_candidate"] = True
            field_info["suggested_usage"] = "billable_field"
        elif field_type == "date":
            field_info.update(self._analyze_date_field(values))
            field_info["is_billable_candidate"] = False
            field_info["suggested_usage"] = "date_filter"
        elif field_type in ["object", "array"]:
            # Nested data - not billable, metadata only
            field_info["is_billable_candidate"] = False
            field_info["suggested_usage"] = "metadata"
            field_info["note"] = f"Contains nested {field_type} data"
        elif field_type == "string":
            field_info.update(self._analyze_string_field(values))
            field_info["is_billable_candidate"] = False
            field_info["suggested_usage"] = "grouping_field"
        else:
            field_info["is_billable_candidate"] = False
            field_info["suggested_usage"] = "metadata"

        # Add confidence score for being billable (only for numbers)
        if field_type == "number":
            field_info["billable_confidence"] = self._calculate_billable_confidence(
                field_name, field_type, field_info
            )
        else:
            field_info["billable_confidence"] = 0.0

        return field_info
    
    def _detect_field_type(self, values: List[Any]) -> str:
        """Detect the type of a field"""

        # Check for nested structures first
        non_null_values = [v for v in values if v is not None]
        if not non_null_values:
            return "unknown"

        # Check for objects/arrays
        if any(isinstance(v, dict) for v in non_null_values):
            return "object"

        if any(isinstance(v, list) for v in non_null_values):
            return "array"

        # Check if all values are numeric
        try:
            numeric_values = [float(v) for v in non_null_values]
            if len(numeric_values) / len(non_null_values) > 0.8:
                return "number"
        except (ValueError, TypeError):
            pass
        
        # Check if values are dates
        date_count = 0
        for value in non_null_values[:10]:
            if self._is_date(value):
                date_count += 1

        if date_count / min(len(non_null_values), 10) > 0.8:
            return "date"

        # Check if boolean
        unique_values = set(str(v).lower() for v in non_null_values)
        if unique_values.issubset({'true', 'false', '0', '1', 'yes', 'no'}):
            return "boolean"

        return "string"
    
    def _is_date(self, value: Any) -> bool:
        """Check if a value looks like a date"""
        if isinstance(value, datetime):
            return True
        
        if not isinstance(value, str):
            return False
        
        # Common date patterns
        date_patterns = [
            r'\d{4}-\d{2}-\d{2}',  # 2024-01-15
            r'\d{2}/\d{2}/\d{4}',  # 01/15/2024
            r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}',  # ISO 8601
        ]
        
        for pattern in date_patterns:
            if re.match(pattern, value):
                return True
        
        return False
    
    def _analyze_numeric_field(self, values: List[Any]) -> Dict[str, Any]:
        """Analyze numeric field statistics"""
        numeric_values = [float(v) for v in values if v is not None]
        
        if not numeric_values:
            return {}
        
        return {
            "min": min(numeric_values),
            "max": max(numeric_values),
            "avg": statistics.mean(numeric_values),
            "median": statistics.median(numeric_values),
            "std_dev": statistics.stdev(numeric_values) if len(numeric_values) > 1 else 0,
            "sum": sum(numeric_values),
            "has_decimals": any(v % 1 != 0 for v in numeric_values)
        }
    
    def _analyze_date_field(self, values: List[Any]) -> Dict[str, Any]:
        """Analyze date field"""
        return {
            "earliest": min(values),
            "latest": max(values),
            "format_detected": self._detect_date_format(values[0])
        }
    
    def _analyze_string_field(self, values: List[Any]) -> Dict[str, Any]:
        """Analyze string field - handles nested objects"""

        # Separate handling for nested objects
        hashable_values = []
        has_nested = False

        for v in values:
            if isinstance(v, (dict, list)):
                has_nested = True
                # Convert to JSON string for comparison
                hashable_values.append(json.dumps(v, sort_keys=True, default=str))
            else:
                hashable_values.append(str(v))

        unique_values = set(hashable_values)

        # Calculate average length
        try:
            avg_length = statistics.mean(len(str(v)) for v in hashable_values)
        except:
            avg_length = 0

        result = {
            "unique_count": len(unique_values),
            "avg_length": avg_length,
            "is_categorical": len(unique_values) < len(values) * 0.5,
        }

        # Different samples for nested vs flat values
        if has_nested:
            # Truncate long nested objects for display
            result["unique_samples"] = [
                (str(v)[:100] + "...") if len(str(v)) > 100 else str(v)
                for v in values[:3]
            ]
            result["contains_nested_data"] = True
        else:
            result["unique_samples"] = list(unique_values)[:5]

        return result
    
    def _detect_date_format(self, value: Any) -> str:
        """Detect date format"""
        if isinstance(value, datetime):
            return "datetime_object"
        
        value_str = str(value)
        
        if re.match(r'\d{4}-\d{2}-\d{2}T', value_str):
            return "iso8601"
        elif re.match(r'\d{4}-\d{2}-\d{2}', value_str):
            return "yyyy-mm-dd"
        elif re.match(r'\d{2}/\d{2}/\d{4}', value_str):
            return "mm/dd/yyyy"
        elif re.match(r'^\d{10}$', value_str):
            return "unix_timestamp"
        else:
            return "unknown"
    
    def _calculate_billable_confidence(
        self,
        field_name: str,
        field_type: str,
        field_info: Dict[str, Any]
    ) -> float:
        """Calculate confidence score (0-1) for field being billable"""
        if field_type != "number":
            return 0.0
        
        confidence = 0.0
        
        # Name matching
        field_name_lower = field_name.lower()
        for category, patterns in self.billable_field_patterns.items():
            for pattern in patterns:
                if pattern in field_name_lower:
                    confidence += 0.4
                    break
        
        # High variance suggests usage metric
        if 'std_dev' in field_info and 'avg' in field_info:
            if field_info['avg'] > 0:
                coefficient_of_variation = field_info['std_dev'] / field_info['avg']
                if coefficient_of_variation > 0.3:  # High variability
                    confidence += 0.2
        
        # Positive values
        if field_info.get('min', 0) >= 0:
            confidence += 0.1
        
        # Reasonable range (not IDs)
        max_val = field_info.get('max', 0)
        if max_val < 1000000:  # Not likely an ID
            confidence += 0.15
        
        # Has decimals (more likely to be a measurement)
        if field_info.get('has_decimals', False):
            confidence += 0.15
        
        return min(confidence, 1.0)
    
    def _generate_suggestions(
        self,
        fields_info: List[Dict[str, Any]],
        records: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Generate intelligent suggestions for configuration"""
        # Find best billable field candidates
        billable_candidates = [
            f for f in fields_info
            if f['is_billable_candidate'] and f['billable_confidence'] > 0.3
        ]
        billable_candidates.sort(key=lambda x: x['billable_confidence'], reverse=True)
        
        # Find date fields
        date_fields = [f for f in fields_info if f['type'] == 'date']
        
        # Suggest best billable field
        best_billable = billable_candidates[0] if billable_candidates else None
        
        suggestions = {
            "billable_field": None,
            "unit_conversion": None,
            "aggregation_method": None,
            "date_field": None,
            "billing_policy": None
        }
        
        if best_billable:
            suggestions["billable_field"] = {
                "field_name": best_billable['name'],
                "confidence": best_billable['billable_confidence'],
                "reason": self._explain_billable_choice(best_billable)
            }
            
            # Suggest unit conversion
            suggestions["unit_conversion"] = self._suggest_unit_conversion(best_billable)
            
            # Suggest aggregation method
            suggestions["aggregation_method"] = {
                "method": "sum",
                "confidence": 0.85,
                "reason": "Sum is recommended for usage-based metrics"
            }
            
            # Suggest billing policy
            suggestions["billing_policy"] = {
                "policy": "usage_based",
                "confidence": 0.80,
                "reason": "Variable numeric field suggests pay-per-use model"
            }
        
        # Suggest date field
        if date_fields:
            suggestions["date_field"] = {
                "field_name": date_fields[0]['name'],
                "confidence": 0.90,
                "format": date_fields[0].get('format_detected', 'unknown')
            }
        
        # Add alternative candidates
        suggestions["alternative_billable_fields"] = [
            {
                "field_name": f['name'],
                "confidence": f['billable_confidence'],
                "reason": self._explain_billable_choice(f)
            }
            for f in billable_candidates[1:4]  # Top 3 alternatives
        ]
        
        return suggestions
    
    def _explain_billable_choice(self, field_info: Dict[str, Any]) -> str:
        """Generate human-readable explanation for why field is suggested"""
        reasons = []
        
        field_name = field_info['name'].lower()
        
        # Check name patterns
        for category, patterns in self.billable_field_patterns.items():
            if any(p in field_name for p in patterns):
                reasons.append(f"Field name suggests {category} metric")
                break
        
        # Check statistics
        if field_info.get('std_dev', 0) > 0:
            cv = field_info['std_dev'] / max(field_info.get('avg', 1), 1)
            if cv > 0.3:
                reasons.append("High variability indicates usage metric")
        
        # Check range
        if field_info.get('max', 0) < 10000:
            reasons.append("Reasonable value range for billing")
        
        if not reasons:
            reasons.append("Numeric field suitable for billing")
        
        return "; ".join(reasons)
    
    def _suggest_unit_conversion(self, field_info: Dict[str, Any]) -> Dict[str, Any]:
        """Suggest unit conversion based on field values"""
        max_val = field_info.get('max', 0)
        field_name = field_info['name'].lower()
        
        # Duration fields
        if any(p in field_name for p in ['duration', 'time', 'elapsed']):
            if max_val > 1000:
                return {
                    "from_unit": "seconds",
                    "to_unit": "minutes",
                    "multiplier": 0.0167,
                    "confidence": 0.92,
                    "reason": "Large values suggest seconds, converting to minutes"
                }
            elif max_val < 10:
                return {
                    "from_unit": "hours",
                    "to_unit": "minutes",
                    "multiplier": 60.0,
                    "confidence": 0.85,
                    "reason": "Small values suggest hours, converting to minutes"
                }
            else:
                return {
                    "from_unit": "minutes",
                    "to_unit": "minutes",
                    "multiplier": 1.0,
                    "confidence": 0.90,
                    "reason": "Values appear to be in minutes already"
                }
        
        # Amount/money fields
        if any(p in field_name for p in ['amount', 'price', 'cost']):
            if max_val > 1000 and not field_info.get('has_decimals', False):
                return {
                    "from_unit": "cents",
                    "to_unit": "dollars",
                    "multiplier": 0.01,
                    "confidence": 0.88,
                    "reason": "Large integers suggest cents, converting to dollars"
                }
        
        # Storage fields
        if any(p in field_name for p in ['storage', 'size', 'bytes']):
            if max_val > 1000000:
                return {
                    "from_unit": "bytes",
                    "to_unit": "MB",
                    "multiplier": 0.000001,
                    "confidence": 0.85,
                    "reason": "Large values suggest bytes, converting to MB"
                }
            elif max_val > 1000:
                return {
                    "from_unit": "MB",
                    "to_unit": "GB",
                    "multiplier": 0.001,
                    "confidence": 0.87,
                    "reason": "Values in thousands suggest MB, converting to GB"
                }
        
        # Default - no conversion
        return {
            "from_unit": "units",
            "to_unit": "units",
            "multiplier": 1.0,
            "confidence": 0.50,
            "reason": "No conversion needed"
        }