import logging
from dataclasses import dataclass, field
from typing import Optional
import os
import json
import sys

# Backward compatibility for Python < 3.9
try:
    from typing import Annotated
except ImportError:
    from typing_extensions import Annotated

# Add current directory to Python path to ensure imports work
current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.insert(0, current_dir)

import yaml
from dotenv import load_dotenv
from pydantic import Field

from livekit.agents import JobContext, WorkerOptions, cli
from livekit.agents.llm import function_tool
from livekit.agents.voice import Agent, AgentSession, RunContext
from livekit.agents.voice.room_io import RoomInputOptions
from livekit.plugins import cartesia, deepgram, openai, silero

# Import our custom conversational form agent
from models.agent import ConversationalFormAgent

# This example demonstrates a conversational form-filling agent using LiveKit
# The agent guides users through filling out a Nationwide annuity withdrawal form
# by conducting natural conversations and extracting relevant information.


logger = logging.getLogger("form-filling-agent")
logger.setLevel(logging.INFO)

load_dotenv()

# Voice configuration for the form agent
# Using Cartesia TTS with API key loaded from .env file
tts_voice = "alloy"  # OpenAI voice options: alloy, echo, fable, onyx, nova, shimmer


@dataclass
class FormUserData:
    """User data structure for form filling session"""

    form_agent: Optional[ConversationalFormAgent] = None
    conversation_active: bool = True
    form_complete: bool = False
    extracted_data: dict = field(default_factory=dict)

    def summarize(self) -> str:
        """Summarize current form progress"""
        if not self.form_agent:
            return "Form agent not initialized"

        progress = len(self.form_agent.extracted_data)
        total = len(self.form_agent.required_fields)
        completion_rate = (progress / total * 100) if total > 0 else 0

        summary = {
            "form_progress": f"{progress}/{total} fields ({completion_rate:.1f}%)",
            "form_complete": self.form_agent.form_complete,
            "has_minimum_required": self.form_agent.has_minimum_required_fields(),
            "extracted_data": self.form_agent.extracted_data,
        }

        return yaml.dump(summary)


RunContext_T = RunContext[FormUserData]


# Form-specific function tools


@function_tool()
async def get_form_progress(context: RunContext_T) -> str:
    """Get current form completion progress"""
    userdata = context.userdata
    if not userdata.form_agent:
        return "Form agent not initialized"

    return userdata.form_agent.get_completion_summary()


@function_tool()
async def generate_filled_pdf(context: RunContext_T) -> str:
    """Generate the filled PDF form if minimum requirements are met"""
    userdata = context.userdata
    if not userdata.form_agent:
        return "Form agent not initialized"

    logger.info("PDF generation requested")
    logger.info(f"Current extracted data: {userdata.form_agent.extracted_data}")
    logger.info(f"Form complete status: {userdata.form_agent.form_complete}")

    if not userdata.form_agent.has_minimum_required_fields():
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
            if field not in userdata.form_agent.extracted_data:
                missing_essential.append(field.replace("_", " ").title())

        logger.warning(f"Missing essential fields: {missing_essential}")
        return f"I still need some essential information before generating the PDF: {', '.join(missing_essential)}. Could you provide these details?"

    # Mark form as complete and attempt PDF generation
    userdata.form_agent.form_complete = True
    userdata.form_complete = True

    logger.info("Attempting PDF generation...")

    # Try to generate PDF
    if os.path.exists("viewDocument.pdf"):
        logger.info("Found viewDocument.pdf, attempting to fill it")
        try:
            success = userdata.form_agent.fill_pdf_with_extracted_data(
                "viewDocument.pdf", "livekit_filled.pdf"
            )
            if success:
                logger.info("PDF generation successful")
                # Generate JSON for potential LLM chain processing
                llm_data = userdata.form_agent.generate_json_for_llm()

                return f"Perfect! I've successfully generated your filled PDF form as 'livekit_filled.pdf'. The form contains {len(userdata.form_agent.extracted_data)} fields filled from our conversation. Your annuity withdrawal form is now ready for submission to Nationwide."
            else:
                logger.error("PDF generation failed")
                return "I encountered an error while generating the PDF. However, I have all your information and can provide it in another format if needed."
        except Exception as e:
            logger.error(f"Exception during PDF generation: {e}")
            return f"I encountered an error while generating the PDF: {str(e)}. However, I have all your information and can provide it in another format if needed."
    else:
        logger.warning("viewDocument.pdf not found")
        return "I have all your information ready, but I don't have access to the blank form template. I can provide you with a summary of all the information collected."


