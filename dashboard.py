"""
Dashboard Entry Point
Simplified version without Streamlit dependencies
"""

import sys
import os

# Add the current directory to Python path for imports
sys.path.append(os.path.dirname(__file__))

from src.config.settings import Config
from src.analytics.analyzer import EnergyAnalytics


def main():
    """Main dashboard function - simplified version."""
    print("Energy Data Analytics Dashboard")
    print("=" * 40)
    
    try:
        # Get database configuration
        db_config = Config.get_database_config()
        
        # Initialize analytics
        analytics = EnergyAnalytics(db_config)
        
        # Get data availability
        print("\n1. Data Availability:")
        availability = analytics.get_data_availability()
        if not availability.empty:
            print(availability.to_string(index=False))
        else:
            print("No data available")
        
        # Get reference data
        print("\n2. Reference Data Counts:")
        ref_data = analytics.get_reference_data()
        for table_name, df in ref_data.items():
            print(f"{table_name}: {len(df)} records")
        
        # Get sample data
        print("\n3. Sample Energy Data:")
        sample_data = analytics.get_energy_data_with_labels({'dataset_code': ['nrg_cb_e']})
        if not sample_data.empty:
            print(f"Found {len(sample_data)} records")
            print("\nFirst 3 records:")
            print(sample_data.head(3)[['geo_label', 'time_period', 'value', 'unit_label']].to_string(index=False))
        else:
            print("No sample data available")
            
    except Exception as e:
        print(f"Error: {e}")


if __name__ == "__main__":
    main()
