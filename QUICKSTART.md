# DocuMind API - Quick Start Guide

## 🚀 5 Minutes to Running

### 1. Prerequisites
- Python 3.12+
- Google Gemini API Key (free from [AI Studio](https://aistudio.google.com/app/api-keys))

### 2. Setup
```bash
# Clone & enter
git clone https://github.com/mustafadmrhnx/documind-api.git
cd documind-api

# Create virtual environment
python -m venv .venv
# Windows:
.venv\Scripts\Activate.ps1
# Linux/Mac:
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Configure
test -f .env || cp .env.example .env
# Edit .env and add your GEMINI_API_KEY

# Initialize database
alembic upgrade head

# Run!
uvicorn app.main:app --reload
```

### 3. Test It
Open http://localhost:8000 and choose **Yeni hesap oluştur** to register. For existing users choose **Giriş yap**.

---

## 🎯 Key Features Demo

### 1. Upload & Analyze Document
Drag & drop a PDF/DOCX/TXT/CSV/Image onto the sidebar or main area.

### 2. Ask Questions
Type questions about your document in the chat. Get streaming responses with sources.

### 3. Streaming Toggle
Click ⚡ **Stream** button to toggle real-time token streaming.

### 4. Web Search
Click 🌐 **Web** to enable Google Search grounding.

### 5. Export Chat
Click ↓ **Dışa Aktar** to download conversation as Markdown.

---

## 🔐 Authentication (required for chat and document operations)

### Register
```bash
curl -X POST http://localhost:8000/api/v1/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email": "user@example.com", "password": "securepass123"}'
```

### Login & Get Token
```bash
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=user@example.com&password=securepass123"
```

### Use Token
```bash
curl -X POST http://localhost:8000/api/v1/ask \
  -H "Authorization: Bearer YOUR_ACCESS_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"prompt": "What is FastAPI?"}'
```

---

## 🐳 Docker (Production)

```bash
test -f .env || cp .env.example .env
# Edit .env with production values
docker compose up --build -d
```

---

## 📚 API Endpoints Quick Reference

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| `GET` | `/health` | No | Health check |
| `POST` | `/api/v1/ask` | Yes | Ask AI (with context) |
| `POST` | `/api/v1/ask/stream` | Yes | Streaming AI response |
| `POST` | `/api/v1/documents/analyze` | Yes | Upload & analyze document |
| `POST` | `/api/v1/documents/analyze/batch` | Yes | Multiple documents |
| `GET` | `/api/v1/documents` | Yes | List your documents |
| `GET` | `/api/v1/documents/{id}` | Yes | Get document + history |
| `POST` | `/api/v1/documents/{id}/ask` | Yes | Ask about document |
| `POST` | `/api/v1/documents/{id}/ask/stream` | Yes | Streaming document Q&A |
| `DELETE` | `/api/v1/documents/{id}` | Yes | Delete document |
| `POST` | `/api/v1/auth/register` | No | Register |
| `POST` | `/api/v1/auth/login` | No | Login |
| `POST` | `/api/v1/auth/refresh` | No | Refresh token |
| `GET` | `/api/v1/auth/me` | Yes | Current user |
| `POST` | `/api/v1/auth/api-keys` | Yes | Create API key |
| `GET` | `/api/v1/auth/api-keys` | Yes | List API keys |

Authentication is required for chat and document operations even when rate limiting is disabled.

---

## ⚙️ Configuration

### Essential `.env` Variables
```env
# REQUIRED
GEMINI_API_KEY=your_gemini_api_key_here

# Database (auto-configured for SQLite dev)
DATABASE_URL=sqlite+aiosqlite:///./documind.db

# Auth (CHANGE IN PRODUCTION!)
# SECRET_KEY=<generate a unique value as described in README.md>

# RAG Settings
ENABLE_RAG=true
CHUNK_SIZE=1000
TOP_K_RESULTS=5
```

---

## 🧪 Running Tests

```bash
python -m pytest -v
```

---

## 📁 Project Structure

```
documind-api/
├── app/
│   ├── api/              # API routes
│   ├── core/             # Config, security, database
│   ├── models/           # SQLAlchemy models
│   ├── schemas/          # Pydantic schemas
│   ├── services/         # Business logic
│   └── static/           # Frontend (HTML/CSS/JS)
├── alembic/              # Migrations
├── tests/                # Test suite
└── docker-compose.yml    # Docker services
```

---

## 🆘 Troubleshooting

| Issue | Solution |
|-------|----------|
| `ModuleNotFoundError: pgvector` | `pip install pgvector` |
| `No module named 'langchain_text_splitters'` | `pip install langchain-text-splitters` |
| `email-validator not installed` | `pip install email-validator` |
| Database locked | Close other writers, back up the database and retry the migration |
| 401 Unauthorized | Check `Authorization: Bearer <token>` header |
| Rate limited | Wait or set `RATE_LIMIT_ENABLED=false` in `.env` |

---

## 🔗 Resources

- [Google AI Studio](https://aistudio.google.com/app/api-keys) - Get Gemini API key
- [FastAPI Docs](https://fastapi.tiangolo.com/)
- [SQLAlchemy 2.0](https://docs.sqlalchemy.org/en/20/)
- [pgvector](https://github.com/pgvector/pgvector)

---

**Version:** 0.2.0

**Last Updated:** 2026-12-23