class FormFillingAgent(Agent):
    """Main form filling agent for annuity withdrawal forms"""

    def __init__(self) -> None:
        super().__init__(
            instructions=(
                "You are a professional form-filling assistant for Nationwide New Heights Select Fixed Indexed Annuity Withdrawal Forms. "
                "Your role is to conduct natural, friendly conversations to collect the required information step by step. "
                "Ask one question at a time, confirm information with users, and guide them through the process. "
                "You have access to form progress tracking and PDF generation tools. "
                "Be patient, helpful, and ensure users understand each step. "
                "When users provide information, immediately process it and ask for the next required field. "
                "Use the generate_filled_pdf tool when users request to complete the form or when you have collected sufficient information."
            ),
            llm=openai.LLM(parallel_tool_calls=False),
            tts=cartesia.TTS(
                voice="79a125e8-cd45-4c13-8a67-188112f4dd22",
                api_key=os.getenv("CARTESIA_API_KEY"),
            ),  # Professional female voice with API key from .env
            tools=[get_form_progress, generate_filled_pdf],
        )

    async def on_enter(self) -> None:
        """Called when agent becomes active"""
        logger.info("Form filling agent activated")

        userdata: FormUserData = self.session.userdata

        # Initialize the conversational form agent if not already done
        if not userdata.form_agent:
            api_key = os.getenv("OPENAI_API_KEY")
            if api_key:
                try:
                    userdata.form_agent = ConversationalFormAgent(api_key)
                    logger.info("ConversationalFormAgent initialized successfully")

                    # Test if assistant is available
                    if (
                        hasattr(userdata.form_agent, "assistant")
                        and userdata.form_agent.assistant
                    ):
                        logger.info("Assistant module loaded successfully")
                    else:
                        logger.warning("Assistant module not available, using fallback")

                except Exception as e:
                    logger.error(f"Error initializing ConversationalFormAgent: {e}")
                    import traceback

                    logger.error(f"Traceback: {traceback.format_exc()}")
            else:
                logger.error("OPENAI_API_KEY not found")

        # Start the conversation
        if userdata.form_agent and userdata.conversation_active:
            opening_message = userdata.form_agent.start_conversation()
            await self.session.say(opening_message)

    async def on_user_speech_committed(self, message):
        """Handle user speech input"""
        userdata: FormUserData = self.session.userdata

        if not userdata.form_agent:
            await self.session.say(
                "I'm sorry, there seems to be a technical issue. Please try again."
            )
            return

        # Process user input through our conversational agent
        try:
            user_input = message.content
            logger.info(f"User input: {user_input}")

            # Get response from our form agent
            response = userdata.form_agent.chat_with_user(user_input)
            logger.info(f"Agent response: {response}")

            # Update userdata with latest extraction
            userdata.extracted_data = userdata.form_agent.extracted_data.copy()
            userdata.form_complete = userdata.form_agent.form_complete

            logger.info(f"Form complete status: {userdata.form_complete}")
            logger.info(f"Extracted data count: {len(userdata.extracted_data)}")

            # Check if form is complete
            if userdata.form_agent.form_complete:
                logger.info("Form marked as complete - triggering PDF generation")
                # The response should indicate completion, and PDF generation will be handled by tools
                await self.session.say(response)

                # Automatically trigger PDF generation
                try:
                    # Create a mock RunContext for the function call
                    class MockRunContext:
                        def __init__(self, userdata, session):
                            self.userdata = userdata
                            self.session = session

                    mock_context = MockRunContext(userdata, self.session)
                    pdf_result = await generate_filled_pdf(mock_context)
                    logger.info(f"PDF generation result: {pdf_result}")
                    await self.session.say(pdf_result)
                except Exception as pdf_error:
                    logger.error(f"Error in PDF generation: {pdf_error}")
                    await self.session.say(
                        "I encountered an issue generating the PDF, but I have all your information saved."
                    )
            else:
                # Continue conversation
                await self.session.say(response)

                # Optionally provide progress updates periodically
                progress = len(userdata.form_agent.extracted_data)
                total = len(userdata.form_agent.required_fields)
                if progress > 0 and progress % 5 == 0:  # Every 5 fields
                    progress_msg = f"Great progress! We've collected {progress} out of {total} required fields."
                    await self.session.say(progress_msg)

        except Exception as e:
            logger.error(f"Error processing user input: {e}")
            import traceback

            logger.error(f"Traceback: {traceback.format_exc()}")
            await self.session.say(
                "I apologize, but I encountered an error processing your response. Could you please repeat that?"
            )


async def entrypoint(ctx: JobContext):
    """Main entrypoint for the LiveKit agent"""
    logger.info("Starting form filling agent session")

    # Initialize user data
    userdata = FormUserData()

    # Create agent session
    session = AgentSession[FormUserData](
        userdata=userdata,
        stt=deepgram.STT(),
        llm=openai.LLM(),
        vad=silero.VAD.load(),
        max_tool_steps=5,
    )

    # Create and start the form filling agent
    form_agent = FormFillingAgent()

    await session.start(
        agent=form_agent,
        room=ctx.room,
        room_input_options=RoomInputOptions(
            # noise_cancellation=noise_cancellation.BVC(),
        ),
    )

    logger.info("Form filling session started")


if __name__ == "__main__":
    cli.run_app(WorkerOptions(entrypoint_fnc=entrypoint))
