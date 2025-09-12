import asyncio
import logging
from livekit.agents import JobContext, WorkerOptions, cli
from livekit.agents.voice import Agent, AgentSession
from livekit.plugins import cartesia, deepgram, openai, silero
from dotenv import load_dotenv
import os

load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("test-agent")

vad = silero.VAD.load(
    activation_threshold=0.6,     # raise from 0.5 → less sensitive to noise
    min_speech_duration=0.1,      # require at least 100ms of speech
    min_silence_duration=0.6,     # require longer silence to cut off
    prefix_padding_duration=0.5,  # keep a little pre-speech padding
    max_buffered_speech=60.0,
    sample_rate=16000,
    force_cpu=True,
)


class SimpleTestAgent(Agent):
    def __init__(self):
        super().__init__(
            instructions="You are a test agent. Always respond with 'I heard you say: [what the user said]'",
            llm=openai.LLM(),
            tts=cartesia.TTS(
                voice="79a125e8-cd45-4c13-8a67-188112f4dd22",
                api_key=os.getenv("CARTESIA_API_KEY"),
            ),
        )

    async def on_enter(self):
        logger.info("Test agent entered")
        await self.session.say("Hello! I'm a test agent. Say something to me!")

    async def on_user_speech_committed(self, message):
        logger.info(f"User said: {message.content}")
        response = f"I heard you say: {message.content}"
        logger.info(f"Responding with: {response}")
        await self.session.say(response)

async def entrypoint(ctx: JobContext):
    session = AgentSession(
        stt=deepgram.STT(),
        llm=openai.LLM(),
        vad=vad,
    )
    
    agent = SimpleTestAgent()
    await session.start(agent=agent, room=ctx.room)

if __name__ == "__main__":
    cli.run_app(WorkerOptions(entrypoint_fnc=entrypoint))