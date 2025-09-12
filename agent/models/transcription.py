#!/usr/bin/env python3
"""
Real-time microphone transcription using Deepgram API
Requires: pip install deepgram-sdk pyaudio
"""
import os
from dotenv import load_dotenv
import asyncio
import json
import sys
import signal
from typing import Dict, Any
import pyaudio
from deepgram import (
    DeepgramClient,
    DeepgramClientOptions,
    LiveTranscriptionEvents,
    LiveOptions,
)

load_dotenv()  # Load environment variables from .env file

# Also try to load from parent directory in case .env is there
parent_env = os.path.join(os.path.dirname(__file__), "..", ".env")
if os.path.exists(parent_env):
    load_dotenv(parent_env)


class RealTimeTranscriber:
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.deepgram = DeepgramClient(api_key)

        # Audio configuration - Optimized for real-time performance
        self.RATE = 16000
        self.CHUNK = 1024  # Smaller chunks for lower latency
        self.CHANNELS = 1
        self.FORMAT = pyaudio.paInt16

        # PyAudio setup
        self.audio = pyaudio.PyAudio()
        self.stream = None
        self.dg_connection = None
        self.is_running = False

    def setup_audio_stream(self):
        """Initialize the audio stream for microphone input"""
        try:
            self.stream = self.audio.open(
                format=self.FORMAT,
                channels=self.CHANNELS,
                rate=self.RATE,
                input=True,
                frames_per_buffer=self.CHUNK,
                input_device_index=None,  # Use default microphone
                stream_callback=None,
            )
            print("Microphone initialized successfully")
        except Exception as e:
            print(f"Error setting up microphone: {e}")
            sys.exit(1)

    async def on_message(self, *args, **kwargs):
        """Handle incoming transcription messages"""
        result = kwargs.get("result")
        if result:
            sentence = result.channel.alternatives[0].transcript
            if sentence.strip():  # Only display non-empty transcripts
                # Check if this is a final transcript
                if result.is_final:
                    print(f"\n[FINAL] {sentence}")
                else:
                    # Clear the line and print interim result
                    print(f"\r[LIVE] {sentence}", end="", flush=True)

    async def on_metadata(self, *args, **kwargs):
        """Handle metadata from Deepgram"""
        # Skip metadata for speed - uncomment if needed
        pass

    async def on_speech_started(self, *args, **kwargs):
        """Handle speech started event"""
        # Skip for speed - uncomment if needed
        pass

    async def on_utterance_end(self, *args, **kwargs):
        """Handle end of utterance"""
        # Skip for speed - uncomment if needed
        pass

    async def on_error(self, *args, **kwargs):
        """Handle errors"""
        error = kwargs.get("error")
        print(f"Error occurred: {error}")

    async def on_warning(self, *args, **kwargs):
        """Handle warnings"""
        warning = kwargs.get("warning")
        print(f"Warning: {warning}")

    async def on_unhandled(self, *args, **kwargs):
        """Handle unhandled events"""
        print(f"Unhandled event: {args}, {kwargs}")

    async def start_transcription(self):
        """Start the real-time transcription"""
        try:
            # Configure Deepgram options - Simplified for compatibility
            options = LiveOptions(
                model="nova-2-general",
                language="en-US",
                encoding="linear16",
                channels=self.CHANNELS,
                sample_rate=self.RATE,
                interim_results=True,
            )

            print("Creating Deepgram connection...")

            # Create the connection with proper error handling
            try:
                self.dg_connection = self.deepgram.listen.asyncwebsocket.v("1")
            except Exception as e:
                print(f"Failed to create Deepgram client: {e}")
                return

            # Register event handlers
            self.dg_connection.on(LiveTranscriptionEvents.Transcript, self.on_message)
            self.dg_connection.on(LiveTranscriptionEvents.Error, self.on_error)
            self.dg_connection.on(LiveTranscriptionEvents.Warning, self.on_warning)

            print("Starting Deepgram connection...")

            # Start the connection with detailed error handling
            try:
                if not await self.dg_connection.start(options):
                    print("Failed to connect to Deepgram - start() returned False")
                    return
            except Exception as e:
                print(f"Error starting Deepgram connection: {e}")
                print("This might be due to:")
                print("1. Invalid API key")
                print("2. Network connectivity issues")
                print("3. Deepgram service temporarily unavailable")
                return

            print("Connected to Deepgram! Starting transcription...")
            print("Start speaking! Press Ctrl+C to stop.\n")

            # Setup audio stream
            self.setup_audio_stream()
            self.is_running = True

            # Start streaming audio - Optimized for real-time
            while self.is_running:
                try:
                    data = self.stream.read(self.CHUNK, exception_on_overflow=False)
                    await self.dg_connection.send(data)
                    # No artificial delay for maximum speed
                except Exception as e:
                    print(f"Error sending audio data: {e}")
                    break

        except Exception as e:
            print(f"Error in transcription: {e}")
        finally:
            await self.cleanup()

    async def cleanup(self):
        """Clean up resources"""
        print("\nCleaning up...")

        self.is_running = False

        # Close audio stream
        if self.stream:
            self.stream.stop_stream()
            self.stream.close()

        # Terminate PyAudio
        if self.audio:
            self.audio.terminate()

        # Close Deepgram connection
        if self.dg_connection:
            await self.dg_connection.finish()

        print("Cleanup complete")

    def signal_handler(self, sig, frame):
        """Handle Ctrl+C gracefully"""
        print("\nStopping transcription...")
        self.is_running = False


async def main():
    """Main function"""
    print("Deepgram Real-time Transcription")
    print("=" * 40)

    # Debug: Check if .env file exists and is being loaded
    env_path = os.path.join(os.getcwd(), ".env")
    print(f"Looking for .env file at: {env_path}")
    print(f".env file exists: {os.path.exists(env_path)}")

    # Get API key
    api_key = os.getenv("DEEPGRAM_API_KEY")
    print(f"API key loaded: {'Yes' if api_key else 'No'}")
    if api_key:
        print(f"API key length: {len(api_key)} characters")
        print(f"API key starts with: {api_key[:10]}...")

        # Validate API key format
        if len(api_key) != 40:
            print("Warning: Deepgram API keys should be 40 characters long")
        if not api_key.replace("-", "").replace("_", "").isalnum():
            print("Warning: API key contains unexpected characters")

    if not api_key:
        print("API key is required!")
        print(
            "Please check your .env file or set the DEEPGRAM_API_KEY environment variable"
        )
        sys.exit(1)

    # Create transcriber instance
    transcriber = RealTimeTranscriber(api_key)

    # Setup signal handler for graceful shutdown
    signal.signal(signal.SIGINT, transcriber.signal_handler)

    try:
        await transcriber.start_transcription()
    except KeyboardInterrupt:
        print("\nTranscription stopped by user")
    except Exception as e:
        print(f"Unexpected error: {e}")


if __name__ == "__main__":
    # Check if running in an environment that supports asyncio
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nGoodbye!")
    except Exception as e:
        print(f"Failed to start: {e}")
        print("\nMake sure you have installed the required packages:")
        print("pip install deepgram-sdk pyaudio")
        sys.exit(1)
