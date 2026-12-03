<div align="center">

# DocuMind AI

**Google Gemini destekli, modern sürükle-bırak arayüzlü, çok formatlı asenkron doküman analiz ve soru-cevap platformu**

[![CI](https://github.com/mustafadmrhnx/documind-api/actions/workflows/ci.yml/badge.svg)](https://github.com/mustafadmrhnx/documind-api/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-Async-009688?logo=fastapi&logoColor=white)
![Google GenAI](https://img.shields.io/badge/Google%20GenAI-Gemini-4285F4?logo=google&logoColor=white)
![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-2.0%20Async-D71F00)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)

[Özellikler](#-öne-çıkan-özellikler) • [Mimari](#-sistem-mimarisi) • [Kurulum Rehberi](#-kurulum-ve-çalıştırma-rehberi) • [API Referansı](#-api-referansı) • [Docker](#-docker-ile-çalıştırma) • [Testler](#-testler-ve-ci)

</div>

---

## Öne Çıkan Özellikler

| Özellik | Açıklama |
| :--- | :--- |
| **Modern Web Arayüzü** | FastAPI üzerinden doğrudan sunulan minimalist arayüz, **Koyu / Açık Tema**, sürükle-bırak yükleme ve Markdown yanıt biçimlendirme |
| **Çoklu Format + Multimodal OCR** | `.pdf` (metin tabanlı ve **taranmış PDF**), `.docx` (paragraf + tablo), `.csv`, `.txt`, `.md` ve görseller (`.png`, `.jpg`, `.jpeg`, `.webp`) |
| **Toplu Yükleme (Batch Upload)** | Birden fazla dosyayı aynı anda yükleyip analiz eder; hatalı dosyalar diğer geçerli dosyaları kesintiye uğratmaz |
| **Doküman Bazlı Sohbet & Geçmiş** | Yüklenen dokümanlar ve tüm analiz/soru-cevap geçmişi veritabanında saklanır; aynı dokümana tekrar yüklemeden yeni sorular sorulabilir |
| **Tek Tıkla Dışa Aktarma** | Aktif doküman sohbeti veya hızlı AI konuşmaları `.md` (Markdown) dosyası olarak indirilebilir |
| **Katmanlı Asenkron Mimari** | `google-genai` async istemcisi, SQLAlchemy 2.0 Async, Alembic migration’ları, Docker Compose ve GitHub Actions CI |

---

## Sistem Mimarisi

```mermaid
flowchart LR
    U["Kullanıcı (Web UI / Swagger / cURL)"] --> API["FastAPI (Async REST API)"]
    API --> DS["DocumentService\nPDF • DOCX • CSV • TXT • Görsel"]
    API --> GS["GeminiService\ngoogle-genai Async Client"]
    DS -->|"Taranmış PDF / Görsel"| GS
    GS --> GM["Google Gemini API\n(gemini-3.5-flash-lite)"]
    API --> DB[("SQLAlchemy Async + Alembic\nSQLite (Dev) / PostgreSQL (Prod)")]
```

---

## Proje Klasör Yapısı

```text
documind-api/
├── .github/
│   └── workflows/
│       └── ci.yml                  # Otomatik Alembic + Pytest CI iş akışı
├── alembic/
│   ├── versions/
│   │   └── 0001_initial_schema.py  # İlk veritabanı migration'ı
│   └── env.py                      # Asenkron Alembic yapılandırması
├── app/
│   ├── api/
│   │   └── v1_endpoints.py         # REST API v1 uç noktaları
│   ├── core/
│   │   ├── config.py               # Pydantic Settings (.env yönetimi)
│   │   └── database.py             # Async SQLAlchemy engine & session
│   ├── models/
│   │   └── document.py             # Document & AnalysisRecord ORM modelleri
│   ├── schemas/
│   │   └── document.py             # Pydantic v2 istek/yanıt şemaları
│   ├── services/
│   │   ├── document_service.py     # Çok formatlı dosya okuma & doğrulama
│   │   └── gemini_service.py       # Google GenAI (metin + multimodal) servisi
│   ├── static/
│   │   ├── index.html              # Sürükle-bırak web arayüzü
│   │   ├── styles.css              # Açık / Koyu tema stilleri
│   │   └── app.js                  # İstemci mantığı & Markdown dışa aktarma
│   └── main.py                     # FastAPI uygulama giriş noktası
├── tests/
│   └── test_api.py                 # Asenkron HTTPX / Pytest test paketi
├── .env.example                    # Örnek ortam değişkenleri şablonu
├── alembic.ini
├── Dockerfile
├── docker-compose.yml
├── pytest.ini
├── requirements.txt
└── README.md
```

---

## Kurulum ve Çalıştırma Rehberi

### Gereksinimler
* **Python 3.12+**
* **Google Gemini API Anahtarı** — [Google AI Studio](https://aistudio.google.com/app/api-keys) üzerinden ücretsiz alabilirsiniz.
* *(Opsiyonel)* PostgreSQL ile çalıştırmak için **Docker Desktop**

---

### Adım 1: Projeyi Klonlayın
```bash
git clone https://github.com/mustafadmrhnx/documind-api.git
cd documind-api
```

### Adım 2: Sanal Ortam Oluşturun ve Bağımlılıkları Yükleyin

**Windows (PowerShell):**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

**macOS / Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### Adım 3: Ortam Değişkenlerini (`.env`) Yapılandırın
```bash
# Windows: copy .env.example .env
cp .env.example .env
```

`.env` dosyasını açıp `GEMINI_API_KEY` değerini girin:

| Değişken | Varsayılan Değer | Açıklama |
| :--- | :--- | :--- |
| `GEMINI_API_KEY` | *(zorunlu)* | Google AI Studio’dan alınan Gemini API anahtarı |
| `GEMINI_MODEL` | `gemini-3.5-flash-lite` | Kullanılacak Gemini model kimliği |
| `GEMINI_USE_VERTEXAI` | `false` | Google Cloud Vertex AI kullanılıyorsa `true` yapın |
| `DATABASE_URL` | `sqlite+aiosqlite:///./documind.db` | Yerel geliştirme için SQLite, üretim için PostgreSQL (`postgresql+asyncpg://...`) |
| `MAX_FILE_SIZE_MB` | `30` | Tek dosya için maksimum yükleme boyutu (MB) |

### Adım 4: Veritabanını Hazırlayın ve Sunucuyu Başlatın
```bash
alembic upgrade head
uvicorn app.main:app --reload
```

Sunucu ayağa kalktığında:
* **Web Arayüzü:** `http://127.0.0.1:8000`
* **Swagger UI (OpenAPI):** `http://127.0.0.1:8000/docs`
* **Sağlık Kontrolü:** `http://127.0.0.1:8000/health`

---

## Docker ile Çalıştırma

PostgreSQL 16 + FastAPI yığınını tek komutla başlatabilirsiniz:

```bash
cp .env.example .env
# .env dosyasına GEMINI_API_KEY değerinizi ekleyin

docker compose up --build
```

Konteyner başladığında Alembic migration’ları otomatik olarak uygulanır ve servis `http://localhost:8000` adresinde yayına alınır.

---

## API Referansı

| Metot | Endpoint | Açıklama |
| :--- | :--- | :--- |
| `GET` | `/` | Sürükle-bırak web arayüzü |
| `GET` | `/health` | Servis sağlık ve sürüm bilgisi |
| `POST` | `/api/v1/ask` | Doğrudan Gemini’ye soru sorar ve kaydı veritabanına yazar |
| `POST` | `/api/v1/documents/analyze` | Tek dosya (`.pdf`, `.docx`, `.csv`, `.txt`, `.md`, görsel) yükler, analiz eder ve kaydeder |
| `POST` | `/api/v1/documents/analyze/batch` | Çoklu dosya yükler; başarılı ve başarısız sonuçları ayrı raporlar |
| `GET` | `/api/v1/documents` | Kayıtlı dokümanları sayfalı (`skip`, `limit`) listeler |
| `GET` | `/api/v1/documents/{document_id}` | Doküman detayını ve geçmiş analizlerini getirir |
| `POST` | `/api/v1/documents/{document_id}/ask` | Kayıtlı dokümana tekrar yüklemeden yeni soru sorar |
| `DELETE` | `/api/v1/documents/{document_id}` | Dokümanı ve bağlı tüm analiz geçmişini siler |

### Örnek `curl` İstekleri

**1. Doküman yükle ve analiz et:**
```bash
curl -X POST "http://127.0.0.1:8000/api/v1/documents/analyze" \
  -F "file=@rapor.pdf" \
  -F "prompt=Bu dokümanı 5 maddede özetle."
```

**2. Kayıtlı dokümana yeni soru sor:**
```bash
curl -X POST "http://127.0.0.1:8000/api/v1/documents/1/ask" \
  -H "Content-Type: application/json" \
  -d '{"prompt": "Dokümandaki temel riskler nelerdir?"}'
```

**3. Toplu dosya analizi:**
```bash
curl -X POST "http://127.0.0.1:8000/api/v1/documents/analyze/batch" \
  -F "files=@notlar.docx" \
  -F "files=@veriler.csv" \
  -F "prompt=Her dokümanın ana çıkarımlarını listele."
```

---

## Testler ve CI

Test paketi bellek içi (in-memory) SQLite ve mock Gemini servisiyle tamamen izole ve hızlı çalışır:

```bash
pytest -v
```

`main` dalına yapılan her `push` ve `pull_request` işleminde [GitHub Actions CI](.github/workflows/ci.yml) otomatik olarak Alembic migration doğrulamasını ve `pytest -v` testlerini çalıştırır.

---

## Yol Haritası

- [x] **Faz 1:** Katmanlı FastAPI mimarisi ve temel PDF/TXT analizi
- [x] **Faz 2:** Async SQLAlchemy + Alembic veritabanı katmanı, `google-genai` SDK, Docker Compose & Pytest
- [x] **Faz 3:** Modern sürükle-bırak Web UI, Koyu Tema, Markdown dışa aktarma, toplu yükleme (`.docx`, `.csv`, taranmış PDF, görsel) ve GitHub Actions CI
- [ ] **Faz 4:** Canlı akış yanıtları (SSE Streaming) ve vektör tabanlı RAG (sayfa kaynaklı arama)
- [ ] **Faz 5:** Kullanıcı kimlik doğrulama (JWT) ve bulut ortamına (Cloud Run / Render) canlı deploy
