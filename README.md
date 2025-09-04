
# Restaurant Receptionist WebRTC Agent

A WebRTC-based restaurant receptionist system using Livekit, featuring AI-powered voice interactions.

## Project Structure

```
├── agent/          # Backend server code
├── agent-starter/  # Frontend web interface
└── README.md
```

## Prerequisites

- Python 3.8+
- Node.js 16+
- npm

## Environment Variables

### Backend (agent folder)

Create a `.env` file in the `agent` folder with the following variables:

```env
DEEPGRAM_API_KEY=your_deepgram_api_key
CARTESIA_API_KEY=your_cartesia_api_key
OPENAI_API_KEY=your_openai_api_key
LIVEKIT_URL=your_livekit_server_url
LIVEKIT_API_KEY=your_livekit_api_key
LIVEKIT_API_SECRET=your_livekit_api_secret
```

### Frontend (agent-starter folder)

Create a `.env` file in the `agent-starter-react` folder with:

```env
LIVEKIT_URL=your_livekit_server_url
LIVEKIT_API_KEY=your_livekit_api_key
LIVEKIT_API_SECRET=your_livekit_api_secret
```

## Installation and Setup

### Backend Setup

1. Navigate to the agent folder:
    ```bash
    cd agent
    ```

2. Install Python dependencies:
    ```bash
    pip install -r requirements.txt
    ```

3. Start the backend server:
    ```bash
    python client.py dev
    ```

### Frontend Setup

1. Navigate to the agent-starter folder:
    ```bash
    cd agent-starter
    ```

2. Install Node.js dependencies:
    ```bash
    npm i
    ```

3. Start the development server:
    ```bash
    npm run dev
    ```

## Running the Application

1. Start the backend server first from the `agent` folder
2. Start the frontend development server from the `agent-starter` folder
3. Access the web interface through your browser

## API Keys Required

- **Deepgram**: Speech-to-text processing
- **Cartesia**: Text-to-speech synthesis
- **OpenAI**: AI conversation handling
- **Livekit**: WebRTC infrastructure
