"""
Configuration Management
Main configuration class for the energy pipeline
"""

import os
from typing import Dict, Any, Optional
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()


class Config:
    """Configuration management for the energy pipeline."""
    
    @classmethod
    def get_database_config(cls) -> Dict[str, str]:
        """Get database configuration based on environment."""
        # Check environment variable to determine which config to use
        environment = os.getenv('ENVIRONMENT', 'local').lower()
        
        if environment == 'prod':
            # Production environment (Docker) - use service name 'db'
            host = os.getenv('DB_HOST_PROD', 'db')
        else:
            # Local development - use localhost
            host = os.getenv('DB_HOST_LOCAL', 'localhost')
        
        return {
            'host': host,
            'database': os.getenv('DB_NAME', 'eurostat_energy_db'),
            'user': os.getenv('DB_USER', 'postgres'),
            'password': os.getenv('DB_PASSWORD', 'postgres'),
            'port': os.getenv('DB_PORT', '5432')
        }
    
    # API configuration
    API = {
        'base_url': os.getenv('EUROSTAT_API_URL', 
                             'https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data'),
        'metadata_url': os.getenv('EUROSTAT_METADATA_URL',
                                 'https://ec.europa.eu/eurostat/api/dissemination/sdmx/2.1/datastructure/ESTAT'),
        'timeout': int(os.getenv('API_TIMEOUT', '60')),
        'retry_attempts': int(os.getenv('API_RETRY_ATTEMPTS', '3')),
        'retry_delay': int(os.getenv('API_RETRY_DELAY', '1'))
    }
    
    # Pipeline configuration
    PIPELINE = {
        'save_files': os.getenv('SAVE_FILES', 'true').lower() == 'true',
        'output_dir': os.getenv('OUTPUT_DIR', './output/'),
        'log_level': os.getenv('LOG_LEVEL', 'INFO'),
        'batch_size': int(os.getenv('BATCH_SIZE', '1000'))
    }
    
    # Dataset configuration - now configurable via environment
    @classmethod
    def get_datasets(cls) -> Dict[str, Dict]:
        """Get dataset configuration from environment variables."""
        datasets = {}
        
        # Parse dataset codes from environment (comma-separated)
        dataset_codes = os.getenv('DATASET_CODES', 'nrg_cb_e,ten00124').split(',')
        
        for code in dataset_codes:
            code = code.strip()
            datasets[code] = {
                'name': os.getenv(f'{code.upper()}_NAME', f'Dataset {code}'),
                'filters': cls._parse_filters(os.getenv(f'{code.upper()}_FILTERS')),
                'description': os.getenv(f'{code.upper()}_DESC', f'Data from {code} dataset')
            }
        
        return datasets
    
    @classmethod
    def _parse_filters(cls, filter_str: Optional[str]) -> Optional[Dict]:
        """Parse filter string into dictionary, handling multiple values for same key."""
        if not filter_str:
            return None
        
        try:
            # Expected format: key1=value1,key2=value2,key1=value3
            # Result: {'key1': ['value1', 'value3'], 'key2': 'value2'}
            filters = {}
            for pair in filter_str.split(','):
                if '=' in pair:
                    key, value = pair.split('=', 1)
                    key = key.strip()
                    value = value.strip()
                    
                    if key in filters:
                        # Convert to list if not already, then append
                        if not isinstance(filters[key], list):
                            filters[key] = [filters[key]]
                        filters[key].append(value)
                    else:
                        filters[key] = value
            
            return filters if filters else None
        except Exception:
            return None
    
    @classmethod
    def get_api_config(cls) -> Dict[str, Any]:
        """Get API configuration."""
        return cls.API.copy()
    
    @classmethod
    def get_pipeline_config(cls) -> Dict[str, Any]:
        """Get pipeline configuration."""
        return cls.PIPELINE.copy()
    
    @classmethod
    def validate_config(cls) -> bool:
        """Validate configuration settings."""
        # Get database config to validate
        db_config = cls.get_database_config()
        required_db_fields = ['host', 'database', 'user', 'password', 'port']
        
        for field in required_db_fields:
            if not db_config.get(field):
                raise ValueError(f"Missing required database configuration: {field}")
        
        if not cls.API.get('base_url'):
            raise ValueError("Missing required API base URL")
        
        return True
