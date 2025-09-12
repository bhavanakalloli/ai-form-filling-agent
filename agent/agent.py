import openai
import json
import re
from datetime import datetime
from dotenv import load_dotenv
import os
from loguru import logger

load_dotenv()

class SimpleFormAgent:
    def __init__(self, api_key):
        openai.api_key = api_key
        self.conversation = []
        self.form_complete = False
        
        # Define required fields and their PDF mappings
        self.fields = {
            'first_name': 'OWNER.FIRST_NAME',
            'last_name': 'OWNER.LAST_NAME', 
            'contract_number': 'OWNER.CONTRACT_NUMBER',
            'address': 'OWNER.ADDRESS',
            'city': 'OWNER.CITY',
            'state': 'OWNER.STATE',
            'zip': 'OWNER.ZIP',
            'phone': 'OWNER.PHONE',
            'email': 'OWNER.EMAIL',
            'ssn': 'OWNER.SSN',
            'withdrawal_amount': 'PARTIAL_WITHDRAWAL_AMOUNT',
            'routing_number': 'ABA_ROUTING_NUMBER',
            'account_number': 'ACCOUNT_NUMBER',
            'transaction_type': 'TRANSACTION_TYPE',
            'withdrawal_option': 'WITHDRAWAL_OPTION',
            'financial_institution': 'FINANCIAL_INSTITUTION_NAME',
            'account_type': 'ACCOUNT_TYPE',
            'federal_tax_withholding': 'TAX_WITHHOLDING_FEDERAL',
            'state_tax_percent': 'STATE_TAXES_PERCENT',
            'signature_full_name': 'OWNER.SIGNATURE_FULL_NAME',
            'signature_date': 'OWNER.SIGNATURE_DATE'
        }

    def chat(self, user_input):
        """Main chat function - handles conversation and completion detection"""
        self.conversation.append({"role": "user", "content": user_input})
        
        # Check if user wants to complete form
        if self._wants_to_complete(user_input):
            self.form_complete = True
            return "Perfect! I have enough information to generate your form. Processing now..."
        
        # Get AI response to continue conversation
        response = self._get_ai_response()
        self.conversation.append({"role": "assistant", "content": response})
        return response

    def _wants_to_complete(self, user_input):
        """Check if user wants to complete the form"""
        completion_phrases = [
            "that's all", "done", "complete", "finish", "submit", 
            "generate", "fill the form", "that's it", "proceed"
        ]
        return any(phrase in user_input.lower() for phrase in completion_phrases)

    def _get_ai_response(self):
        """Get AI response for continuing the conversation"""
        system_prompt = f"""
        You are helping fill out an annuity withdrawal form. Ask for information naturally, 
        one piece at a time. Keep responses concise and friendly.
        
        Fields needed: {', '.join(self.fields.keys())}
        
        If you have collected several fields (5+), offer to complete the form rather 
        than continuing to ask questions.
        """
        
        try:
            response = openai.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": system_prompt},
                    *self.conversation # Last 10 messages for context
                ],
                max_tokens=100,
                temperature=0.3
            )
            return response.choices[0].message.content.strip()
        except:
            return "Could you provide more information for the form?"

    def extract_data(self):
        """Extract structured data from the entire conversation"""
        extraction_prompt = f"""
        Extract form data from this conversation. Return only JSON with these exact fields:
        {json.dumps(list(self.fields.keys()), indent=2)}
        
        Conversation:
        {json.dumps(self.conversation, indent=2)}
        
        Rules:
        - Extract only information provided by the user
        - Use "None" for missing text fields
        - Use "10" for missing numbers  
        - Use "1234567894" for missing phone
        - Use "None@example.com" for missing email
        - Use "123-45-6789" for missing SSN
        - Use today's date: {datetime.now().strftime('%m/%d/%Y')} for signature_date
        - Format phone as (XXX) XXX-XXXX
        - Format SSN as XXX-XX-XXXX
        - Convert state names to 2-letter codes (texas->TX, california->CA, etc.)
        
        Return only valid JSON.
        """
        
        try:
            response = openai.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": "Extract data and return only JSON."},
                    {"role": "user", "content": extraction_prompt}
                ],
                max_tokens=800,
                temperature=0.1
            )
            
            content = response.choices[0].message.content.strip()
            # Clean up any markdown formatting
            if content.startswith('```json'):
                content = content[7:-3]
            elif content.startswith('```'):
                content = content[3:-3]
                
            return json.loads(content)
        except Exception as e:
            logger.info(f"Extraction error: {e}")
            return self._get_default_data()

    def _get_default_data(self):
        """Return default values for all fields"""
        return {
            'first_name': 'None',
            'last_name': 'None', 
            'contract_number': '10',
            'address': 'None',
            'city': 'None',
            'state': 'None',
            'zip': '10',
            'phone': '1234567894',
            'email': 'None@example.com',
            'ssn': '123-45-6789',
            'withdrawal_amount': '10',
            'routing_number': '123456789',
            'account_number': '1234567890',
            'transaction_type': 'One Time Withdrawal',
            'withdrawal_option': 'Specific amount',
            'financial_institution': 'None',
            'account_type': 'Checking',
            'federal_tax_withholding': 'No',
            'state_tax_percent': '0',
            'signature_full_name': 'None None',
            'signature_date': datetime.now().strftime('%m/%d/%Y')
        }

    def fill_pdf(self, input_pdf, output_pdf):
        """Fill PDF with extracted data"""
        try:
            import aspose.pdf as ap
            
            # Extract data from conversation
            data = self.extract_data()
            logger.info("Extracted data:")
            logger.info(json.dumps(data, indent=2))
            
            # Load PDF form
            form = ap.facades.Form(input_pdf)
            
            # Fill form fields
            filled_count = 0
            for key, value in data.items():
                if key in self.fields:
                    pdf_field = self.fields[key]
                    try:
                        form.fill_field(pdf_field, str(value))
                        filled_count += 1
                        logger.info(f"Filled {pdf_field}: {value}")
                    except Exception as e:
                        logger.info(f"Could not fill {pdf_field}: {e}")
            
            # Save filled PDF
            form.save(output_pdf)
            logger.info(f"\nSuccess! Filled {filled_count} fields and saved to {output_pdf}")
            return True
            
        except Exception as e:
            logger.info(f"PDF filling error: {e}")
            return False

