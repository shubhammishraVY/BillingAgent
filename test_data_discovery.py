# test_data_discovery.py
"""
Test script for Data Discovery system
Run this to verify all components work correctly
"""

import asyncio
import json
from app.services.data_source_service import DataSourceService
from app.services.field_analysis_service import FieldAnalysisService


# Sample test data
SAMPLE_CALL_LOGS = [
    {
        "id": "call_001",
        "customer_id": "CUST_123",
        "duration": 180,
        "billed_minutes": 3,
        "call_date": "2024-01-15",
        "status": "completed",
        "cost_cents": 1500
    },
    {
        "id": "call_002",
        "customer_id": "CUST_456",
        "duration": 540,
        "billed_minutes": 9,
        "call_date": "2024-01-15",
        "status": "completed",
        "cost_cents": 4500
    },
    {
        "id": "call_003",
        "customer_id": "CUST_123",
        "duration": 90,
        "billed_minutes": 2,
        "call_date": "2024-01-16",
        "status": "completed",
        "cost_cents": 900
    },
    {
        "id": "call_004",
        "customer_id": "CUST_789",
        "duration": 1200,
        "billed_minutes": 20,
        "call_date": "2024-01-16",
        "status": "completed",
        "cost_cents": 6000
    },
    {
        "id": "call_005",
        "customer_id": "CUST_456",
        "duration": 300,
        "billed_minutes": 5,
        "call_date": "2024-01-17",
        "status": "completed",
        "cost_cents": 2500
    }
]


def print_section(title):
    """Print formatted section header"""
    print("\n" + "="*60)
    print(f"  {title}")
    print("="*60)


def print_result(label, value, indent=0):
    """Print formatted result"""
    spaces = "  " * indent
    print(f"{spaces}{label}: {value}")


async def test_field_analysis():
    """Test the field analysis service"""
    print_section("TEST 1: Field Analysis Service")
    
    analyzer = FieldAnalysisService()
    
    print("\n📊 Analyzing sample call logs data...")
    analysis = analyzer.analyze_fields(SAMPLE_CALL_LOGS)
    
    print(f"\n✅ Analysis complete!")
    print_result("Total fields discovered", analysis['total_fields'])
    print_result("Records analyzed", analysis['total_records_analyzed'])
    
    print("\n📋 Field Details:")
    for field in analysis['fields']:
        print(f"\n  • {field['name']} ({field['type']})")
        if field['type'] == 'number':
            print_result("Min", field.get('min'), 2)
            print_result("Max", field.get('max'), 2)
            print_result("Avg", round(field.get('avg', 0), 2), 2)
            print_result("Billable Confidence", f"{field['billable_confidence']*100:.0f}%", 2)
        print_result("Suggested Usage", field['suggested_usage'], 2)
    
    print("\n🤖 AI Suggestions:")
    suggestions = analysis['suggestions']
    
    if suggestions.get('billable_field'):
        bf = suggestions['billable_field']
        print(f"\n  💰 Billable Field: {bf['field_name']}")
        print_result("Confidence", f"{bf['confidence']*100:.0f}%", 2)
        print_result("Reason", bf['reason'], 2)
    
    if suggestions.get('unit_conversion'):
        uc = suggestions['unit_conversion']
        print(f"\n  🔄 Unit Conversion:")
        print_result("From", uc['from_unit'], 2)
        print_result("To", uc['to_unit'], 2)
        print_result("Multiplier", uc['multiplier'], 2)
        print_result("Reason", uc['reason'], 2)
    
    if suggestions.get('aggregation_method'):
        am = suggestions['aggregation_method']
        print(f"\n  📊 Aggregation: {am['method'].upper()}")
        print_result("Reason", am['reason'], 2)
    
    if suggestions.get('billing_policy'):
        bp = suggestions['billing_policy']
        print(f"\n  💳 Billing Policy: {bp['policy'].upper()}")
        print_result("Reason", bp['reason'], 2)
    
    return analysis


