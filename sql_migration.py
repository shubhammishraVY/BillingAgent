from sqlalchemy import text
from app.db import engine

def upgrade_database():
    """Add new columns to billing_profiles table"""
    
    with engine.connect() as conn:
        # Add new columns (they're all nullable so existing rows won't break)
        migrations = [
            # Data source fields
            "ALTER TABLE billing_profiles ADD COLUMN IF NOT EXISTS data_source_type VARCHAR(50);",
            "ALTER TABLE billing_profiles ADD COLUMN IF NOT EXISTS data_source_config JSONB;",
            
            # Field discovery fields
            "ALTER TABLE billing_profiles ADD COLUMN IF NOT EXISTS discovered_fields JSONB;",
            "ALTER TABLE billing_profiles ADD COLUMN IF NOT EXISTS selected_field_name VARCHAR(100);",
            "ALTER TABLE billing_profiles ADD COLUMN IF NOT EXISTS field_data_type VARCHAR(20);",
            
            # Dynamic conversion fields
            "ALTER TABLE billing_profiles ADD COLUMN IF NOT EXISTS unit_conversion JSONB;",
            "ALTER TABLE billing_profiles ADD COLUMN IF NOT EXISTS aggregation_method VARCHAR(20);",
            
            # Metadata fields
            "ALTER TABLE billing_profiles ADD COLUMN IF NOT EXISTS config_source VARCHAR(20) DEFAULT 'manual';",
            "ALTER TABLE billing_profiles ADD COLUMN IF NOT EXISTS ai_confidence FLOAT;",
        ]
        
        for migration in migrations:
            try:
                conn.execute(text(migration))
                print(f"✅ Executed: {migration[:50]}...")
            except Exception as e:
                print(f"⚠️  Skip (already exists): {migration[:50]}...")
        
        conn.commit()
        print("\n✅ Database migration completed!")

if __name__ == "__main__":
    print("Starting database migration...")
    upgrade_database()