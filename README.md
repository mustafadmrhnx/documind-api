# DocuMind AI API

DocuMind, Google Gemini (`google-genai`) destekli, asenkron doküman analizi, kalıcı veritabanı kayıtları ve doküman bazlı soru-cevap (Q&A) sunan katmanlı mimarili bir RESTful API servisidir.

## Mimari & Teknolojiler
- **Dil & Framework:** Python 3.12, FastAPI (Async)
- **Yapay Zekâ:** Google GenAI SDK (`gemini-2.5-flash` varsayılan)
- **Veritabanı & Migration:** SQLAlchemy 2.0 (Async), Alembic, PostgreSQL (`asyncpg`) / yerel geliştirme için SQLite (`aiosqlite`)
- **Konteynerleştirme:** Docker & Docker Compose
- **Test:** Pytest, `pytest-asyncio`, HTTPX

## Klasör Yapısı
```text
documind-api/
├── alembic/
│   ├── versions/
│   └── env.py
├── app/
│   ├── api/            # HTTP endpoint yönlendirmeleri (v1)
│   ├── core/           # Konfigürasyon (.env) ve veritabanı oturumu
│   ├── models/         # SQLAlchemy ORM modelleri
│   ├── schemas/        # Pydantic v2 istek/yanıt şemaları
│   ├── services/       # Gemini ve doküman işleme servisleri
│   └── main.py         # FastAPI uygulama giriş noktası
├── tests/              # Asenkron API testleri
├── alembic.ini
├── Dockerfile
├── docker-compose.yml
├── .env.example
├── requirements.txt
└── README.md
```

## API Endpoint'leri

| Metot | Yol | Açıklama |
| :--- | :--- | :--- |
| `GET` | `/health` | Servis sağlık kontrolü |
| `POST` | `/api/v1/ask` | Doğrudan Gemini'ye soru sorar ve cevabı kaydeder |
| `POST` | `/api/v1/documents/analyze` | `.pdf`, `.txt`, `.md` dosyası yükler, analiz eder ve kaydeder |
| `GET` | `/api/v1/documents` | Kayıtlı dokümanları listeler |
| `GET` | `/api/v1/documents/{id}` | Doküman detayını ve geçmiş analizlerini getirir |
| `POST` | `/api/v1/documents/{id}/ask` | Kayıtlı dokümana tekrar yüklemeden yeni soru sorar |
| `DELETE` | `/api/v1/documents/{id}` | Dokümanı ve bağlı analiz kayıtlarını siler |

## Kurulum ve Çalıştırma

### 1. Yerel Geliştirme (SQLite ile hızlı başlangıç)
```bash
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# Linux / macOS:
# source .venv/bin/activate

pip install -r requirements.txt
cp .env.example .env
# .env içine GEMINI_API_KEY değerinizi ekleyin

alembic upgrade head
uvicorn app.main:app --reload
```
Swagger UI: `http://localhost:8000/docs`

### 2. Docker Compose ile Çalıştırma (FastAPI + PostgreSQL)
```bash
cp .env.example .env
# .env içine GEMINI_API_KEY değerinizi ekleyin

docker compose up --build
```

### 3. Testleri Çalıştırma
```bash
pytest -v
```
