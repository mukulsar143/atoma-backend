# Atoma Backend

Production-ready FastAPI backend for a beautician booking platform with JWT auth, async SQLAlchemy, concurrency-safe booking assignment, admin APIs, and clean architecture.

## Features

- JWT authentication with `USER`, `BEAUTICIAN`, and `ADMIN` roles
- Beautician profile management with services, location, and availability
- Concurrency-safe booking assignment using transactions and `SELECT ... FOR UPDATE`
- Booking lifecycle validation: `REQUESTED`, `ACCEPTED`, `IN_PROGRESS`, `COMPLETED`, `CANCELLED`
- Admin booking listing with status filters and pagination
- Structured JSON logging
- PostgreSQL-ready with SQLite fallback for local development
- Swagger-ready bearer-token authentication flow for manual API testing

## Project Structure

```text
app/
├── main.py
├── api/
│   ├── deps.py
│   └── routes/
│       ├── admin.py
│       ├── auth.py
│       ├── beautician.py
│       └── booking.py
├── core/
│   ├── config.py
│   ├── enums.py
│   ├── exceptions.py
│   ├── logging.py
│   └── security.py
├── db/
│   ├── database.py
│   ├── models.py
│   └── session.py
├── schemas/
│   ├── auth.py
│   ├── beautician.py
│   ├── booking.py
│   └── common.py
└── services/
    ├── auth_service.py
    ├── beautician_service.py
    └── booking_service.py
```

## Setup

### 1. Create virtual environment

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure environment

Copy `.env.example` to `.env` and adjust values if needed:

```env
DATABASE_URL=sqlite+aiosqlite:///./atoma.db
JWT_SECRET_KEY=replace-this-with-a-secure-secret
```

For PostgreSQL:

```env
DATABASE_URL=postgresql+asyncpg://postgres:postgres@localhost:5432/atoma
JWT_SECRET_KEY=replace-this-with-a-secure-secret
```

### 4. Run the API

```bash
uvicorn app.main:app --reload
```

Swagger will be available at `http://localhost:8000/docs`.

## Swagger Testing Flow

1. Call `POST /api/v1/auth/signup` to create accounts.
2. Call `POST /api/v1/auth/login` with email and password.
3. Copy `token.access_token` from the response.
4. Click `Authorize` in Swagger.
5. Paste the bearer token into the popup.
6. Call protected endpoints normally.

Example login payload:

```json
{
  "email": "riya@atoma.com",
  "password": "Beautician123"
}
```

## API Overview

### Auth

- `POST /api/v1/auth/signup`
- `POST /api/v1/auth/login`

### Beauticians

- `POST /api/v1/beauticians/me/profile`
- `PATCH /api/v1/beauticians/me/availability`
- `GET /api/v1/beauticians/available`

### Bookings

- `POST /api/v1/bookings`
- `PATCH /api/v1/bookings/{booking_id}/status`

### Admin

- `GET /api/v1/admin/bookings`

## Booking Concurrency Strategy

- Booking creation is handled atomically in the database session.
- Candidate beautician selection uses `SELECT ... FOR UPDATE SKIP LOCKED`.
- An active-booking unique index prevents duplicate in-flight assignment for the same beautician.
- Beautician availability is flipped atomically during booking creation.
- When a booking becomes `COMPLETED` or `CANCELLED`, the beautician is made available again in the same transaction.

For strongest concurrency guarantees, use PostgreSQL. SQLite works for local development but has limited row-level locking semantics compared with PostgreSQL.

## Production Notes

- Set a strong `JWT_SECRET_KEY`
- Prefer PostgreSQL in production
- Put the app behind a reverse proxy such as Nginx
- Add migrations with Alembic for evolving schemas
- Add Redis/Celery or a queue if booking assignment needs async orchestration later
- Do not commit local files such as `venv/`, `__pycache__/`, `.env`, or `atoma.db`

## Docker

```bash
docker build -t atoma-backend .
docker run -p 8000:8000 --env JWT_SECRET_KEY=supersecret atoma-backend
```
