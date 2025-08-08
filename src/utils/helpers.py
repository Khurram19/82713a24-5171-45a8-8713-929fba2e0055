"""
Utility Functions
General utility functions for the energy pipeline
"""

import os
from typing import Dict, Any, Optional, List


def create_output_directory(output_dir: str = None) -> str:
    """Create output directory if it doesn't exist."""
    from ..config.settings import Config
    
    if output_dir is None:
        output_dir = Config.PIPELINE['output_dir']
    
    os.makedirs(output_dir, exist_ok=True)
    return output_dir


def format_execution_time(seconds: float) -> str:
    """Format execution time in human-readable format."""
    if seconds < 60:
        return f"{seconds:.2f} seconds"
    elif seconds < 3600:
        minutes = seconds / 60
        return f"{minutes:.2f} minutes"
    else:
        hours = seconds / 3600
        return f"{hours:.2f} hours"


def validate_dataframe(df, required_columns: List[str] = None) -> bool:
    """Validate DataFrame structure and content."""
    if df is None or df.empty:
        return False
    
    if required_columns:
        missing_columns = set(required_columns) - set(df.columns)
        if missing_columns:
            print(f"Missing required columns: {missing_columns}")
            return False
    
    return True


def safe_get_env_int(key: str, default: int) -> int:
    """Safely get integer environment variable."""
    try:
        value = os.getenv(key)
        return int(value) if value else default
    except (ValueError, TypeError):
        return default


def safe_get_env_bool(key: str, default: bool) -> bool:
    """Safely get boolean environment variable."""
    try:
        value = os.getenv(key)
        if value is None:
            return default
        return value.lower() in ('true', '1', 'yes', 'on')
    except (ValueError, TypeError):
        return default
