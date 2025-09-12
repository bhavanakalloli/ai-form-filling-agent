import fitz  # PyMuPDF
import openai
import json
import re
from typing import Dict, List, Any, Optional
import os
from datetime import datetime
from dotenv import load_dotenv
import aspose.pdf as ap
from datetime import timedelta
import random

# Try to import assistant, handle both relative and absolute imports
try:
    from .assistant import FormDataExtractor
except ImportError:
    try:
        from models.assistant import FormDataExtractor
    except ImportError:
        # If assistant import fails, we'll create a fallback class
        FormDataExtractor = None

load_dotenv()  # Load environment variables from .env file


class ConversationalFormAgent:
    def __init__(self, openai_api_key: str):
        """Initialize the conversational form agent with OpenAI API key"""
        openai.api_key = openai_api_key
        self.conversation_history = []
        self.extracted_data = {}
        self.required_fields = self._get_required_fields_from_txt()
        self.current_field_index = 0
        self.form_complete = False
        self.pdf_fields_mapping = self._get_pdf_field_mapping()

        # Initialize assistant if available
        if FormDataExtractor:
            self.assistant = FormDataExtractor(openai_api_key)
        else:
            self.assistant = None

    def _get_required_fields_from_txt(self) -> List[Dict]:
        """Define the comprehensive fields needed for the form based on fields.txt"""
        return [
            # Section 1: Contract Owner Information
            {
                "key": "first_name",
                "question": "What is your first name?",
                "pdf_field": "OWNER.FIRST_NAME",
                "type": "text",
                "section": "Owner Information",
            },
            {
                "key": "last_name",
                "question": "What is your last name?",
                "pdf_field": "OWNER.LAST_NAME",
                "type": "text",
                "section": "Owner Information",
            },
            {
                "key": "contract_number",
                "question": "What is your contract number?",
                "pdf_field": "OWNER.CONTRACT_NUMBER",
                "type": "text",
                "section": "Owner Information",
            },
            {
                "key": "address",
                "question": "What is your street address?",
                "pdf_field": "OWNER.ADDRESS",
                "type": "text",
                "section": "Owner Information",
            },
            {
                "key": "city",
                "question": "What city do you live in?",
                "pdf_field": "OWNER.CITY",
                "type": "text",
                "section": "Owner Information",
            },
            {
                "key": "state",
                "question": "What state are you in?",
                "pdf_field": "OWNER.STATE",
                "type": "text",
                "section": "Owner Information",
            },
            {
                "key": "zip",
                "question": "What is your ZIP code?",
                "pdf_field": "OWNER.ZIP",
                "type": "text",
                "section": "Owner Information",
            },
            {
                "key": "phone",
                "question": "What is your phone number?",
                "pdf_field": "OWNER.PHONE",
                "type": "text",
                "section": "Owner Information",
            },
            {
                "key": "email",
                "question": "What is your email address?",
                "pdf_field": "OWNER.EMAIL",
                "type": "text",
                "section": "Owner Information",
            },
            # Section 2: Transaction Type
            {
                "key": "transaction_type",
                "question": "What type of transaction do you want? (One Time Withdrawal, RMD, Recurring Withdrawal, Update Existing, or Terminate All)",
                "pdf_field": "TRANSACTION_TYPE",
                "type": "choice",
                "section": "Transaction Type",
            },
            # Section 3: Withdrawal Details
            {
                "key": "withdrawal_amount",
                "question": "What amount would you like to withdraw?",
                "pdf_field": "PARTIAL_WITHDRAWAL_AMOUNT",
                "type": "text",
                "section": "Withdrawal Details",
            },
            {
                "key": "withdrawal_option",
                "question": "Which withdrawal option do you prefer? (Maximum available, Specific amount, or Full withdrawal)",
                "pdf_field": "WITHDRAWAL_OPTION",
                "type": "choice",
                "section": "Withdrawal Details",
            },
            # Section 4: Payment Method
            {
                "key": "financial_institution",
                "question": "What is the name of your financial institution/bank?",
                "pdf_field": "FINANCIAL_INSTITUTION_NAME",
                "type": "text",
                "section": "Payment Method",
            },
            {
                "key": "routing_number",
                "question": "What is your bank's routing number?",
                "pdf_field": "ABA_ROUTING_NUMBER",
                "type": "text",
                "section": "Payment Method",
            },
            {
                "key": "account_number",
                "question": "What is your account number?",
                "pdf_field": "ACCOUNT_NUMBER",
                "type": "text",
                "section": "Payment Method",
            },
            {
                "key": "account_type",
                "question": "Is this a checking or savings account?",
                "pdf_field": "ACCOUNT_TYPE",
                "type": "choice",
                "section": "Payment Method",
            },
            # Section 5: Tax Information
            {
                "key": "federal_tax_withholding",
                "question": "Do you want federal tax withholding? (Yes/No)",
                "pdf_field": "TAX_WITHHOLDING_FEDERAL",
                "type": "checkbox",
                "section": "Tax Information",
            },
            {
                "key": "state_tax_percent",
                "question": "What percentage of state tax would you like withheld? (Enter 0 if none)",
                "pdf_field": "STATE_TAXES_PERCENT",
                "type": "text",
                "section": "Tax Information",
            },
            # Section 6: Signature Information
            {
                "key": "ssn",
                "question": "What is your Social Security Number or Tax ID?",
                "pdf_field": "OWNER.SSN",
                "type": "text",
                "section": "Signature",
            },
            {
                "key": "signature_full_name",
                "question": "Please confirm your full name for the signature section",
                "pdf_field": "OWNER.SIGNATURE_FULL_NAME",
                "type": "text",
                "section": "Signature",
            },
            {
                "key": "signature_date",
                "question": "What is today's date for the signature? (MM/DD/YYYY)",
                "pdf_field": "OWNER.SIGNATURE_DATE",
                "type": "text",
                "section": "Signature",
            },
        ]

    def _get_pdf_field_mapping(self) -> Dict:
        """Map conversation keys to PDF field names"""
        mapping = {}
        for field in self.required_fields:
            mapping[field["key"]] = field["pdf_field"]
        return mapping

    def get_system_prompt(self) -> str:
        """Generate system prompt that encourages completion"""
        current_progress = len(self.extracted_data)
        total_fields = len(self.required_fields)
        
        # If we have substantial progress, encourage completion
        if current_progress >= 8:
            return f"""
            You are a form-filling assistant. You have collected {current_progress} out of {total_fields} fields.
            
            IMPORTANT: You have collected substantial information. If the user seems ready to complete the form, 
            or if you have most essential fields, you should offer to complete the form rather than asking more questions.
            
            Current collected data: {list(self.extracted_data.keys())}
            
            If the user says anything like "that's all", "done", "complete it", or if you have enough information,
            respond with something like: "Perfect! I have enough information to generate your form. Let me prepare it now."
            
            Ask for missing information only if absolutely essential.
            """
        
        # Regular prompt for early stages
        return f"""
        You are a professional form-filling assistant collecting information for an annuity withdrawal form.
        
        Progress: {current_progress}/{total_fields} fields collected
        
        Ask for information naturally, one field at a time. When you have collected most fields (8+), 
        offer to complete the form rather than continuing to ask questions.
        
        Essential fields needed: first_name, last_name, contract_number, address, city, state, zip
        
        Current data collected: {list(self.extracted_data.keys())}
        """

    def chat_with_user(self, user_input: str) -> str:
        """Handle conversation with user - completion-focused version"""
        # Add user input to conversation
        self.conversation_history.append({"role": "user", "content": user_input})
        
        # Extract information first
        self._extract_information_from_input(user_input)
        
        # Update progress
        self._update_progress()
        
        current_progress = len(self.extracted_data)
        
        # Check for completion scenarios
        # Updated code
