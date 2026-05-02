# AI Form Filling Agent — Voice-Enabled Autonomous Workflow

![Python](https://img.shields.io/badge/Python-Backend-blue)
![React](https://img.shields.io/badge/Frontend-React-61dafb)
![WebRTC](https://img.shields.io/badge/Realtime-WebRTC-orange)
![OpenAI](https://img.shields.io/badge/AI-Agent-green)

An AI-powered voice-enabled form filling assistant that automates data entry through conversational interaction — reducing manual form-filling time by approximately 60%.

---

## My Contributions

This project was built on top of a base scaffolding. Everything listed below was designed, implemented, and documented by me:

- **Voice-to-form pipeline** — wired the full flow from WebRTC voice input → Deepgram speech-to-text → OpenAI agent reasoning → automated form field population, end-to-end
- **Context-limit handling** — implemented explicit session management to detect and handle LLM context window limits mid-conversation, preventing silent degradation on longer form sessions
- **Agent decision loop** — structured the autonomous agent loop so it tracks which fields are filled, which are pending, and asks targeted follow-up questions rather than re-asking completed fields
- **LiveKit integration** — configured real-time audio transport using LiveKit for low-latency voice communication between the browser and backend agent
- **Multi-service orchestration** — integrated Deepgram (STT), Cartesia (TTS), OpenAI (reasoning), and LiveKit (transport) into a cohesive agent pipeline
- **Documentation** — wrote end-to-end setup documentation so other developers can run and extend the system without hand-holding (see Setup below)
- **Environment configuration** — structured `.env` requirements clearly across both backend and frontend so the project is reproducible

---

## How It Works

```
User speaks into browser
    └── WebRTC (LiveKit) captures audio
            └── Deepgram transcribes speech to text
                    └── OpenAI agent reasons about form state
                            └── Agent asks next question or fills field
                                    └── Cartesia synthesises voice response
```

The agent maintains awareness of the full form structure and converses naturally until all fields are collected — no manual typing required.

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Voice transport | LiveKit + WebRTC |
| Speech-to-text | Deepgram |
| Text-to-speech | Cartesia |
| Agent reasoning | OpenAI API |
| Frontend | React + TypeScript |
| Backend | Python |

---

## Project Structure

```
.
├── agent/                    # Python backend agent
│   ├── client.py             # Agent entry point
│   └── requirements.txt
└── agent-starter-react/      # React frontend
    └── src/
```

---

## Setup

### Backend

```bash
cd agent
pip install -r requirements.txt
```

Create a `.env` file:

```
DEEPGRAM_API_KEY=your_key
CARTESIA_API_KEY=your_key
OPENAI_API_KEY=your_key
LIVEKIT_URL=your_url
LIVEKIT_API_KEY=your_key
LIVEKIT_API_SECRET=your_secret
```

Run:
```bash
python client.py dev
```

### Frontend

```bash
cd agent-starter-react
npm install
```

Create a `.env` file:
```
LIVEKIT_URL=your_url
LIVEKIT_API_KEY=your_key
LIVEKIT_API_SECRET=your_secret
```

Run:
```bash
npm run dev
```

---

## Key Design Decisions

**Why context-limit handling matters here:** Form filling sessions can run long if a form has many fields. Without explicit handling, the LLM silently loses earlier context — causing it to re-ask questions the user already answered. The agent tracks filled fields in state independently of the LLM context window to prevent this.

**Why LiveKit over raw WebRTC:** Raw WebRTC requires significant server-side infrastructure for NAT traversal and signalling. LiveKit abstracts this cleanly and provides a reliable low-latency channel, keeping the project focused on agent logic rather than transport plumbing.
