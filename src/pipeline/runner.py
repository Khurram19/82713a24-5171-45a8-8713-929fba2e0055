"""
Main Energy Data Pipeline
Orchestrates data fetching from Eurostat API and storage in PostgreSQL
"""

import os
import time
import json
from datetime import datetime
from typing import Dict, Any

from ..api.client import EurostatAPIClient
from ..database.handler import EurostatDatabase
from ..config.settings import Config
from ..utils.helpers import create_output_directory, format_execution_time


class EnergyDataPipeline:
    """Main pipeline for processing Eurostat energy data."""
    
    def __init__(self, db_config: Dict[str, str]):
        """Initialize pipeline with database configuration."""
        self.api_client = EurostatAPIClient(
            base_url=Config.API['base_url'],
            timeout=Config.API['timeout']
        )
        self.database = EurostatDatabase(db_config)
        self.datasets_config = Config.get_datasets()
        self.start_time = None
    
    def setup_database(self) -> None:
        """Initialize normalized database schema."""
        print("\n" + "="*60)
        print("SETTING UP NORMALIZED DATABASE SCHEMA")
        print("="*60)
        
        self.database.create_schema()
        print("[OK] Normalized database setup completed")
        print("  - Reference tables will be populated dynamically from API data")
        print("  - No hardcoded data insertions required")
    
    def run_full_pipeline(self, save_files: bool = True) -> Dict[str, Any]:
        """Execute the complete data pipeline."""
        self.start_time = datetime.now()
        
        print("\n" + "="*80)
        print("EUROSTAT ENERGY DATA PIPELINE - PROFESSIONAL VERSION")
        print("="*80)
        print(f"Started: {self.start_time}")
        
        try:
            # Fetch data from API
            datasets = self._fetch_data()
            
            # Store in database
            db_results = self._store_data(datasets)
            
            # Save to files if requested
            if save_files:
                self._save_files(datasets)
            
            # Generate summary
            summary = self._generate_summary(datasets, db_results)
            
            print("\n" + "="*80)
            print("PIPELINE COMPLETED SUCCESSFULLY")
            print("="*80)
            
            return summary
            
        except Exception as e:
            print(f"\n[ERROR] Pipeline failed: {e}")
            raise
    
    def _fetch_data(self) -> Dict:
        """Fetch data from Eurostat API using dynamic configuration."""
        print("\n" + "="*60)
        print("FETCHING DATA FROM EUROSTAT API")
        print("="*60)
        
        datasets = self.api_client.fetch_energy_datasets(self.datasets_config)
        
        total_records = sum(len(df) for _, df in datasets.values())
        print(f"\n[OK] Total records fetched: {total_records}")
        
        return datasets
    
    def _store_data(self, datasets: Dict) -> Dict[str, int]:
        """Store data in PostgreSQL database."""
        print("\n" + "="*60)
        print("STORING DATA IN DATABASE")
        print("="*60)
        
        results = {}
        
        for dataset_code, (raw_data, df) in datasets.items():
            start_time = time.time()
            
            try:
                # Get dataset configuration
                dataset_config = self.datasets_config.get(dataset_code, {})
                
                # Store processed data using normalized method
                records_inserted = self.database.insert_energy_data(df, dataset_code, dataset_config)
                results[dataset_code] = records_inserted
                
                # Log the operation with response size
                execution_time = int((time.time() - start_time) * 1000)
                raw_response_size = len(json.dumps(raw_data).encode('utf-8')) if raw_data else 0
                
                self.database.log_pipeline_execution(
                    dataset_code=dataset_code,
                    filter_params=self._get_dataset_filters(dataset_code),
                    records_fetched=len(raw_data.get('value', {})) if raw_data else 0,
                    records_processed=records_inserted,
                    success=True,
                    execution_time_ms=execution_time,
                    raw_response_size=raw_response_size
                )
                
            except Exception as e:
                print(f"[ERROR] Failed to store {dataset_code}: {e}")
                results[dataset_code] = 0
                
                # Log the failure
                self.database.log_pipeline_execution(
                    dataset_code=dataset_code,
                    filter_params=self._get_dataset_filters(dataset_code),
                    records_fetched=0,
                    records_processed=0,
                    success=False,
                    error_message=str(e)
                )
        
        total_inserted = sum(results.values())
        print(f"\n[OK] Total records stored: {total_inserted}")
        
        return results
    
    def _save_files(self, datasets: Dict) -> None:
        """Save datasets to files."""
        print("\n" + "="*60)
        print("SAVING FILES")
        print("="*60)
        
        output_dir = create_output_directory()
        self.api_client.save_to_files(datasets, output_dir)
    
    def _generate_summary(self, datasets: Dict, db_results: Dict[str, int]) -> Dict[str, Any]:
        """Generate pipeline execution summary."""
        end_time = datetime.now()
        execution_time = (end_time - self.start_time).total_seconds()
        
        # Get database summary using new method
        db_summary = self.database.get_data_summary()
        
        summary = {
            'execution_time_seconds': execution_time,
            'start_time': self.start_time.isoformat(),
            'end_time': end_time.isoformat(),
            'datasets_processed': len(datasets),
            'total_api_records': sum(len(df) for _, df in datasets.values()),
            'total_db_records': sum(db_results.values()),
            'dataset_details': {},
            'database_summary': db_summary
        }
        
        for dataset_code, (raw_data, df) in datasets.items():
            summary['dataset_details'][dataset_code] = {
                'api_records': len(df),
                'db_records': db_results.get(dataset_code, 0),
                'columns': list(df.columns) if not df.empty else [],
                'raw_data_size': len(str(raw_data))
            }
        
        self._print_summary(summary)
        return summary
    
    def _print_summary(self, summary: Dict[str, Any]) -> None:
        """Print formatted summary."""
        print(f"\nExecution Time: {summary['execution_time_seconds']:.2f} seconds")
        print(f"Datasets Processed: {summary['datasets_processed']}")
        print(f"Total API Records: {summary['total_api_records']}")
        print(f"Total DB Records: {summary['total_db_records']}")
        
        print("\nDataset Details:")
        for dataset, details in summary['dataset_details'].items():
            print(f"  {dataset}:")
            print(f"    API Records: {details['api_records']}")
            print(f"    DB Records: {details['db_records']}")
            print(f"    Columns: {len(details['columns'])}")
        
        if summary['database_summary']:
            print("\nDatabase Summary:")
            for dataset, stats in summary['database_summary'].items():
                # Skip special keys like _reference_tables and _schema_type
                if dataset.startswith('_'):
                    continue
                    
                print(f"  {dataset}:")
                print(f"    Total Records: {stats['record_count']}")
                print(f"    Years: {stats['earliest_year']} - {stats['latest_year']}")
                print(f"    Countries: {stats['country_count']}")
                print(f"    Balance Codes: {stats['balance_code_count']}")
            
            # Show reference table counts if available
            if '_reference_tables' in summary['database_summary']:
                print("\nReference Tables (Master Data):")
                ref_tables = summary['database_summary']['_reference_tables']
                for table_name, count in ref_tables.items():
                    # Make table names more readable
                    readable_names = {
                        'geo_entities': 'Countries/Regions',
                        'energy_balance_codes': 'Energy Balance Codes',
                        'energy_product_codes': 'Energy Product Codes',
                        'unit_codes': 'Units',
                        'frequency_codes': 'Frequencies',
                        'datasets': 'Datasets'
                    }
                    display_name = readable_names.get(table_name, table_name)
                    print(f"  {display_name}: {count}")
                    
                print(f"\nSchema Type: {summary['database_summary'].get('_schema_type', 'normalized')}")
    
    def _get_dataset_filters(self, dataset_code: str) -> Dict:
        """Get filters for dataset from dynamic configuration."""
        return self.datasets_config.get(dataset_code, {}).get('filters', {})