# Check for completion scenarios
        if self.check_for_completion_request(user_input) or current_progress >= 7:
            self.form_complete = True
            return "Perfect! I have collected all the necessary information. Let me generate your filled form now."

        # If we have good progress, be more decisive about completion
        if current_progress >= 6:
            missing_essentials = []
            essential_fields = ["first_name", "last_name", "contract_number", "address", "city", "state", "zip"]
            for field in essential_fields:
                if field not in self.extracted_data:
                    missing_essentials.append(field.replace("_", " ").title())
            
            if not missing_essentials:
                return "Excellent! I have all the essential information needed. Shall I generate your form now?"
            elif len(missing_essentials) <= 1:
                return f"Almost done! I just need your {missing_essentials[0]}. Can you provide that?"
        
        # Get LLM response for continuing conversation
        try:
            response = openai.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": self.get_system_prompt()},
                    *self.conversation_history # Last 10 messages for context
                ],
                max_tokens=150,
                temperature=0.3
            )
            
            assistant_response = response.choices[0].message.content.strip()
            self.conversation_history.append({"role": "assistant", "content": assistant_response})
            
            return assistant_response
            
        except Exception as e:
            print(f"Error in LLM call: {e}")
            return "I understand. Could you please provide any additional information you'd like to include?"

    def _extract_information_from_input(self, user_input: str):
        """Extract structured information from natural language input"""
        input_lower = user_input.lower().strip()

        # Try to extract ANY relevant information from the input, not just current field
        self._extract_any_available_fields(user_input)

        # Get current field we're trying to fill
        if self.current_field_index < len(self.required_fields):
            current_field = self.required_fields[self.current_field_index]
            field_key = current_field["key"]

            # Extract based on field type and context
            if field_key == "first_name":
                name = self._extract_name(user_input, "first")
                if name:
                    self.extracted_data["first_name"] = name

            elif field_key == "last_name":
                # Try to extract last name, or use remaining part if full name given
                name = self._extract_name(user_input, "last")
                if name:
                    self.extracted_data["last_name"] = name
                elif not re.search(r"\d", user_input) and re.match(
                    r"^[a-zA-Z\s]+$", user_input.strip()
                ):
                    # If it's just alphabetic text and no numbers, treat as last name
                    self.extracted_data["last_name"] = user_input.strip()

            elif field_key == "contract_number":
                contract = self._extract_contract_number(user_input)
                if contract:
                    self.extracted_data["contract_number"] = contract

            elif field_key == "address":
                address = self._extract_address(user_input)
                if address:
                    self.extracted_data["address"] = address
                elif not self._looks_like_other_field_type(user_input):
                    # If it doesn't look like phone/email/etc, treat as address
                    self.extracted_data["address"] = user_input.strip()

            elif field_key == "city":
                city = self._extract_city(user_input)
                if city:
                    self.extracted_data["city"] = city

            elif field_key == "state":
                state = self._extract_state(user_input)
                if state:
                    self.extracted_data["state"] = state

            elif field_key == "zip":
                zip_code = self._extract_zip(user_input)
                if zip_code:
                    self.extracted_data["zip"] = zip_code

            elif field_key == "phone":
                phone = self._extract_phone(user_input)
                if phone:
                    self.extracted_data["phone"] = phone

            elif field_key == "email":
                email = self._extract_email(user_input)
                if email:
                    self.extracted_data["email"] = email

            elif field_key == "ssn":
                ssn = self._extract_ssn(user_input)
                if ssn:
                    self.extracted_data["ssn"] = ssn

            elif field_key == "withdrawal_amount":
                amount = self._extract_amount(user_input)
                if amount:
                    self.extracted_data["withdrawal_amount"] = amount

            elif field_key == "routing_number":
                routing = self._extract_routing_number(user_input)
                if routing:
                    self.extracted_data["routing_number"] = routing

            elif field_key == "account_number":
                account = self._extract_account_number(user_input)
                if account:
                    self.extracted_data["account_number"] = account

            elif field_key == "signature_date":
                date = self._extract_date(user_input)
                if date:
                    self.extracted_data["signature_date"] = date
                else:
                    # Default to today's date if not specified
                    self.extracted_data["signature_date"] = datetime.now().strftime(
                        "%m/%d/%Y"
                    )

            else:
                # For choice fields and other types, store the cleaned input
                cleaned_input = re.sub(r"[^\w\s@.-]", "", user_input).strip()
                if cleaned_input:
                    self.extracted_data[field_key] = cleaned_input

    def _extract_any_available_fields(self, user_input: str):
        """Extract any recognizable field data from user input, regardless of current field"""
        # Try to extract multiple types of information from the same input

        # Always try to extract email if present
        if "email" not in self.extracted_data:
            email = self._extract_email(user_input)
            if email:
                self.extracted_data["email"] = email

        # Always try to extract phone if present
        if "phone" not in self.extracted_data:
            phone = self._extract_phone(user_input)
            if phone:
                self.extracted_data["phone"] = phone

        # Always try to extract SSN if present
        if "ssn" not in self.extracted_data:
            ssn = self._extract_ssn(user_input)
            if ssn:
                self.extracted_data["ssn"] = ssn

        # Try to extract contract number if looks like one
        if "contract_number" not in self.extracted_data:
            contract = self._extract_contract_number(user_input)
            if contract:
                self.extracted_data["contract_number"] = contract

        # Try to extract ZIP code if present
        if "zip" not in self.extracted_data:
            zip_code = self._extract_zip(user_input)
            if zip_code:
                self.extracted_data["zip"] = zip_code

        # Try to extract state if present
        if "state" not in self.extracted_data:
            state = self._extract_state(user_input)
            if state:
                self.extracted_data["state"] = state

        # Extract names from any input that contains names
        if "first_name" not in self.extracted_data:
            first_name = self._extract_name(user_input, "first")
            if first_name:
                self.extracted_data["first_name"] = first_name

        if "last_name" not in self.extracted_data:
            last_name = self._extract_name(user_input, "last")
            if last_name:
                self.extracted_data["last_name"] = last_name

        # Handle conversational patterns like "use texas and zip as 789283"
        self._extract_conversational_patterns(user_input)

    def _extract_conversational_patterns(self, user_input: str):
        """Extract field data from conversational patterns"""
        input_lower = user_input.lower()

        # Pattern: "use [state] and zip as [number]"
        state_zip_pattern = re.search(
            r"use\s+([a-zA-Z\s]+)\s+and\s+zip\s+as\s+(\d+)", input_lower
        )
        if state_zip_pattern:
            state_text = state_zip_pattern.group(1).strip()
            zip_code = state_zip_pattern.group(2)

            # Extract state
            if "state" not in self.extracted_data:
                state = self._extract_state(state_text)
                if state:
                    self.extracted_data["state"] = state
                elif state_text in ["texas", "tx"]:
                    self.extracted_data["state"] = "TX"
                elif state_text in ["california", "ca", "calif"]:
                    self.extracted_data["state"] = "CA"
                elif state_text in ["new york", "ny"]:
                    self.extracted_data["state"] = "NY"
                elif state_text in ["florida", "fl"]:
                    self.extracted_data["state"] = "FL"
                else:
                    # Use first two letters uppercased as fallback
                    self.extracted_data["state"] = state_text[:2].upper()

            # Extract zip
            if "zip" not in self.extracted_data:
                self.extracted_data["zip"] = zip_code

        # Pattern: "use [first_name] [last_name] as my first and last name"
        name_pattern = re.search(
            r"use\s+([a-zA-Z]+)\s+([a-zA-Z]+)\s+as\s+my\s+first\s+and\s+last\s+name",
            input_lower,
        )
        if name_pattern:
            if "first_name" not in self.extracted_data:
                self.extracted_data["first_name"] = name_pattern.group(1).title()
            if "last_name" not in self.extracted_data:
                self.extracted_data["last_name"] = name_pattern.group(2).title()

        # Pattern: extract standalone numbers that could be zip or contract
        numbers = re.findall(r"\b\d{5,}\b", user_input)
        for number in numbers:
            if len(number) == 5 or len(number) == 6:  # Could be zip
                if "zip" not in self.extracted_data:
                    self.extracted_data["zip"] = number
            elif len(number) >= 6:  # Could be contract number
                if "contract_number" not in self.extracted_data:
                    self.extracted_data["contract_number"] = number

    def _looks_like_other_field_type(self, text: str) -> bool:
        """Check if text looks like it belongs to a different field type"""
        # Check if it looks like email
        if "@" in text and "." in text:
            return True
        # Check if it looks like phone
        if re.search(r"\d{3}.*\d{3}.*\d{4}", text):
            return True
        # Check if it looks like SSN
        if re.search(r"\d{3}[-\s]?\d{2}[-\s]?\d{4}", text):
            return True
        return False

    def _extract_name(self, text: str, name_type: str) -> Optional[str]:
        """Extract first or last name from text"""
        text = text.strip()

        # Handle "My name is John Smith" format
        if "my name is" in text.lower():
            name_match = re.search(r"my name is\s+([a-zA-Z\s]+)", text, re.IGNORECASE)
            if name_match:
                full_name = name_match.group(1).strip()
                names = full_name.split()
                if len(names) >= 2:
                    if name_type == "first":
                        return names[0]
                    else:
                        return " ".join(names[1:])
                elif len(names) == 1:
                    return names[0] if name_type == "first" else None

        # Handle direct name input
        names = text.split()
        if len(names) >= 2:
            if name_type == "first":
                return names[0]
            else:
                return " ".join(names[1:])
        elif len(names) == 1 and re.match(r"^[a-zA-Z]+$", names[0]):
            return names[0]

        return None

    def _extract_contract_number(self, text: str) -> Optional[str]:
        """Extract contract number from text"""
        # Look for patterns like contract numbers (typically 6+ digits)
        contract_match = re.search(r"\b(\d{6,})\b", text)
        if contract_match:
            return contract_match.group(1)
        return None

    def _extract_address(self, text: str) -> Optional[str]:
        """Extract street address from text"""
        # Basic address extraction - look for number + street pattern
        address_match = re.search(
            r"\d+\s+[a-zA-Z\s]+(street|st|avenue|ave|road|rd|drive|dr|lane|ln|boulevard|blvd|way|place|pl)",
            text,
            re.IGNORECASE,
        )
        if address_match:
            return address_match.group(0).strip()

        # Fallback to any string with numbers and letters
        if re.search(r"\d", text) and re.search(r"[a-zA-Z]", text):
            return text.strip()

        return None

    def _extract_city(self, text: str) -> Optional[str]:
        """Extract city name from text"""
        # Remove common prefixes and clean
        text = re.sub(
            r"^(i live in|my city is|city:?)\s*", "", text, flags=re.IGNORECASE
        )
        # City is typically alphabetic with possible spaces
        if re.match(r"^[a-zA-Z\s]+$", text.strip()):
            return text.strip()
        return None

    def _extract_state(self, text: str) -> Optional[str]:
        """Extract state from text"""
        # State abbreviations or full names
        state_abbrevs = {
            "alabama": "AL",
            "alaska": "AK",
            "arizona": "AZ",
            "arkansas": "AR",
            "california": "CA",
            "colorado": "CO",
            "connecticut": "CT",
            "delaware": "DE",
            "florida": "FL",
            "georgia": "GA",
            "hawaii": "HI",
            "idaho": "ID",
            "illinois": "IL",
            "indiana": "IN",
            "iowa": "IA",
            "kansas": "KS",
            "kentucky": "KY",
            "louisiana": "LA",
            "maine": "ME",
            "maryland": "MD",
            "massachusetts": "MA",
            "michigan": "MI",
            "minnesota": "MN",
            "mississippi": "MS",
            "missouri": "MO",
            "montana": "MT",
            "nebraska": "NE",
            "nevada": "NV",
            "new hampshire": "NH",
            "new jersey": "NJ",
            "new mexico": "NM",
            "new york": "NY",
            "north carolina": "NC",
            "north dakota": "ND",
            "ohio": "OH",
            "oklahoma": "OK",
            "oregon": "OR",
            "pennsylvania": "PA",
            "rhode island": "RI",
            "south carolina": "SC",
            "south dakota": "SD",
            "tennessee": "TN",
            "texas": "TX",
            "utah": "UT",
            "vermont": "VT",
            "virginia": "VA",
            "washington": "WA",
            "west virginia": "WV",
            "wisconsin": "WI",
            "wyoming": "WY",
        }

        text_lower = text.lower().strip()

        # Check if it's a state abbreviation
        if len(text.strip()) == 2 and text.strip().upper() in state_abbrevs.values():
            return text.strip().upper()

        # Check if it's a full state name
        if text_lower in state_abbrevs:
            return state_abbrevs[text_lower]

        return None

    def _extract_zip(self, text: str) -> Optional[str]:
        """Extract ZIP code from text"""
        # Look for 5 or 9 digit ZIP codes, or 6 digit codes (common internationally)
        zip_match = re.search(r"\b(\d{5,6}(?:-\d{4})?)\b", text)
        if zip_match:
            return zip_match.group(1)
        return None

    def _extract_phone(self, text: str) -> Optional[str]:
        """Extract and normalize phone number"""
        # Extract digits only
        digits = re.sub(r"\D", "", text)

        if len(digits) == 10:
            return f"({digits[:3]}) {digits[3:6]}-{digits[6:]}"
        elif len(digits) == 11 and digits[0] == "1":
            return f"({digits[1:4]}) {digits[4:7]}-{digits[7:]}"

        return None

    def _extract_email(self, text: str) -> Optional[str]:
        """Extract email address"""
        email_match = re.search(
            r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b", text
        )
        if email_match:
            return email_match.group(0)
        return None

    def _extract_ssn(self, text: str) -> Optional[str]:
        """Extract and format SSN"""
        # Extract digits only
        digits = re.sub(r"\D", "", text)

        if len(digits) == 9:
            return f"{digits[:3]}-{digits[3:5]}-{digits[5:]}"

        return None

    def _extract_amount(self, text: str) -> Optional[str]:
        """Extract monetary amount"""
        # Look for dollar amounts
        amount_match = re.search(r"\$?([\d,]+(?:\.\d{2})?)", text)
        if amount_match:
            return amount_match.group(1).replace(",", "")
        return None

    def _extract_routing_number(self, text: str) -> Optional[str]:
        """Extract routing number (9 digits)"""
        digits = re.sub(r"\D", "", text)
        if len(digits) == 9:
            return digits
        return None

    def _extract_account_number(self, text: str) -> Optional[str]:
        """Extract account number"""
        # Account numbers can vary in length, typically 8-17 digits
        digits = re.sub(r"\D", "", text)
        if 8 <= len(digits) <= 17:
            return digits
        return None

    def _extract_date(self, text: str) -> Optional[str]:
        """Extract date in MM/DD/YYYY format"""
        # Look for date patterns
        date_patterns = [
            r"(\d{1,2})[/\-](\d{1,2})[/\-](\d{4})",
            r"(\d{1,2})[/\-](\d{1,2})[/\-](\d{2})",
        ]

        for pattern in date_patterns:
            match = re.search(pattern, text)
            if match:
                month, day, year = match.groups()
                if len(year) == 2:
                    year = f"20{year}"
                return f"{month.zfill(2)}/{day.zfill(2)}/{year}"

        return None

    def _update_progress(self):
        """Update progress tracking"""
        # Force advancement through fields
        filled_count = len(self.extracted_data)
        
        # If we have data, advance the field index
        if filled_count > self.current_field_index:
            self.current_field_index = filled_count
        
        # Check completion more aggressively
        if filled_count >= 10 or self.current_field_index >= len(self.required_fields):
            print(f"Form completion triggered - filled_count: {filled_count}, field_index: {self.current_field_index}")
            self.form_complete = True
        
        print(f"Progress update - fields filled: {filled_count}, current index: {self.current_field_index}, complete: {self.form_complete}")

    # Updated code
    def check_for_completion_request(self, user_input: str) -> bool:
        """Check if user is requesting to complete the form"""
        completion_phrases = [
            "that's all", "that's everything", "I'm done", "complete the form",
            "generate the pdf", "fill the form", "that's it", "finish",
            "submit", "done", "ready to submit", "proceed", "go ahead",
            "use sample", "use default", "fill remaining", "complete it",
            "yes, generate", "yes, complete", "go ahead", "proceed"
        ]
        
        user_lower = user_input.lower()
        for phrase in completion_phrases:
            if phrase in user_lower:
                return True
        
        # Check for simple affirmative responses when we have enough data
        progress = len(self.extracted_data)
        if progress >= 7 and user_lower.strip() in ["yes", "yeah", "yep", "sure", "ok", "okay"]:
            return True
            
        return False

    def _fill_missing_essential_fields_with_defaults(self):
        """Fill missing essential fields with default values when user requests form completion"""
        essential_fields = [
            "first_name",
            "last_name",
            "contract_number",
            "address",
            "city",
            "state",
            "zip",
        ]

        defaults = {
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
            "signature_full_name": f"{self.extracted_data.get('first_name', 'None')} {self.extracted_data.get('last_name', 'None')}",
        }

        # Fill missing essential fields first
        for field in essential_fields:
            if field not in self.extracted_data:
                self.extracted_data[field] = defaults[field]

        # Fill other common fields
        for field, default_value in defaults.items():
            if field not in self.extracted_data:
                self.extracted_data[field] = default_value

    def has_minimum_required_fields(self) -> bool:
        """Check if we have minimum required fields for PDF generation"""
        essential_fields = [
            "first_name", "last_name", "contract_number", 
            "address", "city", "state", "zip"
        ]
        
        essential_count = sum(1 for field in essential_fields if field in self.extracted_data)
        
        # Lower threshold - if we have 5 out of 7 essential fields, that's enough
        return essential_count >= 5

    def generate_json_for_llm(self) -> Dict:
        """Generate structured JSON that can be used by another LLM to fill the PDF"""
        return {
            "conversation_context": {
                "conversation_history": self.conversation_history,
                "extraction_summary": f"Collected {len(self.extracted_data)} out of {len(self.required_fields)} required fields",
            },
            "extracted_data": self.extracted_data,
            "pdf_field_mapping": self.pdf_fields_mapping,
            "completion_status": {
                "is_complete": self.form_complete,
                "completion_percentage": (
                    len(self.extracted_data) / len(self.required_fields)
                )
                * 100,
                "missing_fields": [
                    field["key"]
                    for field in self.required_fields
                    if field["key"] not in self.extracted_data
                ],
            },
            "timestamp": datetime.now().isoformat(),
        }

    def generate_clean_form_data_with_llm(self) -> Dict:
        """Use assistant LLM to extract clean, structured data from the entire conversation"""
        try:
            # Use the assistant to extract clean data if available
            if self.assistant:
                clean_data = self.assistant.extract_clean_form_data(
                    self.conversation_history
                )
                return clean_data
            else:
                # Fallback to inline LLM extraction if assistant not available
                return self._fallback_llm_extraction()

        except Exception as e:
            print(f"Error in assistant data extraction: {e}")
            # Fallback to current extracted data with defaults
            return self._apply_defaults_to_extracted_data()

    def _fallback_llm_extraction(self) -> Dict:
        """Fallback LLM extraction when assistant is not available"""
        try:
            # Create a comprehensive prompt with the full conversation context
            extraction_prompt = f"""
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
{json.dumps(self.conversation_history, indent=2)}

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

            print("=== CLEAN DATA EXTRACTED BY FALLBACK LLM ===")
            print(json.dumps(clean_data, indent=2))

            return clean_data

        except Exception as e:
            print(f"Error in fallback LLM data extraction: {e}")
            # Fallback to current extracted data with defaults
            return self._apply_defaults_to_extracted_data()

    def _apply_defaults_to_extracted_data(self) -> Dict:
        """Apply default values to missing fields in extracted data"""
        defaults = {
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

        clean_data = {}
        for field, default_value in defaults.items():
            clean_data[field] = self.extracted_data.get(field, default_value)

        return clean_data

    def fill_pdf_with_extracted_data(
        self, input_pdf_path: str, output_pdf_path: str
    ) -> bool:
        """Fill the PDF form using LLM-cleaned data"""
        try:
            # Use LLM to get clean, structured data from conversation
            clean_data = self.generate_clean_form_data_with_llm()

            # Create a Form object from the input PDF file
            form = ap.facades.Form(input_pdf_path)
            print(f"Successfully loaded PDF: {input_pdf_path}")

            # Get all available field names from the PDF
            available_fields = form.field_names
            print(f"PDF contains {len(available_fields)} total fields")

            filled_count = 0

            # Fill fields based on our clean data
            for key, value in clean_data.items():
                if key in self.pdf_fields_mapping:
                    pdf_field_name = self.pdf_fields_mapping[key]

                    if pdf_field_name in available_fields:
                        try:
                            form.fill_field(pdf_field_name, str(value))
                            filled_count += 1
                            print(f"Filled field '{pdf_field_name}' with '{value}'")
                        except Exception as e:
                            print(f"Error filling field '{pdf_field_name}': {e}")

            # Handle special signature fields using clean data
            if "first_name" in clean_data and "last_name" in clean_data:
                full_name = f"{clean_data['first_name']} {clean_data['last_name']}"
                try:
                    if "OWNER.SIGNATURE_FULL_NAME" in available_fields:
                        form.fill_field("OWNER.SIGNATURE_FULL_NAME", full_name)
                        filled_count += 1
                        print(f"Filled signature field with '{full_name}'")
                except Exception as e:
                    print(f"Error filling signature field: {e}")

            # Signature date is already in clean_data, no need for separate handling

            # Fill any checkbox fields that were selected using clean data
            checkbox_fields = [
                "TRANSACTION_TYPE",
                "ONE_TIME_WITHDRAWAL",
                "WITHDRAWAL_OPTION",
                "TAX_WITHHOLDING_FEDERAL",
                "ACCOUNT_TYPE",
            ]

            for checkbox_field in checkbox_fields:
                if checkbox_field in available_fields:
                    # Check if we have data that suggests this checkbox should be checked
                    should_check = False

                    if (
                        checkbox_field == "TRANSACTION_TYPE"
                        and "transaction_type" in clean_data
                        and clean_data["transaction_type"] not in ["None", ""]
                    ):
                        should_check = True
                    elif (
                        checkbox_field == "ONE_TIME_WITHDRAWAL"
                        and "withdrawal_amount" in clean_data
                        and clean_data["withdrawal_amount"] not in ["None", ""]
                    ):
                        should_check = True
                    elif (
                        checkbox_field == "TAX_WITHHOLDING_FEDERAL"
                        and "federal_tax_withholding" in clean_data
                    ):
                        should_check = clean_data[
                            "federal_tax_withholding"
                        ].lower() in ["yes", "true", "1"]
                    elif (
                        checkbox_field == "ACCOUNT_TYPE"
                        and "account_type" in clean_data
                        and clean_data["account_type"] not in ["None", ""]
                    ):
                        should_check = True

                    if should_check:
                        try:
                            # Try different checkbox values
                            checkbox_values = ["Yes", "1", "True", "On", "Checked", "X"]
                            for value in checkbox_values:
                                try:
                                    form.fill_field(checkbox_field, value)
                                    filled_count += 1
                                    print(
                                        f"Checked checkbox '{checkbox_field}' with value '{value}'"
                                    )
                                    break
                                except:
                                    continue
                        except Exception as e:
                            print(f"Error checking checkbox '{checkbox_field}': {e}")

            # Save the filled form
            form.save(output_pdf_path)
            print(f"\n=== PDF GENERATION SUMMARY ===")
            print(f"Successfully filled {filled_count} fields")
            print(f"PDF saved as: {output_pdf_path}")
            print(f"Fields from LLM-cleaned data: {len(clean_data)}")

            return True

        except Exception as e:
            print(f"Error filling PDF: {e}")
            import traceback

            traceback.print_exc()
            return False

    def get_completion_summary(self) -> str:
        """Get a summary of extracted data for user confirmation"""
        if not self.extracted_data:
            return "No information has been extracted yet."

        summary = "📋 **EXTRACTED INFORMATION SUMMARY**\n\n"

        # Group by sections
        sections = {}
        for field in self.required_fields:
            section = field["section"]
            if section not in sections:
                sections[section] = []
            if field["key"] in self.extracted_data:
                sections[section].append(
                    f"• {field['key'].replace('_', ' ').title()}: {self.extracted_data[field['key']]}"
                )

        for section, fields in sections.items():
            if fields:
                summary += f"**{section}:**\n"
                summary += "\n".join(fields)
                summary += "\n\n"

        completion_percentage = (
            len(self.extracted_data) / len(self.required_fields)
        ) * 100
        summary += f"**Completion Status:** {len(self.extracted_data)}/{len(self.required_fields)} fields ({completion_percentage:.1f}%)\n\n"

        if self.has_minimum_required_fields():
            summary += "✅ You have provided the minimum required information to fill the form!\n"
            summary += "You can say 'fill the form' to proceed with PDF generation."
        else:
            missing_essential = []
            essential_fields = [
                "first_name",
                "last_name",
                "contract_number",
                "address",
                "city",
                "state",
                "zip",
            ]
            for field in essential_fields:
                if field not in self.extracted_data:
                    missing_essential.append(field.replace("_", " ").title())
            summary += (
                f"⚠️ Still need essential information: {', '.join(missing_essential)}"
            )

        return summary

    def get_progress_summary(self) -> str:
        """Get a summary of current progress"""
        completed = len(self.extracted_data)
        total = len(self.required_fields)
        percentage = (completed / total) * 100 if total > 0 else 0

        remaining_fields = [
            field
            for field in self.required_fields
            if field["key"] not in self.extracted_data
        ]

        return f"""
