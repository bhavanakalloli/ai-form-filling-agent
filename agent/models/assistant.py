import openai
import json
import re
from typing import Dict, List, Any, Optional
from datetime import datetime
from dotenv import load_dotenv
import os

load_dotenv()


class FormDataExtractor:
    """Assistant class for extracting clean form data from conversation history"""

    def __init__(self, openai_api_key: str):
        """Initialize the assistant with OpenAI API key"""
        openai.api_key = openai_api_key

    def extract_clean_form_data(self, conversation_history: List[Dict]) -> Dict:
        """Extract clean, structured form data from conversation history using LLM"""
        try:
            extraction_prompt = self._build_extraction_prompt(conversation_history)

            # Use OpenAI to extract clean data
            response = openai.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {
                        "role": "system",
                        "content": "You are a precise data extraction specialist. Return only valid JSON with no additional text or explanations.",
                    },
                    {"role": "user", "content": extraction_prompt},
                ],
                max_tokens=1000,
                temperature=0.1,
            )

            # Parse the JSON response
            clean_data = json.loads(response.choices[0].message.content.strip())

            # Validate and clean the extracted data
            clean_data = self._validate_and_clean_data(clean_data)

            print("=== CLEAN DATA EXTRACTED BY ASSISTANT ===")
            print(json.dumps(clean_data, indent=2))

            return clean_data

        except Exception as e:
            print(f"Error in assistant data extraction: {e}")
            # Return default values if extraction fails
            return self._get_default_values()

    def _build_extraction_prompt(self, conversation_history: List[Dict]) -> str:
        """Build the extraction prompt for the LLM"""
        return f"""
You are a data extraction specialist. Extract form information from a conversation and return clean, structured JSON data.

REQUIRED FORM FIELDS TO EXTRACT:
1. first_name (person's first name)
2. last_name (person's last name)  
3. contract_number (insurance/annuity contract number - usually 6+ digits)
4. address (street address)
5. city (city name)
6. state (state abbreviation like TX, CA, NY)
7. zip (ZIP code)
8. phone (phone number in format (XXX) XXX-XXXX)
9. email (email address)
10. ssn (Social Security Number in XXX-XX-XXXX format)
11. withdrawal_amount (monetary amount for withdrawal)
12. routing_number (bank routing number - 9 digits)
13. account_number (bank account number)
14. signature_date (date in MM/DD/YYYY format, use today: {datetime.now().strftime('%m/%d/%Y')} if not specified)
15. transaction_type (type of transaction)
16. withdrawal_option (withdrawal option chosen)
17. financial_institution (bank/institution name)
18. account_type (checking/savings)
19. federal_tax_withholding (yes/no for federal tax withholding)
20. state_tax_percent (percentage for state tax)
21. signature_full_name (full name for signature)

CONVERSATION HISTORY:
{json.dumps(conversation_history, indent=2)}

EXTRACTION RULES:
1. Extract ONLY actual information provided by the user (human), ignore AI assistant suggestions
2. Look for real names, numbers, addresses provided by the user
3. If user mentioned "sample data", "None", or asked to use defaults for missing fields, use these defaults:
   - Text fields: "None" 
   - Numbers/amounts: "10"
   - Phone: "1234567894"
   - Email: "None@example.com" 
   - SSN: "123-45-6789"
   - Date: "{datetime.now().strftime('%m/%d/%Y')}"
4. Convert state names to 2-letter codes (texas/TX, california/CA, etc.)
5. Format phone numbers as (XXX) XXX-XXXX
6. Format SSN as XXX-XX-XXXX
7. Extract contract numbers as numeric strings
8. If user provided real information but also mentioned sample data, prioritize the real information

RETURN ONLY VALID JSON:
{{
    "first_name": "value",
    "last_name": "value",
    "contract_number": "value",
    "address": "value",
    "city": "value", 
    "state": "value",
    "zip": "value",
    "phone": "value",
    "email": "value",
    "ssn": "value",
    "withdrawal_amount": "value",
    "routing_number": "value",
    "account_number": "value",
    "signature_date": "value",
    "transaction_type": "value",
    "withdrawal_option": "value",
    "financial_institution": "value",
    "account_type": "value",
    "federal_tax_withholding": "value",
    "state_tax_percent": "value",
    "signature_full_name": "value"
}}
"""

    def _validate_and_clean_data(self, data: Dict) -> Dict:
        """Validate and clean the extracted data"""
        cleaned = {}

        # Define validation rules
        validations = {
            "first_name": lambda x: self._clean_name(x),
            "last_name": lambda x: self._clean_name(x),
            "contract_number": lambda x: self._clean_contract_number(x),
            "address": lambda x: self._clean_text(x),
            "city": lambda x: self._clean_name(x),
            "state": lambda x: self._clean_state(x),
            "zip": lambda x: self._clean_zip(x),
            "phone": lambda x: self._clean_phone(x),
            "email": lambda x: self._clean_email(x),
            "ssn": lambda x: self._clean_ssn(x),
            "withdrawal_amount": lambda x: self._clean_amount(x),
            "routing_number": lambda x: self._clean_routing_number(x),
            "account_number": lambda x: self._clean_account_number(x),
            "signature_date": lambda x: self._clean_date(x),
            "transaction_type": lambda x: self._clean_text(x),
            "withdrawal_option": lambda x: self._clean_text(x),
            "financial_institution": lambda x: self._clean_text(x),
            "account_type": lambda x: self._clean_text(x),
            "federal_tax_withholding": lambda x: self._clean_text(x),
            "state_tax_percent": lambda x: self._clean_amount(x),
            "signature_full_name": lambda x: self._clean_text(x),
        }

        # Apply validations
        for field, validator in validations.items():
            raw_value = data.get(field, "None")
            cleaned[field] = validator(raw_value)

        return cleaned

    def _clean_name(self, value: str) -> str:
        """Clean name fields"""
        if not value or value.lower() in ["none", "null", ""]:
            return "None"
        # Remove non-alphabetic characters except spaces
        cleaned = re.sub(r"[^a-zA-Z\s]", "", str(value)).strip()
        return cleaned.title() if cleaned else "None"

    def _clean_text(self, value: str) -> str:
        """Clean general text fields"""
        if not value or value.lower() in ["none", "null", ""]:
            return "None"
        return str(value).strip()

    def _clean_contract_number(self, value: str) -> str:
        """Clean contract number - extract digits"""
        if not value or value.lower() in ["none", "null", ""]:
            return "10"
        # Extract only digits
        digits = re.sub(r"\D", "", str(value))
        return digits if len(digits) >= 6 else "10"

    def _clean_state(self, value: str) -> str:
        """Clean and convert state to abbreviation"""
        if not value or value.lower() in ["none", "null", ""]:
            return "None"

        state_mapping = {
            "texas": "TX",
            "california": "CA",
            "new york": "NY",
            "florida": "FL",
            "illinois": "IL",
            "pennsylvania": "PA",
            "ohio": "OH",
            "georgia": "GA",
            "north carolina": "NC",
            "michigan": "MI",
        }

        value_lower = str(value).lower().strip()
        if value_lower in state_mapping:
            return state_mapping[value_lower]
        elif len(value.strip()) == 2:
            return value.strip().upper()
        else:
            return "None"

    def _clean_zip(self, value: str) -> str:
        """Clean ZIP code"""
        if not value or value.lower() in ["none", "null", ""]:
            return "10"
        # Extract digits
        digits = re.sub(r"\D", "", str(value))
        return digits if len(digits) >= 5 else "10"

    def _clean_phone(self, value: str) -> str:
        """Clean and format phone number"""
        if not value or value.lower() in ["none", "null", ""]:
            return "1234567894"

        # Extract digits
        digits = re.sub(r"\D", "", str(value))

        if len(digits) == 10:
            return f"({digits[:3]}) {digits[3:6]}-{digits[6:]}"
        elif len(digits) == 11 and digits[0] == "1":
            return f"({digits[1:4]}) {digits[4:7]}-{digits[7:]}"
        else:
            return "1234567894"

    def _clean_email(self, value: str) -> str:
        """Clean email address"""
        if not value or value.lower() in ["none", "null", ""]:
            return "None@example.com"

        # Basic email validation
        if "@" in str(value) and "." in str(value):
            return str(value).strip()
        else:
            return "None@example.com"

    def _clean_ssn(self, value: str) -> str:
        """Clean and format SSN"""
        if not value or value.lower() in ["none", "null", ""]:
            return "123-45-6789"

        # Extract digits
        digits = re.sub(r"\D", "", str(value))

        if len(digits) == 9:
            return f"{digits[:3]}-{digits[3:5]}-{digits[5:]}"
        else:
            return "123-45-6789"

    def _clean_amount(self, value: str) -> str:
        """Clean monetary amounts and percentages"""
        if not value or value.lower() in ["none", "null", ""]:
            return "10"

        # Extract digits and decimal point
        cleaned = re.sub(r"[^\d.]", "", str(value))
        return cleaned if cleaned else "10"

    def _clean_routing_number(self, value: str) -> str:
        """Clean routing number (9 digits)"""
        if not value or value.lower() in ["none", "null", ""]:
            return "123456789"

        digits = re.sub(r"\D", "", str(value))
        return digits if len(digits) == 9 else "123456789"

    def _clean_account_number(self, value: str) -> str:
        """Clean account number"""
        if not value or value.lower() in ["none", "null", ""]:
            return "1234567890"

        digits = re.sub(r"\D", "", str(value))
        return digits if len(digits) >= 8 else "1234567890"

    def _clean_date(self, value: str) -> str:
        """Clean and format date"""
        if not value or value.lower() in ["none", "null", ""]:
            return datetime.now().strftime("%m/%d/%Y")

        # Try to extract date pattern
        date_pattern = re.search(r"(\d{1,2})[/\-](\d{1,2})[/\-](\d{4})", str(value))
        if date_pattern:
            month, day, year = date_pattern.groups()
            return f"{month.zfill(2)}/{day.zfill(2)}/{year}"
        else:
            return datetime.now().strftime("%m/%d/%Y")

    def _get_default_values(self) -> Dict:
        """Return default values for all fields"""
        return {
            "first_name": "None",
            "last_name": "None",
            "contract_number": "10",
            "address": "None",
            "city": "None",
            "state": "None",
            "zip": "10",
            "phone": "1234567894",
            "email": "None@example.com",
            "ssn": "123-45-6789",
            "withdrawal_amount": "10",
            "routing_number": "123456789",
            "account_number": "1234567890",
            "signature_date": datetime.now().strftime("%m/%d/%Y"),
            "transaction_type": "None",
            "withdrawal_option": "None",
            "financial_institution": "None",
            "account_type": "None",
            "federal_tax_withholding": "None",
            "state_tax_percent": "10",
            "signature_full_name": "None None",
        }


def main():
    """Test the assistant"""
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        print("Please set your OPENAI_API_KEY environment variable")
        return

    # Test conversation
    test_conversation = [
        {"role": "user", "content": "use akash gupta as my first and last name"},
        {"role": "assistant", "content": "Got it! Your name is Akash Gupta."},
        {"role": "user", "content": "it's 8492932"},
        {"role": "assistant", "content": "Thank you for the contract number."},
        {"role": "user", "content": "use texas and zip as 789283"},
        {"role": "assistant", "content": "Using Texas and ZIP 789283."},
    ]

    assistant = FormDataExtractor(api_key)
    clean_data = assistant.extract_clean_form_data(test_conversation)

    print("=== EXTRACTED DATA ===")
    print(json.dumps(clean_data, indent=2))


if __name__ == "__main__":
    main()