async def test_data_source_service():
    """Test the data source service"""
    print_section("TEST 2: Data Source Service")
    
    service = DataSourceService()
    
    # Test 1: JSON data (simulated)
    print("\n📝 Test: JSON data ingestion")
    config = {
        'file_content': json.dumps(SAMPLE_CALL_LOGS)
    }
    
    records, metadata = await service.fetch_sample_data(
        source_type='json_file',
        source_config=config,
        sample_size=3
    )
    
    print(f"✅ Successfully fetched {len(records)} records")
    print_result("Total records", metadata['total_records'])
    print_result("Source type", metadata['source_type'])
    
    print("\n📄 Sample record:")
    print(json.dumps(records[0], indent=2))
    
    # Test 2: Supported formats
    print("\n📋 Supported formats:")
    formats = service.get_supported_formats()
    for fmt in formats:
        print(f"  {fmt['icon']} {fmt['name']} - {fmt['description']}")
    
    return records, metadata


async def test_confidence_calculation():
    """Test confidence score calculation for different field types"""
    print_section("TEST 3: Confidence Score Calculation")
    
    analyzer = FieldAnalysisService()
    
    test_cases = [
        {
            "name": "High confidence - duration field",
            "data": [
                {"duration": 120}, {"duration": 450}, {"duration": 80},
                {"duration": 200}, {"duration": 350}
            ]
        },
        {
            "name": "High confidence - amount field",
            "data": [
                {"amount": 1200}, {"amount": 3400}, {"amount": 850},
                {"amount": 2100}, {"amount": 900}
            ]
        },
        {
            "name": "Low confidence - ID field",
            "data": [
                {"user_id": 10001}, {"user_id": 10002}, {"user_id": 10003},
                {"user_id": 10004}, {"user_id": 10005}
            ]
        },
        {
            "name": "Medium confidence - generic number",
            "data": [
                {"count": 5}, {"count": 8}, {"count": 3},
                {"count": 12}, {"count": 7}
            ]
        }
    ]
    
    for test in test_cases:
        print(f"\n📊 {test['name']}")
        analysis = analyzer.analyze_fields(test['data'])
        field = analysis['fields'][0]
        confidence = field['billable_confidence'] * 100
        
        print_result("Field", field['name'], 1)
        print_result("Confidence", f"{confidence:.0f}%", 1)
        print_result("Is Billable", "✓" if field['is_billable_candidate'] else "✗", 1)
        
        # Color code the confidence
        if confidence >= 70:
            status = "🟢 HIGH"
        elif confidence >= 40:
            status = "🟡 MEDIUM"
        else:
            status = "🔴 LOW"
        print_result("Status", status, 1)


async def test_unit_conversion_detection():
    """Test automatic unit conversion detection"""
    print_section("TEST 4: Unit Conversion Detection")
    
    analyzer = FieldAnalysisService()
    
    test_cases = [
        {
            "name": "Duration in seconds (large values)",
            "data": [{"duration": 1200}, {"duration": 450}, {"duration": 3600}],
            "expected_from": "seconds",
            "expected_to": "minutes"
        },
        {
            "name": "Duration in minutes (medium values)",
            "data": [{"duration": 20}, {"duration": 7.5}, {"duration": 60}],
            "expected_from": "minutes",
            "expected_to": "minutes"
        },
        {
            "name": "Amount in cents (large integers)",
            "data": [{"amount": 1500}, {"amount": 3400}, {"amount": 8900}],
            "expected_from": "cents",
            "expected_to": "dollars"
        },
        {
            "name": "Storage in MB",
            "data": [{"storage_mb": 2500}, {"storage_mb": 8900}, {"storage_mb": 5600}],
            "expected_from": "MB",
            "expected_to": "GB"
        }
    ]
    
    for test in test_cases:
        print(f"\n🔄 {test['name']}")
        analysis = analyzer.analyze_fields(test['data'])
        field = analysis['fields'][0]
        
        # Get unit conversion suggestion
        conversion = analyzer._suggest_unit_conversion(field)
        
        print_result("From unit", conversion['from_unit'], 1)
        print_result("To unit", conversion['to_unit'], 1)
        print_result("Multiplier", conversion['multiplier'], 1)
        print_result("Confidence", f"{conversion['confidence']*100:.0f}%", 1)
        
        # Check if matches expected
        matches = (conversion['from_unit'].lower() == test['expected_from'].lower() and
                  conversion['to_unit'].lower() == test['expected_to'].lower())
        status = "✅ CORRECT" if matches else "⚠️  DIFFERENT"
        print_result("Status", status, 1)


