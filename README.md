# Ava AI Assistant — Professional Conversational Agent
### https://ava-ai-assistant-eight.vercel.app
## 🧭 Overview
- AI copilot that represents Florian professionally to recruiters and collaborators.
- Combines curated resume context, retrieval-augmented prompts, and a modern chat UI.
- Ships as a single Vercel project: static Vite frontend + FastAPI-powered Python functions under `/api`.

## ✨ Key Features
- **Context-aware replies** – Local BM25-style chunk retrieval keeps answers grounded in Florian's experience without extra embedding latency.
- **Measured retrieval quality** – Ten automated tests and a deterministic, API-free 19-case benchmark check recruiter questions against labeled context targets and gate CI on hit@3 and mean reciprocal rank.
- **Modern chat interface** – Responsive React UI with auto-scroll, typing indicators, and avatar branding.
- **Conversation continuity** – Frontend sends bounded chat history so answers remain consistent across turns.
- **Configurable OpenAI access** – Environment variables control model, API keys, CORS origins, and cache behavior.
- **Production-friendly** – Dockerfile, Procfile, and requirements lock in reproducible deployments.

## 🧰 Tech Stack
- **Environment**
  - Node.js 20+, Python 3.11+, npm, uvicorn
- **Frameworks**
  - Frontend: React + Vite, Tailwind-esque utility styling
  - Backend: FastAPI, Pydantic, Starlette
- **Libraries**
  - Frontend: Fetch API
  - Backend: OpenAI Python SDK, python-dotenv for secrets
- **Services**
  - OpenAI Chat Completions API (model default `gpt-4o-mini`, env override supported)
  - Hosting: Vercel (frontend + backend on one domain)

## 🧩 Architecture Overview
- **Retrieval Layer** – `context_index.py` builds a local context index from `context.json` and ranks relevant chunks in-memory.
- **Prompt Orchestration** – `main.py` assembles system persona, retrieved context snippets, bounded history, and user question.
- **API Layer** – FastAPI exposes `/api`, `/api/healthz`, `/api/readyz`, and `/api/ask` with strict request validation and response caching.
- **Frontend Client** – `frontend/src/App.jsx` manages local chat state, optimistic UI updates, and asynchronous responses.

## ⚙️ Setup & Installation
```bash
# Backend
cd backend
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env

# Frontend
cd ../frontend
npm ci
```

## 🔐 Configuration
Create `.env` files at both roots:

**backend/.env**
```bash
OPENAI_API_KEY=sk-...
OPENAI_MODEL=gpt-4o-mini     # optional override
FRONTEND_URL=http://localhost:5173
FRONTEND_URLS=https://your-frontend.example.com
MAX_CONTEXT_CHUNKS=4
MAX_HISTORY_MESSAGES=8
RESPONSE_CACHE_TTL_SECONDS=600
RESPONSE_CACHE_MAX_ITEMS=256
OPENAI_TIMEOUT_SECONDS=45
```

**frontend/.env**
```bash
# Leave VITE_API_URL blank in production when using same-domain Vercel deployment.
# Local dev uses /api proxy to backend:
VITE_BACKEND_URL=http://localhost:8000
```

## ✅ Quality checks

```bash
# Retrieval unit tests
python -m unittest discover -s tests -v

# Offline benchmark (no API key or network call required)
python scripts/evaluate_retrieval.py --require-hit-at-3 1.0 --require-mrr 0.85

# Frontend lint and production build
npm ci --prefix frontend
npm run lint --prefix frontend
npm run build --prefix frontend
```

GitHub Actions runs the same checks for every pull request and push to `main`.

### Retrieval evaluation

The benchmark in `tests/retrieval_cases.json` covers education, work authorization, availability, AI-evaluation experience, operational scale, leadership, project adoption and reliability, security, recruiter contact, and resume access. `scripts/evaluate_retrieval.py` reports hit@1, hit@3, and mean reciprocal rank, prints every case's first relevant rank, and exits non-zero when the quality bar is missed. The current 19-case labeled baseline is 89.5% hit@1, 100% hit@3, and 0.947 mean reciprocal rank. This is a focused regression suite—not a claim of general semantic-search quality—and it evaluates only the local retrieval layer, so it is deterministic and does not require an OpenAI API key.

## 📁 Folder Structure
```
Ava-AI-Assistant/
├── api/               # Vercel Python function entrypoints
│   ├── index.py
│   └── [...route].py
├── backend/           # FastAPI service + local retrieval index
│   ├── main.py        # API + OpenAI orchestration + caching
│   ├── context_index.py
│   ├── settings.py
│   ├── context.json   # Resume/project knowledge base
│   └── requirements.txt
├── frontend/          # React/Vite chat client
│   ├── src/App.jsx
│   └── vite.config.js
├── scripts/           # Deterministic retrieval benchmark
├── tests/             # Unit tests + labeled retrieval cases
├── vercel.json        # Single-project build/output config
├── requirements.txt   # Python deps for Vercel runtime
└── README.md
```

## 🔮 Future Improvements
- Add persistent conversation history with database storage.
- Introduce authentication for recruiter-only insights.
- Implement analytics dashboard for session metrics.
- Expand retrieval store to a managed vector DB (Pinecone/Weaviate).
