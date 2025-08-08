"""
Main Entry Point for Energy Data Pipeline
"""

import sys
import os

# Add the current directory to Python path for imports
sys.path.append(os.path.dirname(__file__))

from src.config.settings import Config
from src.utils.helpers import format_execution_time, create_output_directory
from src.pipeline.runner import EnergyDataPipeline


def get_database_config() -> dict:
    """Get database configuration from environment or defaults."""
    return Config.get_database_config()


def main():
    """Main execution function."""
    try:
        # Validate configuration
        Config.validate_config()
        
        # Get database configuration
        db_config = get_database_config()
        
        # Create output directory
        create_output_directory()
        
        # Initialize pipeline
        pipeline = EnergyDataPipeline(db_config)
        
        # Setup database schema (run this once or when schema changes)
        pipeline.setup_database()
        
        # Run complete pipeline
        summary = pipeline.run_full_pipeline(save_files=Config.PIPELINE['save_files'])
        
        execution_time_formatted = format_execution_time(summary['execution_time_seconds'])
        print(f"\n[OK] Pipeline completed successfully!")
        print(f"Summary: {summary['total_db_records']} records stored in {execution_time_formatted}")
        
    except Exception as e:
        print(f"\n[ERROR] Pipeline failed: {e}")
        raise


if __name__ == "__main__":
    main()
