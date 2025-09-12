import logging
import os
from dotenv import load_dotenv
from livekit.agents import JobContext, WorkerOptions, cli
from livekit.agents.voice import Agent, AgentSession
from livekit.plugins import cartesia, deepgram, openai, silero
from loguru import logger
# Import the simple form agent we just created
from agent import SimpleFormAgent

load_dotenv()


class VoiceFormAgent(Agent):
    def __init__(self):
        super().__init__(
            instructions="""
            You are helping users fill out an annuity withdrawal form through natural conversation.
            Ask for information naturally, one field at a time. Essential fields:
            
            """,
            llm=openai.LLM(),
            tts=cartesia.TTS(
                voice="79a125e8-cd45-4c13-8a67-188112f4dd22",
                api_key=os.getenv("CARTESIA_API_KEY")
            )
        )
        
        # Initialize our simple form agent
        api_key = os.getenv("OPENAI_API_KEY")
        self.form_agent = SimpleFormAgent(api_key) if api_key else None
        self.conversation_ended = False

    async def on_enter(self):
        """Start the conversation"""
        if not self.form_agent:
            await self.session.say("Sorry, I'm having technical difficulties. Please try again later.")
            return
            
        logger.info("Voice form agent started")
        await self.session.say(
            "Hello! I'll help you fill out your annuity withdrawal form. "
            "Just tell me your information naturally. "
            "let's go"
        )

    async def on_user_speech_committed(self, message):
        """Handle user input"""
        if self.conversation_ended or not self.form_agent:
            return

        try:
            user_input = message.content
            logger.info(f"User: {user_input}")
            logger.success("Entered user input successfully")
            # Get response from form agent
            response = self.form_agent.chat(user_input)
            logger.info(f"Agent response: {response}")
            
            # Check if form is marked as complete
            if self.form_agent.form_complete:
                logger.info("Form marked complete, ending conversation")
                self.conversation_ended = True
                logger.success("Form marked complete, generating PDF")
                await self.session.say("Perfect! Generating your PDF now.")
                
                # Generate PDF
                pdf_result = await self._generate_pdf()
                await self.session.say(pdf_result)
                
                # End the session properly
                await self.session.say("Your form is complete! Goodbye!")
                await self.session.end()
                return
            
            # Continue conversation
            await self.session.say(response)
            
        except Exception as e:
            logger.error(f"Error: {e}")
            await self.session.say("Sorry, could you repeat that?")

    async def _generate_pdf(self):
        """Generate PDF and return result message"""
        logger.info("=== STARTING PDF GENERATION ===")
        try:
            # Extract all data first
            data = self.form_agent.extract_data()
            logger.info(f"FINAL EXTRACTED DATA: {data}")
            
            if os.path.exists("viewDocument.pdf"):
                logger.info("PDF template found, attempting to fill...")
                success = self.form_agent.fill_pdf("viewDocument.pdf", "voice_filled_form.pdf")
                logger.info(f"PDF fill result: {success}")
                if success:
                    return "Success! Your filled form has been saved as voice filled form PDF."
                else:
                    return "I collected all your information but had trouble generating the PDF."
            else:
                logger.info("PDF template NOT found at viewDocument.pdf")
                return "I have all your information ready, but the PDF template wasn't found."
                
        except Exception as e:
            logger.error(f"PDF generation error: {e}")
            return "I collected your information but encountered an error generating the PDF."

async def entrypoint(ctx: JobContext):
    """Main entry point"""
    logger.info("Starting voice form session")
    
    # Create session
    session = AgentSession(
        stt=deepgram.STT(),
        llm=openai.LLM(), 
        vad=silero.VAD.load()
    )
    
    # Start the voice agent
    agent = VoiceFormAgent()
    
    await session.start(
        agent=agent,
        room=ctx.room
    )

if __name__ == "__main__":
    cli.run_app(WorkerOptions(entrypoint_fnc=entrypoint))