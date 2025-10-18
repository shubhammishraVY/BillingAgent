# app/services/ai_verification_service.py
import json
import os
from openai import OpenAI
from pathlib import Path
from typing import Dict, Any, Optional
from pydantic import BaseModel

# Load environment variables
try:
    from dotenv import load_dotenv
    env_path = Path(__file__).parent.parent / ".env"
    load_dotenv(dotenv_path=env_path)
except ImportError:
    pass


class DataIdentification(BaseModel):
    """Minimal AI output - just identify what type of data this is"""
    data_type: str
    billable_field: str


class AIVerificationService:
    """
    Minimal AI service - only identifies data type and billable field
    The rest of the configuration comes from pre-defined profiles
    """
    
    def __init__(self, openai_api_key: Optional[str] = None, enabled: bool = True):
        self.enabled = enabled and openai_api_key is not None
        if self.enabled:
            self.client = OpenAI(api_key=openai_api_key)
            self.model = os.getenv("OPENAI_MODEL", "gpt-4o")
    
    def is_enabled(self) -> bool:
        """Check if AI verification is enabled"""
        return self.enabled
    
    def _clean_sample_record(self, sample_record: Dict[str, Any]) -> Dict[str, Any]:
        """Remove large text fields to reduce tokens"""
        fields_to_remove = [
            "transcript", "formatted_transcript", "raw_transcript",
            "conversation_text", "full_text", "notes", "description", "details",
            "extracted_variables", "input_variables", "lead", "recording_url","webhookResponse",
            "webhookSent","webhookSentAt"
        ]
        
        cleaned = {}
        for key, value in sample_record.items():
            if key not in fields_to_remove:
                # Also skip very long strings
                if isinstance(value, str) and len(value) > 100:
                    cleaned[key] = f"[Long text - {len(value)} chars]"
                else:
                    cleaned[key] = value
        
        return cleaned
    
    async def identify_data_type(self, sample_record: Dict[str, Any]) -> DataIdentification:
        """
        Minimal AI call - just identify data type and billable field
        
        Args:
            sample_record: One record from the API
            
        Returns:
            DataIdentification with data_type and billable_field
        """
        if not self.enabled:
            raise Exception("AI verification is not enabled. Set OPENAI_API_KEY to enable.")
        
        # Clean the sample
        cleaned = self._clean_sample_record(sample_record)
        sample_json = json.dumps(cleaned, indent=2)
        
        # Minimal schema
        schema = {
            "type": "object",
            "properties": {
                "data_type": {
                    "type": "string",
                    "enum": [
                        "call_logs", "call_logs_minutes",
                        "transactions", "transactions_dollars",
                        "api_calls", "storage_usage_mb", "storage_usage_gb",
                        "units_sold"
                    ]
                },
                "billable_field": {
                    "type": "string"
                }
            },
            "required": ["data_type", "billable_field"]
        }
        
        # Minimal prompt
        prompt = f"""Identify the data type and billable field:

{sample_json}

Data types:
- call_logs: duration in seconds
- call_logs_minutes: pre-calculated minutes
- transactions: amount in cents
- transactions_dollars: amount in dollars
- api_calls: count requests
- storage_usage_mb/gb: storage size
- units_sold: quantity

Return only data_type and billable_field."""
        
        try:
            tool_definition = {
                "type": "function",
                "function": {
                    "name": "identify",
                    "description": "Identify data type and billable field",
                    "parameters": schema
                }
            }
            
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "You are a billing data analyst. Identify data type and billable field. One sentence only."},
                    {"role": "user", "content": prompt}
                ],
                tools=[tool_definition],
                tool_choice={"type": "function", "function": {"name": "identify"}},
                temperature=0.0,
                max_tokens=100
            )
            
            tool_call = response.choices[0].message.tool_calls[0]
            result = json.loads(tool_call.function.arguments)
            
            return DataIdentification(**result)
            
        except Exception as e:
            raise Exception(f"AI identification failed: {str(e)}")