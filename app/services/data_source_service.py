# app/services/data_source_service.py
import httpx
import pandas as pd
import io
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime
from dateutil.relativedelta import relativedelta
import json

class DataSourceService:
    """
    Universal data source handler - supports multiple formats
    Extracts sample data and analyzes structure
    """
    
    def __init__(self):
        self.supported_formats = ['json_api', 'csv', 'excel', 'json_file']
    
    async def fetch_sample_data(
        self,
        source_type: str,
        source_config: Dict[str, Any],
        sample_size: int = 10
    ) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
        """
        Fetch sample data from any source type
        
        Args:
            source_type: 'json_api', 'csv', 'excel', 'json_file'
            source_config: Configuration for the source
            sample_size: Number of records to fetch
            
        Returns:
            (sample_records, metadata)
        """
        if source_type == 'json_api':
            return await self._fetch_from_api(source_config, sample_size)
        elif source_type == 'csv':
            return await self._fetch_from_csv(source_config, sample_size)
        elif source_type == 'excel':
            return await self._fetch_from_excel(source_config, sample_size)
        elif source_type == 'json_file':
            return await self._fetch_from_json_file(source_config, sample_size)
        else:
            raise ValueError(f"Unsupported source type: {source_type}")
    
    async def _fetch_from_api(
        self,
        config: Dict[str, Any],
        sample_size: int
    ) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
        """Fetch from JSON API endpoint"""
        url = config.get('url')
        headers = config.get('headers', {})
        query_params = config.get('query_params', {})
        auth_token = config.get('auth_token')
        
        if auth_token:
            headers['Authorization'] = f"Bearer {auth_token}"
        
        # Add date range if auto_calculate is enabled
        # if config.get('auto_calculate_dates', True):
        today = datetime.now()
        first_day_current = today.replace(day=1)
        last_day_previous = first_day_current - relativedelta(days=1)
        first_day_previous = last_day_previous.replace(day=1)
        
        query_params.setdefault('start_date', first_day_previous.strftime("%Y-%m-%d"))
        query_params.setdefault('end_date', last_day_previous.strftime("%Y-%m-%d"))
        
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.get(url, params=query_params, headers=headers)
                response.raise_for_status()
                data = response.json()
                
                # Extract records from various JSON structures
                records = self._extract_records_from_json(data)
                
                metadata = {
                    'total_records': len(records),
                    'source_type': 'json_api',
                    'url': url,
                    'date_range': {
                        'start': query_params.get('start_date'),
                        'end': query_params.get('end_date')
                    }
                }
                
                return records[:sample_size], metadata
                
        except Exception as e:
            raise Exception(f"Error fetching from API: {str(e)}")
    
    async def _fetch_from_csv(
        self,
        config: Dict[str, Any],
        sample_size: int
    ) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
        """Fetch from CSV file or URL"""
        source = config.get('source')  # file path or URL
        encoding = config.get('encoding', 'utf-8')
        delimiter = config.get('delimiter', ',')
        
        try:
            # Read CSV with pandas for robust handling
            if source and source.startswith('http'):
                df = pd.read_csv(source, encoding=encoding, delimiter=delimiter)
            else:
                # File upload - source would be file content
                file_content = config.get('file_content')
                if not file_content:
                    raise ValueError("Either 'source' URL or 'file_content' must be provided")
                df = pd.read_csv(io.StringIO(file_content), encoding=encoding, delimiter=delimiter)
            
            # Convert to list of dicts
            records = df.head(sample_size).to_dict('records')
            
            # Clean NaN values
            records = self._clean_records(records)
            
            metadata = {
                'total_records': len(df),
                'source_type': 'csv',
                'columns': list(df.columns),
                'shape': df.shape
            }
            
            return records, metadata
            
        except Exception as e:
            raise Exception(f"Error reading CSV: {str(e)}")
    
    async def _fetch_from_excel(
        self,
        config: Dict[str, Any],
        sample_size: int
    ) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
        """Fetch from Excel file"""
        file_content = config.get('file_content')
        sheet_name = config.get('sheet_name', 0)  # Default to first sheet
        
        try:
            # Read Excel with pandas
            if isinstance(file_content, bytes):
                df = pd.read_excel(io.BytesIO(file_content), sheet_name=sheet_name)
            else:
                df = pd.read_excel(file_content, sheet_name=sheet_name)
            
            records = df.head(sample_size).to_dict('records')
            records = self._clean_records(records)
            
            metadata = {
                'total_records': len(df),
                'source_type': 'excel',
                'sheet_name': sheet_name,
                'columns': list(df.columns),
                'shape': df.shape
            }
            
            return records, metadata
            
        except Exception as e:
            raise Exception(f"Error reading Excel: {str(e)}")
    
    async def _fetch_from_json_file(
        self,
        config: Dict[str, Any],
        sample_size: int
    ) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
        """Fetch from JSON file"""
        file_content = config.get('file_content')
        
        try:
            if isinstance(file_content, str):
                data = json.loads(file_content)
            else:
                data = json.load(file_content)
            
            records = self._extract_records_from_json(data)
            
            metadata = {
                'total_records': len(records),
                'source_type': 'json_file'
            }
            
            return records[:sample_size], metadata
            
        except Exception as e:
            raise Exception(f"Error reading JSON file: {str(e)}")
    
    def _extract_records_from_json(self, data: Any) -> List[Dict[str, Any]]:
        """Extract records from various JSON structures"""
        if isinstance(data, list):
            return data
        elif isinstance(data, dict):
            # Try common keys
            for key in ['data', 'records', 'results', 'items', 'calls', 'transactions']:
                if key in data and isinstance(data[key], list):
                    return data[key]
            # If no known key, treat the dict as a single record
            return [data]
        else:
            return []
    
    def _clean_records(self, records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Clean records - handle NaN, None, convert types"""
        cleaned = []
        for record in records:
            clean_record = {}
            for key, value in record.items():
                # Handle pandas NaN
                if pd.isna(value):
                    clean_record[key] = None
                # Convert numpy types to python types
                elif hasattr(value, 'item'):
                    clean_record[key] = value.item()
                else:
                    clean_record[key] = value
            cleaned.append(clean_record)
        return cleaned
    
    def get_supported_formats(self) -> List[Dict[str, str]]:
        """Return list of supported data source formats"""
        return [
            {
                "type": "json_api",
                "name": "JSON API",
                "description": "REST API endpoint returning JSON data",
                "icon": "🔌"
            },
            {
                "type": "csv",
                "name": "CSV File",
                "description": "Comma-separated values file",
                "icon": "📄"
            },
            {
                "type": "excel",
                "name": "Excel File",
                "description": "Microsoft Excel spreadsheet (.xlsx, .xls)",
                "icon": "📊"
            },
            {
                "type": "json_file",
                "name": "JSON File",
                "description": "JSON data file",
                "icon": "📋"
            }
        ]