"""
Eurostat API Client
Professional client for fetching energy data from Eurostat API
"""

import requests
import pandas as pd
from typing import Dict, List, Optional, Tuple
import time
import json
from datetime import datetime


class EurostatAPIClient:
    """Professional Eurostat API client for energy data retrieval."""
    
    def __init__(self, base_url: str = None, timeout: int = 60):
        self.base_url = base_url or "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data"
        self.metadata_url = "https://ec.europa.eu/eurostat/api/dissemination/sdmx/2.1/datastructure/ESTAT"
        self.timeout = timeout
        
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'EurostatEnergyPipeline/2.0',
            'Accept': 'application/json'
        })
    
    def get_dataset_metadata(self, dataset_code: str) -> Dict:
        """Fetch metadata for a specific dataset."""
        try:
            url = f"{self.metadata_url}/{dataset_code}"
            response = self.session.get(url, timeout=self.timeout)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            print(f"Error fetching metadata for {dataset_code}: {e}")
            return {}
    
    def get_dataset_data(self, dataset_code: str, filters: Optional[Dict] = None) -> Tuple[Dict, pd.DataFrame]:
        """Fetch and process statistical data from Eurostat API."""
        try:
            url = f"{self.base_url}/{dataset_code}"
            params = {'format': 'JSON', 'lang': 'en'}
            
            if filters:
                for key, value in filters.items():
                    if isinstance(value, list):
                        pass
                    else:
                        params[key] = value
            
            if filters and any(isinstance(v, list) for v in filters.values()):
                param_parts = ['format=JSON', 'lang=en']
                for key, value in filters.items():
                    if isinstance(value, list):
                        for v in value:
                            param_parts.append(f"{key}={v}")
                    else:
                        param_parts.append(f"{key}={value}")
                
                full_url = f"{url}?{'&'.join(param_parts)}"
                response = self.session.get(full_url, timeout=self.timeout)
            else:
                response = self.session.get(url, params=params, timeout=self.timeout)
                
            response.raise_for_status()
            
            raw_data = response.json()
            processed_df = self._process_data(raw_data, dataset_code)
            
            return raw_data, processed_df
            
        except requests.exceptions.RequestException as e:
            return {}, pd.DataFrame()
    
    def _process_data(self, raw_data: Dict, dataset_code: str) -> pd.DataFrame:
        """Process raw Eurostat JSON data into structured DataFrame."""
        if not raw_data or 'value' not in raw_data:
            return pd.DataFrame()
        
        dimensions = raw_data.get('dimension', {})
        values = raw_data.get('value', {})
        
        dim_info, dim_order = self._extract_dimensions(dimensions)
        dim_sizes = self._calculate_dimension_sizes(dimensions, dim_order)
        
        records = []
        for key, value in values.items():
            if value is None:
                continue
            
            try:
                flat_index = int(key)
                indices = self._convert_flat_to_multi_index(flat_index, dim_sizes)
                record = self._create_record(dataset_code, value, indices, dim_order, dim_info)
                records.append(record)
            except (ValueError, IndexError) as e:
                continue
        
        return pd.DataFrame(records)
    
    def _extract_dimensions(self, dimensions: Dict) -> Tuple[Dict, List]:
        """Extract dimension information and order."""
        dim_info = {}
        dim_order = [key for key in dimensions.keys() if key != 'id']
        
        for dim_name in dim_order:
            if dim_name in dimensions and 'category' in dimensions[dim_name]:
                category = dimensions[dim_name]['category']
                if 'index' in category:
                    index_to_code = {idx: code for code, idx in category['index'].items()}
                    dim_info[dim_name] = {
                        'index_to_code': index_to_code,
                        'labels': category.get('label', {})
                    }
        
        return dim_info, dim_order
    
    def _calculate_dimension_sizes(self, dimensions: Dict, dim_order: List) -> List[int]:
        """Calculate sizes for each dimension."""
        sizes = []
        for dim_name in dim_order:
            if dim_name in dimensions and 'category' in dimensions[dim_name]:
                size = len(dimensions[dim_name]['category']['index'])
                sizes.append(size)
            else:
                sizes.append(1)
        return sizes
    
    def _convert_flat_to_multi_index(self, flat_index: int, dim_sizes: List[int]) -> List[int]:
        """Convert flat index to multi-dimensional indices."""
        indices = []
        remaining = flat_index
        
        for i, size in enumerate(dim_sizes):
            if i == len(dim_sizes) - 1:
                indices.append(remaining)
            else:
                stride = 1
                for j in range(i + 1, len(dim_sizes)):
                    stride *= dim_sizes[j]
                
                index = remaining // stride
                indices.append(index)
                remaining = remaining % stride
        
        return indices
    
    def _create_record(self, dataset_code: str, value: float, indices: List[int], 
                      dim_order: List[str], dim_info: Dict) -> Dict:
        """Create a structured record from indices and dimension info."""
        record = {'dataset': dataset_code, 'value': value}
        
        for i, dim_name in enumerate(dim_order):
            if i < len(indices) and dim_name in dim_info:
                dim_index = indices[i]
                
                if dim_index in dim_info[dim_name]['index_to_code']:
                    code = dim_info[dim_name]['index_to_code'][dim_index]
                    label = dim_info[dim_name]['labels'].get(code, code)
                    
                    record[f'{dim_name}_code'] = code
                    record[f'{dim_name}_label'] = label
        
        return record
    
    def fetch_energy_datasets(self, datasets_config: Dict[str, Dict]) -> Dict[str, Tuple[Dict, pd.DataFrame]]:
        """Fetch datasets based on dynamic configuration."""
        datasets = {}
        
        for dataset_code, config in datasets_config.items():
            datasets[dataset_code] = self.get_dataset_data(dataset_code, config.get('filters'))
            time.sleep(1)
        
        return datasets
    
    def save_to_files(self, datasets: Dict[str, Tuple[Dict, pd.DataFrame]], 
                     output_dir: str = "./") -> None:
        """Save datasets to JSON and CSV files."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        for dataset_code, (raw_data, df) in datasets.items():
            if not df.empty:
                csv_path = f"{output_dir}{dataset_code}_processed_{timestamp}.csv"
                df.to_csv(csv_path, index=False)
                
                json_path = f"{output_dir}{dataset_code}_raw_{timestamp}.json"
                with open(json_path, 'w', encoding='utf-8') as f:
                    json.dump(raw_data, f, indent=2, ensure_ascii=False)
