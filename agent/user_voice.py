#!/usr/bin/env python3
"""
Modern LiveKit Voice Agent Client
Connects to a LiveKit room and interacts with the voice agent using the current framework
"""

import asyncio
import logging
import os
import signal
import sys
from typing import Optional
from dotenv import load_dotenv

load_dotenv
from livekit import rtc
from livekit.api import AccessToken, VideoGrants

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class ModernVoiceAgentClient:
    def __init__(self, room_url: str, token: str):
        self.room_url = room_url
        self.token = token
        self.room: Optional[rtc.Room] = None
        self.is_connected = False
        self.audio_source: Optional[rtc.AudioSource] = None
        self.local_audio_track: Optional[rtc.LocalAudioTrack] = None
        
    async def connect_and_chat(self):
        """Connect to LiveKit room and start voice chat with modern agent"""
        try:
            # Create room instance
            self.room = rtc.Room()
            
            # Set up comprehensive event handlers
            self._setup_event_handlers()
            
            logger.info(f"Connecting to room: {self.room_url}")
            
            # Connect to the room
            await self.room.connect(self.room_url, self.token)
            self.is_connected = True
            
            logger.info("✅ Successfully connected to LiveKit room!")
            logger.info("🎤 Setting up microphone for voice input...")
            
            # Enable local microphone
            await self._setup_microphone()
            
            logger.info("🤖 Ready to interact with the form-filling voice agent!")
            logger.info("💬 You can now speak naturally. Try saying:")
            logger.info("   - 'Hello, I need help with a form'")
            logger.info("   - 'I want to fill out an annuity withdrawal form'")
            logger.info("   - Provide your name, address, and other details when asked")
            logger.info("   - Say 'complete the form' or 'I'm done' when ready to generate PDF")
            logger.info("⏹️  Press Ctrl+C to disconnect and exit.")
            
            # Keep the connection alive and handle events
            while self.is_connected:
                await asyncio.sleep(1)
                
        except Exception as e:
            logger.error(f"❌ Error connecting to room: {e}")
            import traceback
            logger.error(f"Traceback: {traceback.format_exc()}")
        finally:
            await self.disconnect()
    
    def _setup_event_handlers(self):
        """Setup all event handlers for room events"""
        self.room.on("connected", self._on_connected)
        self.room.on("disconnected", self._on_disconnected)
        self.room.on("participant_connected", self._on_participant_connected)
        self.room.on("participant_disconnected", self._on_participant_disconnected)
        self.room.on("track_published", self._on_track_published)
        self.room.on("track_unpublished", self._on_track_unpublished)
        self.room.on("track_subscribed", self._on_track_subscribed)
        self.room.on("track_unsubscribed", self._on_track_unsubscribed)
        self.room.on("data_received", self._on_data_received)
    
    async def _setup_microphone(self):
        """Setup microphone for voice input to the agent"""
        try:
            # Create audio source with optimal settings for voice
            self.audio_source = rtc.AudioSource(
                sample_rate=16000,  # Good for speech recognition
                num_channels=1      # Mono audio
            )
            
            # Create local audio track
            self.local_audio_track = rtc.LocalAudioTrack.create_audio_track(
                "microphone", 
                self.audio_source
            )
            
            # Publish the audio track with proper options
            options = rtc.TrackPublishOptions()
            options.source = rtc.TrackSource.SOURCE_MICROPHONE
            options.dtx = False  # Disable discontinuous transmission for better voice quality
            
            publication = await self.room.local_participant.publish_track(
                self.local_audio_track, 
                options
            )
            
            logger.info("🎤 Microphone enabled and audio track published")
            logger.info(f"📡 Audio track ID: {publication.sid}")
            
        except Exception as e:
            logger.error(f"❌ Error setting up microphone: {e}")
            raise
    
    # Event Handlers (must be synchronous)
    def _on_connected(self):
        logger.info("🔗 Connected to LiveKit room")
    
    def _on_disconnected(self, reason):
        logger.info(f"🔌 Disconnected from room. Reason: {reason}")
        self.is_connected = False
    
    def _on_participant_connected(self, participant: rtc.RemoteParticipant):
        logger.info(f"👋 Participant joined: {participant.identity}")
        if participant.identity.startswith("agent-"):
            logger.info("🤖 Voice agent has joined the room!")
    
    def _on_participant_disconnected(self, participant: rtc.RemoteParticipant):
        logger.info(f"👋 Participant left: {participant.identity}")
    
    def _on_track_published(self, publication: rtc.RemoteTrackPublication, participant: rtc.RemoteParticipant):
        logger.info(f"📤 Track published: {publication.sid} ({publication.kind}) by {participant.identity}")
        
        # If it's the agent publishing audio, it's ready to speak
        if publication.kind == rtc.TrackKind.KIND_AUDIO and participant.identity.startswith("agent-"):
            logger.info("🔊 Agent is ready to speak!")
    
    def _on_track_unpublished(self, publication: rtc.RemoteTrackPublication, participant: rtc.RemoteParticipant):
        logger.info(f"📤 Track unpublished: {publication.sid} by {participant.identity}")
    
    def _on_track_subscribed(self, track: rtc.Track, publication: rtc.RemoteTrackPublication, participant: rtc.RemoteParticipant):
        logger.info(f"📥 Subscribed to track: {publication.sid} ({track.kind}) from {participant.identity}")
        
        if track.kind == rtc.TrackKind.KIND_AUDIO:
            logger.info("🔊 Now receiving audio from the voice agent")
            # You would typically route this audio to speakers/output device
            # For now, we'll just log that we're receiving it
            
        elif track.kind == rtc.TrackKind.KIND_VIDEO:
            logger.info("📹 Video track received (if agent sends visual feedback)")
    
    def _on_track_unsubscribed(self, track: rtc.Track, publication: rtc.RemoteTrackPublication, participant: rtc.RemoteParticipant):
        logger.info(f"📥 Unsubscribed from track: {publication.sid} from {participant.identity}")
    
    def _on_data_received(self, data: rtc.DataPacket):
        """Handle data messages from the agent (like form status updates)"""
        # Use asyncio.create_task for async operations within sync callback
        asyncio.create_task(self._handle_data_async(data))
    
    async def _handle_data_async(self, data: rtc.DataPacket):
        """Async handler for data messages"""
        try:
            message = data.data.decode('utf-8')
            logger.info(f"📨 Data received from agent: {message}")
            
            # Parse potential JSON messages from the agent
            import json
            try:
                data_obj = json.loads(message)
                if data_obj.get("type") == "form_progress":
                    progress = data_obj.get("progress", {})
                    logger.info(f"📋 Form progress: {progress}")
                elif data_obj.get("type") == "form_complete":
                    logger.info("✅ Form has been completed and PDF generated!")
            except json.JSONDecodeError:
                # Not JSON, just a regular message
                pass
                
        except Exception as e:
            logger.error(f"❌ Error processing data message: {e}")
    
    async def send_message_to_agent(self, message: str):
        """Send a text message to the agent (optional feature)"""
        if self.room and self.is_connected:
            try:
                data = message.encode('utf-8')
                await self.room.local_participant.publish_data(data)
                logger.info(f"📤 Sent message to agent: {message}")
            except Exception as e:
                logger.error(f"❌ Error sending message: {e}")
    
    async def disconnect(self):
        """Gracefully disconnect from the room"""
        if self.room and self.is_connected:
            try:
                # Unpublish tracks before disconnecting
                if self.local_audio_track:
                    await self.room.local_participant.unpublish_track(self.local_audio_track.sid)
                
                await self.room.disconnect()
                self.is_connected = False
                logger.info("🔌 Disconnected from LiveKit room")
            except Exception as e:
                logger.error(f"❌ Error during disconnect: {e}")


