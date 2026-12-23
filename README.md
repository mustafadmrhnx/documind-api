<div align="center">

# DocuMind AI

**Belgelerinizi yükleyin, Gemini ile soru sorun ve yanıtın dayandığı sayfayı açın.**

[![CI](https://github.com/mustafadmrhnx/documind-api/actions/workflows/ci.yml/badge.svg)](https://github.com/mustafadmrhnx/documind-api/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-Async-009688?logo=fastapi&logoColor=white)
![Google GenAI](https://img.shields.io/badge/Google%20GenAI-Gemini-4285F4?logo=google&logoColor=white)
![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-2.0%20Async-D71F00)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)

[Kurulum](#kurulum) · [Belge sohbeti](#belge-sohbeti) · [API](#api) · [Docker](#docker) · [Testler](#testler) · [Yol haritası](#yol-haritası)

</div>

DocuMind, FastAPI ile çalışan çok kullanıcılı bir belge analiz uygulamasıdır. Tek bir dosyayı veya birden fazla belgeyi analiz edebilir, daha önce yüklediğiniz bir belgeye yeni sorular sorabilir ve sohbeti Markdown olarak indirebilirsiniz.

| Özellik | Kullanım |
| --- | --- |
| Belge yükleme | PDF, DOCX, CSV, TXT, Markdown, PNG, JPEG ve WebP. Varsayılan sınır dosya başına 30 MB. |
| Metin çıkarma | Metin tabanlı PDF’lerde sayfa bilgisi korunur. Taranmış PDF ve görseller için Gemini kullanılır. |
| Canlı yanıt | SSE ile yanıtı oluşurken okuyabilir veya akışı kapatıp tamamlanmış yanıtı bekleyebilirsiniz. |
| Kaynaklar | Sayfa etiketli metinlerde alıntılar bağlamla karşılaştırılır. Kaynağa tıklayarak ilgili bölümü açabilirsiniz. |
| Hesaplar | JWT ile giriş, oturum yenileme, kullanıcıya özel belge geçmişi ve uygulamalara özel API anahtarları. |

## Kurulum

Python 3.12 ve Git gerekir. Yerel kullanımda SQLite yeterlidir. Canlı analiz, sohbet, OCR ve Gemini vektörleri için [Google AI Studio](https://aistudio.google.com/app/api-keys) anahtarı gerekir. Otomatik testler canlı Gemini çağrısı yapmaz.

```bash
git clone https://github.com/mustafadmrhnx/documind-api.git
cd documind-api
python -m venv .venv
```

**Windows PowerShell**

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

**macOS ve Linux**

```bash
source .venv/bin/activate
python -m pip install -r requirements.txt
test -f .env || cp .env.example .env
```

`.env` dosyasında `GEMINI_API_KEY` değerini girin. Kalıcı oturumlar için aşağıdaki komutla üretilen değeri `SECRET_KEY` olarak kaydedin. Aksi halde her süreç başlangıcında yeni bir imza anahtarı üretilir. `.env` dosyasını Git’e eklemeyin.

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Mevcut bir veritabanını yükseltmeden önce yedek alın. Önceki sürümde kullanıcıya bağlanmamış belgeler korunur ve yeni hesaplara otomatik atanmaz.

```bash
python -m alembic upgrade head
python -m uvicorn app.main:app --reload
```

[Web arayüzünde](http://127.0.0.1:8000) **Yeni hesap oluştur** ile kayıt olun. [Swagger](http://127.0.0.1:8000/docs) üzerinden API’yi deneyebilir, [sağlık kontrolü](http://127.0.0.1:8000/health) ile sunucunun yanıt verdiğini doğrulayabilirsiniz.

## Belge sohbeti

Örneğin bir sözleşmeyi yükleyip “Fesih bildirimi kaç gün önceden yapılmalı?” diye sorun. Yanıtın altındaki sayfa kaynağına tıklayarak alıntıyı metinde kontrol edin.

```mermaid
flowchart LR
    UI[Web arayüzü] --> API[FastAPI]
    API --> Auth[JWT veya API anahtarı]
    Auth --> Docs[Belge işleme]
    Docs --> Parts[Sayfaya göre parçalama]
    Parts --> DB[(SQLite veya PostgreSQL)]
    Auth --> Search[İlgili parçaları bul]
    DB --> Search
    Search --> Gemini[Gemini]
    Gemini -->|SSE veya JSON| UI
```

- **Yükleme** sırasında metin sayfa sınırları korunarak bölünür. Parçalar ve varsa 768 boyutlu vektörler belgeyle birlikte kaydedilir.
- **Takip sorularında** SQLite üzerinde NumPy, PostgreSQL üzerinde pgvector ile kosinüs benzerliği hesaplanır. Varsayılan olarak 0,7 eşiğini geçen en fazla beş parça seçilir. Vektör araması sonuç vermezse terim eşleşmesi, o da sonuç vermezse tam metin kullanılır.
- **Canlı yanıtta** `token` olayları metni, varsa `sources` olayı kaynakları taşır. `done` tamamlanmayı, `error` hatayı bildirir. Yarım kalan yanıtlar geçmişe yazılmaz.

### Ayarlar

Tüm seçenekler [.env.example](.env.example) içinde yer alır. Değişikliklerden sonra sunucuyu yeniden başlatın.

| Değişken | Varsayılan | Etki |
| --- | --- | --- |
| `ENABLE_RAG` | `true` | Kapalıyken belge sorularına tam metin gönderilir. |
| `CHUNK_SIZE` / `CHUNK_OVERLAP` | `1000` / `200` | Yaklaşık token cinsinden parça büyüklüğü ve örtüşme. |
| `TOP_K_RESULTS` / `SIMILARITY_THRESHOLD` | `5` / `0.7` | Sonuç sayısı ve en düşük benzerlik. |
| `ACCESS_TOKEN_EXPIRE_MINUTES` / `REFRESH_TOKEN_EXPIRE_DAYS` | `30` / `7` | Erişim ve yenileme süreleri. |
| `REDIS_URL` | Boş | Yerelde sayaçlar süreç belleğinde tutulur. Compose Redis kullanır. |
| `RATE_LIMIT_REQUESTS` / `RATE_LIMIT_WINDOW_SECONDS` | `100` / `60` | IP başına istek sayısı ve süre. |

## Docker

Yukarıdaki gibi `.env` dosyasını hazırlayın. Docker Compose, PostgreSQL 16 ve pgvector, Redis 7 ve API servislerini başlatır. API başlamadan önce Alembic geçişleri uygulanır.

```bash
docker compose up --build -d
docker compose ps
docker compose logs -f api
```

Compose kendi PostgreSQL veritabanını kullanır. Yerel SQLite kayıtları otomatik aktarılmaz. Servisleri durdurmak için `docker compose down` çalıştırın.

## API

[Kayıt ve giriş örnekleri](QUICKSTART.md) ile erişim belirteci alın. Korumalı uçlara `Authorization: Bearer <access_token>` veya `X-API-Key: <anahtar>` başlığı gönderin. `VIEWER` yalnızca okur. `USER` ve `ADMIN` kendi belgelerini yönetir. Kullanıcı listesi yalnızca yöneticilere açıktır.

| Metot | Endpoint | Açıklama |
| :--- | :--- | :--- |
| `GET` | `/` | Sürükle-bırak web arayüzü |
| `GET` | `/health` | Servis sağlık ve sürüm bilgisi |
| `POST` | `/api/v1/auth/register`, `/api/v1/auth/login`, `/api/v1/auth/refresh` | Kayıt, giriş ve oturum yenileme |
| `GET` | `/api/v1/auth/me`, `/api/v1/auth/users` | Profil ve yöneticiye özel kullanıcı listesi |
| `GET/POST` | `/api/v1/auth/api-keys` | Anahtarları listeleme ve oluşturma |
| `DELETE` | `/api/v1/auth/api-keys/{key_id}` | Anahtarı iptal etme |
| `POST` | `/api/v1/ask/stream`, `/api/v1/documents/{document_id}/ask/stream` | Canlı genel sohbet ve belge sohbeti |
| `POST` | `/api/v1/ask` | Doğrudan Gemini’ye soru sorar ve kaydı veritabanına yazar |
| `POST` | `/api/v1/documents/analyze` | Tek dosya (`.pdf`, `.docx`, `.csv`, `.txt`, `.md`, görsel) yükler, analiz eder ve kaydeder |
| `POST` | `/api/v1/documents/analyze/batch` | Çoklu dosya yükler; başarılı ve başarısız sonuçları ayrı raporlar |
| `GET` | `/api/v1/documents` | Kayıtlı dokümanları sayfalı (`skip`, `limit`) listeler |
| `GET` | `/api/v1/documents/{document_id}` | Doküman detayını ve geçmiş analizlerini getirir |
| `POST` | `/api/v1/documents/{document_id}/ask` | Kayıtlı dokümana tekrar yüklemeden yeni soru sorar |
| `DELETE` | `/api/v1/documents/{document_id}` | Dokümanı ve bağlı tüm analiz geçmişini siler |

### Canlı belge sorusu

Bash ortamında `TOKEN` değişkenini giriş yanıtındaki `access_token` değeriyle, `DOC_ID` değişkenini yükleme yanıtındaki `document_id` ile ayarlayın.

```bash
curl -N "http://127.0.0.1:8000/api/v1/documents/${DOC_ID}/ask/stream" \
  -H "Authorization: Bearer ${TOKEN}" \
  -H "Content-Type: application/json" \
  -d '{"prompt":"Fesih bildirimi kaç gün önceden yapılmalı?"}'
```

## Testler

```bash
python -m pytest -v
```

[GitHub Actions](https://github.com/mustafadmrhnx/documind-api/actions/workflows/ci.yml) iki iş çalıştırır. [İş akışı](.github/workflows/ci.yml) `main` dalına gönderimlerde ve bu dalı hedefleyen pull request’lerde tetiklenir.

- **test** SQLite geçişlerini, belge işlemlerini, oturumları, yetkileri, kaynakları ve SSE akışını sınar.
- **services** ayrı PostgreSQL ve Redis servisleriyle HNSW indeksini, vektör aramasını ve istek sınırını doğrular. Yerelde bu test varsayılan olarak atlanır. Çalıştırmak için geçici servislerin `DATABASE_URL` ve `REDIS_URL` değerlerini ayarlayın, geçişleri uygulayın ve `DOCUMIND_INTEGRATION=1` ile `python -m pytest tests/test_services.py` çalıştırın.

## Yol Haritası

- [x] **Faz 1:** Katmanlı FastAPI mimarisi ve temel PDF/TXT analizi
- [x] **Faz 2:** Async SQLAlchemy + Alembic veritabanı katmanı, `google-genai` SDK, Docker Compose & Pytest
- [x] **Faz 3:** Modern sürükle-bırak Web UI, Koyu Tema, Markdown dışa aktarma, toplu yükleme (`.docx`, `.csv`, taranmış PDF, görsel) ve GitHub Actions CI
- [x] **Faz 4:** Canlı akış yanıtları (SSE Streaming) ve vektör tabanlı RAG (sayfa kaynaklı arama)
- [x] **Faz 5a:** Kullanıcı kimlik doğrulama (JWT) ve belge sahipliği
- [ ] **Faz 5b:** Cloud Run veya Render üzerinde canlı dağıtım