def main():
    """Run the simplified form agent"""
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        logger.info("Please set OPENAI_API_KEY environment variable")
        return
    
    agent = SimpleFormAgent(api_key)
    
    logger.info("=== Annuity Withdrawal Form Assistant ===")
    logger.info("I'll help you fill out your form. Type your information naturally.")
    logger.info("Say 'done' or 'complete the form' when ready to generate the PDF.\n")
    
    logger.info("Agent: Hello! Let's start with your name. What's your first and last name?")
    
    while not agent.form_complete:
        try:
            user_input = input("\nYou: ").strip()
            
            if user_input.lower() in ['quit', 'exit']:
                logger.info("Goodbye!")
                break
                
            if not user_input:
                continue
                
            response = agent.chat(user_input)
            logger.info(f"Agent: {response}")
            
            if agent.form_complete:
                logger.info("\n=== Generating PDF ===")
                if os.path.exists("viewDocument.pdf"):
                    success = agent.fill_pdf("viewDocument.pdf", "filled_form.pdf")
                    if success:
                        logger.info("PDF generated successfully as 'filled_form.pdf'!")
                    else:
                        logger.info("Error generating PDF, but extracted data is available.")
                        logger.info("Extracted data:", json.dumps(agent.extract_data(), indent=2))
                else:
                    logger.info("Input PDF 'viewDocument.pdf' not found.")
                    logger.info("Here's the extracted data:")
                    logger.info(json.dumps(agent.extract_data(), indent=2))
                break
                
        except KeyboardInterrupt:
            logger.info("\nExiting...")
            break
        except Exception as e:
            logger.info(f"Error: {e}")

if __name__ == "__main__":
    main()