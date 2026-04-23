# AI Form Filling WebRTC Agent

![Python](https://img.shields.io/badge/Python-Backend-blue)
![React](https://img.shields.io/badge/Frontend-React-61dafb)
![WebRTC](https://img.shields.io/badge/Realtime-WebRTC-orange)
![OpenAI](https://img.shields.io/badge/AI-Agent-green)

An AI-powered voice-enabled form filling assistant that automates data entry through conversational interaction, reducing manual effort and improving efficiency.

---

## Overview

This project uses autonomous agents and WebRTC-based voice interaction to collect user information verbally and intelligently populate forms.

The system aims to reduce form filling time by nearly 60% through AI-driven automation.

---

## Features

- Voice-based form completion  
- AI conversational data collection  
- WebRTC real-time interaction  
- Automated field extraction  
- React frontend + Python backend  
- LiveKit powered communication  
- Multi-service AI integration

---

## Tech Stack

- Python  
- React  
- WebRTC  
- OpenAI  
- LiveKit  
- Deepgram  
- Cartesia

---

## Project Structure

```bash
.
├── agent/                  # Backend AI agent
├── agent-starter-react/    # Frontend interface
└── README.md
```

---

## Setup

### Backend

```bash
cd agent
pip install -r requirements.txt
python client.py dev
```

---

### Frontend

```bash
cd agent-starter-react
npm install
npm run dev
```

---

## Environment Variables

Backend requires:

```env
DEEPGRAM_API_KEY=
CARTESIA_API_KEY=
OPENAI_API_KEY=
LIVEKIT_URL=
LIVEKIT_API_KEY=
LIVEKIT_API_SECRET=
```

Frontend requires:

```env
LIVEKIT_URL=
LIVEKIT_API_KEY=
LIVEKIT_API_SECRET=
```

---

## Demo Preview

_Add screenshots or demo GIF here._

---

## Use Cases

- Intelligent form automation  
- Voice-first assistants  
- Customer onboarding automation  
- AI-powered workflow acceleration

---

## Customization & Enhancements

- Repository curation and documentation improvements  
- Planned enhancements for advanced form automation workflows

---

## Future Improvements

- Multi-form support  
- Browser automation integration  
- Agent memory for repeated users  
- Enterprise workflow integrations

---

## Credits

Original project created by Akash Gupta.  
Adapted, documented, and enhanced by Bhavana Kalloli.
