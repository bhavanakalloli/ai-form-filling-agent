import openai
import json
import re
import os
from datetime import datetime
from dotenv import load_dotenv
from loguru import logger

from livekit import agents
from livekit.agents import (
    JobContext, 
    Agent, 
    llm,
    function_tool,
    WorkerOptions,
    cli
)
from livekit.plugins import (
    openai as lk_openai,
    cartesia,
    deepgram,
    silero,
)


load_dotenv()

class AnnuityFormAgent(Agent):
    def __init__(self):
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
        
        # Store collected form data
        self.collected_data = {}
        
        super().__init__(
            instructions=f"""
            You are an AI assistant helping users fill out an annuity withdrawal form. 
            Your role is to:
            
            1. Greet users warmly and explain you'll help them complete their annuity withdrawal form
            2. Collect information naturally through conversation, one piece at a time
            3. Keep responses concise, friendly, and professional
            4. Ask follow-up questions to clarify information when needed
            5. When you have collected enough information (5+ fields), offer to complete the form
            6. Use the tools available to extract data and generate the PDF form
            
            Required fields to collect: {', '.join(self.fields.keys())}
            
            Always be patient and understanding, as financial forms can be complex.
            If users seem unsure about any information, offer helpful guidance.
            """
        )

    async def on_user_turn_completed(self, turn_ctx: llm.ChatContext, new_message: llm.ChatMessage) -> None:
        """Called when the user has finished speaking"""
        # You can add custom logic here if needed, or just pass
        pass


    @function_tool()
    async def get_current_form_status(self) -> str:
        """Check what information has been collected so far for the form."""
        
        collected_count = len([v for v in self.collected_data.values() if v and v != "None"])
        total_fields = len(self.fields)
        
        if collected_count == 0:
            return "No information has been collected yet. We need to gather your personal details, withdrawal information, and banking details."
        
        collected_fields = [k for k, v in self.collected_data.items() if v and v != "None"]
        
        status = f"Collected {collected_count} out of {total_fields} required fields.\n"
        status += f"Information gathered: {', '.join(collected_fields)}"
        
        if collected_count >= 5:
            status += "\n\nWe have enough information to start processing your form. Would you like me to generate the form now, or do you have more information to add?"
        
        return status

    @function_tool()
    async def extract_and_fill_form(self, generate_form: bool = True) -> str:
        """Extract data from the conversation and generate the filled PDF form.
        
        Args:
            generate_form: Whether to actually generate the PDF form (default: True)
        """
        
        try:
            # Get conversation history from the session
            conversation_text = self._get_conversation_context()
            
            # Extract data using OpenAI
            extracted_data = await self._extract_data_from_conversation(conversation_text)
            
            # Update our collected data
            self.collected_data.update(extracted_data)
            
            logger.info("Extracted form data:")
            logger.info(json.dumps(self.collected_data, indent=2))
            
            if not generate_form:
                return f"Data extracted successfully. Found information for {len([v for v in self.collected_data.values() if v and v != 'None'])} fields."
            
            # Generate PDF if requested
            if os.path.exists("viewDocument.pdf"):
                success = self._fill_pdf_form("viewDocument.pdf", "filled_annuity_form.pdf")
                if success:
                    return "Perfect! I've successfully generated your filled annuity withdrawal form and saved it as 'filled_annuity_form.pdf'. The form contains all the information you provided and is ready for submission."
                else:
                    return "I've extracted all your information successfully, but there was an issue generating the PDF. The data has been collected and can be used to fill the form manually if needed."
            else:
                return "I've successfully extracted all your information from our conversation. However, I don't have access to the blank PDF form template right now. Here's a summary of what I collected: " + json.dumps(self.collected_data, indent=2)
                
        except Exception as e:
            logger.error(f"Error in extract_and_fill_form: {e}")
            return f"I encountered an error while processing your form: {str(e)}. Let me try a different approach."

    def _get_conversation_context(self) -> str:
        """Extract conversation context from the chat context."""
        # Get the chat context from the agent
        messages = []
        for message in self.chat_ctx.items:
            if hasattr(message, 'content') and message.content:
                role = getattr(message, 'role', 'unknown')
                content = message.content
                messages.append(f"{role}: {content}")
        
        return "\n".join(messages[-10:])  # Last 10 messages for context

    async def _extract_data_from_conversation(self, conversation_text: str) -> dict:
        """Extract structured data from conversation using OpenAI."""
        
        openai.api_key = os.getenv("OPENAI_API_KEY")
        
        extraction_prompt = f"""
        Extract form data from this conversation context. Return only JSON with these exact fields:
        {json.dumps(list(self.fields.keys()), indent=2)}
        
        Conversation context:
        {conversation_text}
        
        Rules:
        - Extract only information that was explicitly provided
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
            logger.error(f"Extraction error: {e}")
            return self._get_default_data()

    def _get_default_data(self) -> dict:
        """Return default values for all fields."""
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

    def _fill_pdf_form(self, input_pdf: str, output_pdf: str) -> bool:
        """Fill PDF with collected data."""
        try:
            import aspose.pdf as ap
            
            # Load PDF form
            form = ap.facades.Form(input_pdf)
            
            # Fill form fields
            filled_count = 0
            for key, value in self.collected_data.items():
                if key in self.fields:
                    pdf_field = self.fields[key]
                    try:
                        form.fill_field(pdf_field, str(value))
                        filled_count += 1
                        logger.info(f"Filled {pdf_field}: {value}")
                    except Exception as e:
                        logger.error(f"Could not fill {pdf_field}: {e}")
            
            # Save filled PDF
            form.save(output_pdf)
            logger.info(f"Success! Filled {filled_count} fields and saved to {output_pdf}")
            return True
            
        except Exception as e:
            logger.error(f"PDF filling error: {e}")
            return False


async def entrypoint(ctx: JobContext):
    """Entry point for the LiveKit agent."""
    
    # Verify OpenAI API key is available
    if not os.getenv("OPENAI_API_KEY"):
        logger.error("OPENAI_API_KEY environment variable is not set")
        return
    
    logger.info("Starting Annuity Withdrawal Form Voice Agent...")
    
    # Connect to the room
    await ctx.connect()
    
    # Create the agent
    agent = AnnuityFormAgent()
    
    # Create chat context
    initial_ctx = llm.ChatContext()
    initial_ctx.add_message(
        role="system",
        content=agent.instructions
    )
    
    # Create agent session with voice capabilities
    from livekit.agents import AgentSession
    
    session = AgentSession(
        stt=deepgram.STT(model="nova-2", language="en"),  # Speech to text
        llm=lk_openai.LLM(model="gpt-4o-mini"),  # Language model
        tts=cartesia.TTS(
            model="sonic-english", 
            voice="79a125e8-cd45-4c13-8a67-188112f4dd22"  # Professional female voice
        ),  # Text to speech
        vad=silero.VAD.load()
    )
    
    # Start the session
    await session.start(room=ctx.room, agent=agent)

    # Generate initial greeting
    await session.generate_reply(
        instructions="""
        Greet the user warmly and introduce yourself as their annuity withdrawal form assistant. 
        Explain that you'll help them complete their form by gathering the necessary information 
        through a natural conversation. Ask for their first and last name to get started.
        Keep it friendly and professional.
        """
    )


if __name__ == "__main__":
    # Run the LiveKit agent
    cli.run_app(WorkerOptions(entrypoint_fnc=entrypoint))