=== FORM COMPLETION PROGRESS ===
Progress: {completed}/{total} fields ({percentage:.1f}% complete)

COMPLETED FIELDS:
{json.dumps(self.extracted_data, indent=2)}

REMAINING FIELDS:
{[field["question"] for field in remaining_fields]}
"""

    def start_conversation(self) -> str:
        """Start the conversation with an opening message"""
        opening_message = """Hello! I'm here to help you fill out your Nationwide New Heights Select Fixed Indexed Annuity Withdrawal Form.

I'll guide you through this step by step, asking for one piece of information at a time. This will take about 5-10 minutes to complete.

Let's start with some basic information. What is your first name?"""

        self.conversation_history.append(
            {"role": "assistant", "content": opening_message}
        )
        return opening_message

    def start_interactive_session(self):
        """Start an interactive console session for testing"""
        print("=" * 60)
        print("🏦 CONVERSATIONAL FORM FILLING AGENT")
        print("=" * 60)

        print("Available commands:")
        print("- 'progress': See detailed progress summary")
        print("- 'summary': See extracted information summary")
        print(
            "- 'fill the form': Proceed with PDF generation (if minimum fields available)"
        )
        print("- 'json': Get JSON output for LLM")
        print("- 'quit': Exit the session")
        print()

        # Start conversation
        print(f"Agent: {self.start_conversation()}")

        while not self.form_complete:
            try:
                user_input = input("\nYou: ").strip()

                if user_input.lower() in ["quit", "exit", "bye"]:
                    print("\nGoodbye! Your progress has been saved.")
                    print(
                        f"Final progress: {len(self.extracted_data)}/{len(self.required_fields)} fields collected"
                    )
                    break

                if user_input.lower() == "progress":
                    print(self.get_progress_summary())
                    continue

                if user_input.lower() == "summary":
                    print(self.get_completion_summary())
                    continue

                if user_input.lower() == "json":
                    print("\n=== JSON OUTPUT FOR LLM ===")
                    print(json.dumps(self.generate_json_for_llm(), indent=2))
                    continue

                if not user_input:
                    print("Please enter something or type 'quit' to exit.")
                    continue

                # Get AI response
                response = self.chat_with_user(user_input)
                print(f"\nAgent: {response}")

                # Check if form is complete
                if self.form_complete:
                    print("\n" + "=" * 60)
                    print("🎉 FORM COMPLETION SUCCESSFUL!")
                    print("=" * 60)

                    print("📋 FINAL SUMMARY:")
                    print(self.get_completion_summary())
                    print()

                    # Generate JSON for LLM
                    llm_data = self.generate_json_for_llm()
                    print("🔗 JSON for LLM Chain:")
                    print(json.dumps(llm_data, indent=2))
                    print()

                    # Try to fill PDF
                    if os.path.exists("viewDocument.pdf"):
                        print("📄 Generating PDF...")
                        success = self.fill_pdf_with_extracted_data(
                            "viewDocument.pdf", "conversation_filled.pdf"
                        )
                        if success:
                            print(
                                f"\n✅ PDF successfully generated: conversation_filled.pdf"
                            )
                        else:
                            print(f"\n❌ Error generating PDF")
                    else:
                        print(
                            "\n📄 viewDocument.pdf not found - JSON data ready for external PDF generation"
                        )

                    break

            except KeyboardInterrupt:
                print("\n\nProcess interrupted. Your progress has been saved.")
                break
            except Exception as e:
                print(f"An error occurred: {str(e)}")


def main():
    """Main function to run the conversational form agent"""
    # Get OpenAI API key
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        print("Please set your OPENAI_API_KEY environment variable")
        print("You can get one from: https://platform.openai.com/api-keys")
        return

    # Initialize the conversational agent
    agent = ConversationalFormAgent(api_key)

    # Start the interactive conversation
    print("Starting conversational form filling session...")
    print("Available commands:")
    print("- 'progress': See current progress")
    print("- 'json': Get JSON output for LLM")
    print("- 'quit': Exit the session")
    print()

    agent.start_interactive_session()


if __name__ == "__main__":
    main()