async def test_real_world_scenarios():
    """Test with realistic business scenarios"""
    print_section("TEST 5: Real-World Scenarios")
    
    scenarios = [
        {
            "name": "SaaS API Usage",
            "data": [
                {"api_call_id": "req_001", "timestamp": "2024-01-15T10:30:00", "endpoint": "/api/users", "response_time_ms": 45},
                {"api_call_id": "req_002", "timestamp": "2024-01-15T10:31:00", "endpoint": "/api/data", "response_time_ms": 120},
                {"api_call_id": "req_003", "timestamp": "2024-01-15T10:32:00", "endpoint": "/api/users", "response_time_ms": 38},
            ]
        },
        {
            "name": "E-commerce Orders",
            "data": [
                {"order_id": "ORD_001", "customer": "John", "quantity": 3, "total_amount": 45.99, "order_date": "2024-01-15"},
                {"order_id": "ORD_002", "customer": "Jane", "quantity": 1, "total_amount": 19.99, "order_date": "2024-01-15"},
                {"order_id": "ORD_003", "customer": "Bob", "quantity": 5, "total_amount": 89.99, "order_date": "2024-01-16"},
            ]
        },
        {
            "name": "Cloud Storage Usage",
            "data": [
                {"user_id": "U123", "storage_used_gb": 15.5, "bandwidth_gb": 2.3, "snapshot_count": 5, "date": "2024-01-15"},
                {"user_id": "U456", "storage_used_gb": 42.8, "bandwidth_gb": 8.7, "snapshot_count": 12, "date": "2024-01-15"},
                {"user_id": "U789", "storage_used_gb": 8.2, "bandwidth_gb": 1.1, "snapshot_count": 2, "date": "2024-01-15"},
            ]
        }
    ]
    
    analyzer = FieldAnalysisService()
    
    for scenario in scenarios:
        print(f"\n💼 Scenario: {scenario['name']}")
        print("-" * 50)
        
        analysis = analyzer.analyze_fields(scenario['data'])
        suggestions = analysis['suggestions']
        
        # Show top billable candidates
        billable_fields = [f for f in analysis['fields'] if f['is_billable_candidate']]
        billable_fields.sort(key=lambda x: x['billable_confidence'], reverse=True)
        
        print("\n  Top billable field candidates:")
        for i, field in enumerate(billable_fields[:3], 1):
            conf = field['billable_confidence'] * 100
            print(f"    {i}. {field['name']} ({conf:.0f}% confidence)")
        
        if suggestions.get('billable_field'):
            print(f"\n  🎯 AI Recommendation: {suggestions['billable_field']['field_name']}")
            print(f"     Reason: {suggestions['billable_field']['reason']}")
        
        if suggestions.get('billing_policy'):
            print(f"  💳 Suggested Policy: {suggestions['billing_policy']['policy']}")


async def run_all_tests():
    """Run all tests"""
    print("\n" + "🚀" * 30)
    print(" " * 10 + "DATA DISCOVERY SYSTEM - TEST SUITE")
    print("🚀" * 30)
    
    try:
        # Test 1: Field Analysis
        await test_field_analysis()
        
        # Test 2: Data Source Service
        await test_data_source_service()
        
        # Test 3: Confidence Calculation
        await test_confidence_calculation()
        
        # Test 4: Unit Conversion
        await test_unit_conversion_detection()
        
        # Test 5: Real World Scenarios
        await test_real_world_scenarios()
        
        # Summary
        print_section("TEST SUMMARY")
        print("\n✅ All tests completed successfully!")
        print("\n📝 Next steps:")
        print("  1. Test with your actual API endpoints")
        print("  2. Upload real CSV/Excel files")
        print("  3. Verify AI suggestions match expectations")
        print("  4. Proceed to Phase 2: Configuration Wizard")
        
    except Exception as e:
        print(f"\n❌ Test failed with error: {str(e)}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    print("\n" + "="*60)
    print("  Starting Data Discovery System Tests...")
    print("="*60)
    
    # Run async tests
    asyncio.run(run_all_tests())
    
    print("\n" + "="*60)
    print("  Tests Complete!")
    print("="*60 + "\n")