# 🏠 FindNest

**Lost something? Find your way back.**

FindNest is an intelligent Lost & Found Recovery Network that connects people who lose belongings with people who find them. Powered by AI matching using computer vision and natural language processing.

---

## 🚀 Features

- **Smart Reporting** — Report lost or found items with photos, location, and detailed descriptions
- **AI Matching Engine** — Automatic matching using CLIP image similarity, semantic text search, geographic proximity, and temporal analysis
- **Visual Search** — Upload a photo to find matching items across the platform
- **Secure Claims** — Ownership verification workflow with Security Officer review
- **Private Messaging** — Secure in-platform communication between matched users
- **Safe Handovers** — Coordinated handover scheduling with confirmation from both parties
- **Rewards & Wallet** — Platform credits, reputation scoring, and optional monetary rewards
- **Multi-Role System** — Individual Users, Security Officers, and Super Admin with full RBAC

## 🏗️ Architecture

```
findnest/
├── frontend/          # React + Vite + TypeScript + Tailwind CSS
├── backend/           # Python + FastAPI + SQLAlchemy + PostgreSQL
├── docker-compose.yml # PostgreSQL + Redis for local development
├── .env.example       # Environment configuration template
└── README.md
```

## 📋 Prerequisites

- **Node.js** 20+ and npm
- **Python** 3.11+
- **PostgreSQL** 16+
- **Redis** 7+
- **Docker** (recommended for PostgreSQL and Redis)

## 🛠️ Development Setup

### 1. Clone and Configure

```bash
git clone <repository-url>
cd LOST_AND_FOUND
cp .env.example .env
# Edit .env with your configuration
```

### 2. Start Infrastructure

```bash
docker compose up -d
```

### 3. Backend Setup

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # Linux/Mac

pip install -r requirements.txt

# Run database migrations
alembic upgrade head

# Bootstrap initial admin
python -m app.core.bootstrap

# Start the API server
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### 4. Frontend Setup

```bash
cd frontend
npm install
npm run dev
```

### 5. Start Background Workers

```bash
cd backend
celery -A app.workers.celery_app worker --loglevel=info
```

## 🌐 Access Points

| Service | URL |
|---------|-----|
| Frontend | http://localhost:5173 |
| Backend API | http://localhost:8000 |
| API Documentation | http://localhost:8000/docs |
| Redoc | http://localhost:8000/redoc |

## 🔐 Initial Admin

The initial Super Admin is bootstrapped with:
- **Email:** gurunathkamashwith@gmail.com
- **Password:** Set via `INITIAL_ADMIN_PASSWORD` environment variable

⚠️ **Change the password immediately after first login.**

## 🎨 Brand Identity

| Color | Hex | Usage |
|-------|-----|-------|
| Forest Green | `#174D3C` | Primary |
| Electric Lime | `#C8F169` | CTAs & Accents |
| Coral | `#FF795E` | Alerts |
| Warm Ivory | `#FAF8F1` | Backgrounds |
| Soft Charcoal | `#252B27` | Text |
| Golden Accent | `#F4C96B` | Rewards & Badges |

## 🧪 Testing

```bash
# Backend tests
cd backend
pytest

# Frontend tests
cd frontend
npm test
```

## 📄 Tech Stack

| Layer | Technology |
|-------|-----------|
| Frontend | React 18, Vite, TypeScript, Tailwind CSS, Radix UI, TanStack Query |
| Backend | FastAPI, SQLAlchemy 2.0, Pydantic v2, Alembic |
| Database | PostgreSQL 16 |
| Cache/Queue | Redis, Celery |
| AI/ML | CLIP (ViT-B/32), Sentence Transformers |
| Auth | JWT, bcrypt |
| Payments | Razorpay |

## 📜 License

Proprietary — All rights reserved.

---

**Built with ❤️ by the FindNest Team**
