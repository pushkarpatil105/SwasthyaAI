# SwasthyaAI

SwasthyaAI connects patients and verified doctors for scheduled audio/video visits. Patients can manage private files, receive visit summaries, and compare symptoms against simulated examples. Administrators review professional credentials. Both models are educational experiments. They cannot establish a diagnosis or guide treatment.

## Try the isolated demo on Windows

The [patient health chatbot](docs/chat.md) uses a local Ollama server and Llama 3.2. Run `npm ci` in `frontend` after updating. For a fresh Windows installation with Ollama on PATH, run `.\start-health-chat.ps1 -Pull` from the project root once. Sign in as a patient and open the navy chat bubble. Chat does not require a database migration.

With the backend environment and frontend dependencies installed, run `.\demo.ps1` from the project directory. Open [the local demo](http://127.0.0.1:5174) once the API starts. Use only fictional data. The demo runs a temporary SQLite database, local file storage, and in-memory Channels on one machine. Data resets on restart. It does not require a hosted database or Redis.

The terminal prints a temporary password for `patient@example.test`, `doctor@example.test` and `admin@example.test`. Use separate browser profiles for simultaneous users. To try the main flows, sign in as the patient to book an open time, use the doctor account to accept, then open the video visit from both accounts during the call window. The doctor also has an elapsed appointment to try **Finish visit**. Optional summaries create a patient-editable copy in Health records. These copies are unsuitable as signed clinical records. Only the assigned, approved doctor can complete the accepted appointment after its scheduled end.

The doctor directory refreshes every 30 seconds. Recent activity reflects an authenticated WebSocket heartbeat within 65 seconds of the last refresh. It can lag behind sign-out. Open slots are separate, and the server checks availability again on booking.

The patient overview links to **My health** and **Report analyser**. Choose the saved fictional sample in the report reader to try local OCR. In **Symptom checker**, try fever, headache, chills and nausea together to see two overlapping patterns. Use `.\demo.ps1 -Alternate` on ports 5175 and 8003 if a demo is already running.

For an existing installation, install the updated backend requirements, apply `backend\.venv\Scripts\python.exe backend\manage.py migrate` to the intended database, and restart API workers and the frontend. Migration `screening.0003` adds multi-match history, readings, reminders and report permissions. Existing symptom checks fall back to their original label. The detailed dengue history is retained.

---

## Architecture

- **Frontend (`frontend/`):** React 18, Vite, Tailwind CSS, React Router, Axios, Lucide React
- **Backend (`backend/`):** Python 3.12, Django 5.2, Django REST Framework, Simple JWT, Django Channels + Daphne (ASGI)
- **Database:** Supabase-hosted PostgreSQL (`psycopg[binary]`, `CONN_MAX_AGE=0`, `CONN_HEALTH_CHECKS=True`, `sslmode=require`)
- **Real-Time & Signaling:** Redis (`channels-redis`) for WebSocket notifications (`/ws/notifications/`) and WebRTC signaling (`/ws/consultations/<id>/call/`)
- [Symptom modules and synthetic fever datasets](docs/symptom_patterns.md)
- [Health dashboard, local report analysis and sharing](docs/health.md)
- [Detailed dengue questionnaire](docs/dengue_screening_api.md) in `ml/dengue/` using the original CSV in `minor_ai_model/`
- [Homepage portrait and prompt](docs/artwork.md)

---

## Prerequisites

- Python 3.12 (`backend/.venv`)
- Node.js 22.12+ and npm
- Supabase PostgreSQL project
- Redis 7+ (required for live WebSocket notifications & WebRTC signaling)
- Production: HTTPS/WSS + private persistent object storage + TURN server (e.g. `coturn`)

---

## 1. Environment Configuration

Copy `.env.example` to `.env` at the project root and `frontend/.env.example` to `frontend/.env` (never commit `.env` files):

```powershell
copy .env.example .env
copy frontend\.env.example frontend\.env
```

### Development vs. Production Settings

| Variable | Development | Production |
| :--- | :--- | :--- |
| `DJANGO_DEBUG` | `True` | `False` (enforces `DJANGO_SECRET_KEY`, `Secure` cookies, `SECURE_PROXY_SSL_HEADER`) |
| `DJANGO_SECRET_KEY` | Any local key | Strong random 50+ char secret |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1` | Your production domain(s) |
| `CORS_ALLOWED_ORIGINS` / `CSRF_TRUSTED_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | `https://your-frontend-domain` |
| `DB_SSLMODE` | `require` | `require` |
| `REDIS_URL` | `redis://127.0.0.1:6379/0` | Managed Redis `rediss://...` or `redis://...` |
| `WEBRTC_TURN_URLS` / `WEBRTC_TURN_SECRET` | Optional on localhost | Required for NAT/firewall traversal |

---

## 2. Backend Setup & Migrations

```powershell
py -3.12 -m venv backend\.venv
# Installs the Django backend, test tools, and standalone dengue-ML dependencies.
backend\.venv\Scripts\python.exe -m pip install -r requirements.txt

backend\.venv\Scripts\python.exe backend\manage.py check
backend\.venv\Scripts\python.exe backend\manage.py migrate
backend\.venv\Scripts\python.exe backend\manage.py createsuperuser
```

---

## 3. Running Locally (Redis + Daphne ASGI + Vite)

```powershell
# 1. Start Redis
docker run --name healthcare-redis -p 6379:6379 -d redis:7-alpine

# 2. Start Django + Daphne ASGI development server (serves HTTP, WebSockets, and Admin static files)
backend\.venv\Scripts\python.exe backend\manage.py runserver 127.0.0.1:8000

# (Production ASGI without dev static serving: daphne -b 0.0.0.0 -p 8000 config.asgi:application after collectstatic)

# 3. Start React frontend (in a separate terminal)
cd frontend
npm install
npm run dev
```

### Scheduled Maintenance (Stale Call Cleanup)

Run periodically (e.g., every 5 minutes via cron / Task Scheduler) to expire unanswered `RINGING` calls and abandoned `CONNECTED` calls:

```powershell
backend\.venv\Scripts\python.exe backend\manage.py cleanup_stale_calls
```

---

## 4. Testing

```powershell
# Local regression tests with isolated storage, SQLite and in-memory WebSockets
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements-dev.txt
backend\.venv\Scripts\python.exe backend\manage.py test accounts profiles screening health_records consultations notifications --settings=config.test_settings

# ML tests for both models
backend\.venv\Scripts\python.exe -m pytest ml -q

# Dashboard checks and frontend production build
cd frontend
node --test tests/health.test.js
npm run build
```

---

## 5. Known Limitations & Deployment Requirements

1. **Private Document Storage:** Development uses `backend/private_storage/` (`FileSystemStorage`, `base_url=None`). Production requires private persistent object storage (e.g., private Supabase Storage bucket).
2. **HTTPS for WebRTC:** Browsers block `getUserMedia()` on non-localhost HTTP origins.
3. **TURN Server:** STUN alone cannot traverse symmetric NATs/corporate firewalls; configure `WEBRTC_TURN_URLS` and `WEBRTC_TURN_SECRET` in production.
4. **Model limits** Both datasets are synthetic. No clinical validation has been performed. Do not use these tools to triage patients, decide treatment, or defer care.
5. **Integration checks** Exercise concurrent booking against a dedicated PostgreSQL test instance and run a two-device call over HTTPS with the deployed Redis and TURN configuration before rollout. The disposable demo cannot validate those services.