def validate_environment():
    """Validate required environment variables"""
    required_vars = ["LIVEKIT_URL", "LIVEKIT_API_KEY", "LIVEKIT_API_SECRET"]
    missing_vars = [var for var in required_vars if not os.getenv(var)]
    
    if missing_vars:
        logger.error("❌ Missing required environment variables:")
        for var in missing_vars:
            logger.error(f"   - {var}")
        logger.error("\n💡 Please set these environment variables:")
        logger.error("   export LIVEKIT_URL='wss://your-livekit-server.com'")
        logger.error("   export LIVEKIT_API_KEY='your-api-key'")
        logger.error("   export LIVEKIT_API_SECRET='your-api-secret'")
        return False
    
    return True


def create_access_token(api_key: str, api_secret: str, room_name: str, participant_name: str) -> str:
    """Create JWT access token for room access"""
    token = AccessToken(api_key, api_secret)
    token.with_identity(participant_name)
    token.with_name(participant_name)
    token.with_grants(VideoGrants(
        room_join=True,
        room=room_name,
        can_publish=True,
        can_subscribe=True,
        can_publish_data=True,
    ))
    
    return token.to_jwt()


async def main():
    """Main function to run the modern voice agent client"""
    
    print("🚀 Starting Modern LiveKit Voice Agent Client")
    
    # Validate environment
    if not validate_environment():
        return
    
    # Configuration
    LIVEKIT_URL = os.getenv("LIVEKIT_URL")
    LIVEKIT_API_KEY = os.getenv("LIVEKIT_API_KEY")
    LIVEKIT_API_SECRET = os.getenv("LIVEKIT_API_SECRET")
    ROOM_NAME = os.getenv("ROOM_NAME", "form-filling-room")
    PARTICIPANT_NAME = os.getenv("PARTICIPANT_NAME", "client-user")
    
    try:
        # Generate access token
        access_token = create_access_token(
            LIVEKIT_API_KEY, 
            LIVEKIT_API_SECRET, 
            ROOM_NAME, 
            PARTICIPANT_NAME
        )
        
        logger.info(f"🎫 Generated access token for room: {ROOM_NAME}")
        logger.info(f"👤 Participant: {PARTICIPANT_NAME}")
        
        # Create and start the client
        client = ModernVoiceAgentClient(LIVEKIT_URL, access_token)
        
        # Set up graceful shutdown
        shutdown_event = asyncio.Event()
        
        def signal_handler(sig, frame):
            logger.info("⏹️  Received interrupt signal, shutting down gracefully...")
            shutdown_event.set()
        
        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)
        
        # Start the voice chat in a task
        chat_task = asyncio.create_task(client.connect_and_chat())
        
        # Wait for shutdown signal or chat completion
        done, pending = await asyncio.wait(
            [chat_task, asyncio.create_task(shutdown_event.wait())],
            return_when=asyncio.FIRST_COMPLETED
        )
        
        # Cancel any pending tasks
        for task in pending:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
        
    except KeyboardInterrupt:
        logger.info("⏹️  Client interrupted by user")
    except Exception as e:
        logger.error(f"❌ Error in main: {e}")
        import traceback
        logger.error(f"Traceback: {traceback.format_exc()}")


if __name__ == "__main__":
    # Check for required dependencies
    try:
        import livekit
        from livekit.api import AccessToken, VideoGrants
    except ImportError as e:
        print(f"❌ LiveKit SDK not found: {e}")
        print("💡 Install it with: pip install livekit livekit-api")
        sys.exit(1)
    
    try:
        import pyaudio
        print("🎤 PyAudio found - microphone and speaker support enabled")
    except ImportError:
        print("⚠️  PyAudio not found - install for audio support: pip install pyaudio")
        print("   On Windows: pip install pyaudio")
        print("   On macOS: brew install portaudio && pip install pyaudio")
        print("   On Linux: sudo apt-get install portaudio19-dev && pip install pyaudio")
    
    try:
        import numpy
        print("🔢 NumPy found - audio processing enabled")
    except ImportError:
        print("❌ NumPy not found - install with: pip install numpy")
        sys.exit(1)
    
    print("📦 LiveKit SDK loaded successfully")
    
    # Run the client
    asyncio.run(main())