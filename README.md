# LinkedIn Data Management API

## ⚠️ NON-PRODUCTION VERSION - Current Architecture

A stateless FastAPI service that performs LinkedIn OAuth and fetches all profile domains in one shot. No tokens or data are stored server-side; everything is returned to the client.

**Current Status**: Development/POC - Single instance, no persistence, synchronous data fetching.

## Author

- Maintainer: [ayedimedamine](https://github.com/ayedimedamine)

## Table of Contents

1. [Current Architecture](#current-architecture)
2. [How It Works](#how-it-works)
3. [Endpoints](#endpoints)
4. [Quick Start](#quick-start)
5. [Production Architecture (Recommended)](#production-architecture-recommended)
6. [Environment Variables](#environment-variables)

---

## Current Architecture

### Features

- OAuth 2.0 redirect flow (token returned via URL query params)
- Single data endpoint `/api/data/collect` fetching 8 domains in parallel:
  - Bio, Skills, Certifications, Education, Occupations, Media, Email Addresses, Phone Numbers
- Fully stateless (no database, no token storage)
- CORS enabled for common dev origins
- Simple synchronous request-response model

### Endpoints

- `GET /` – service info
- `GET /healthz` – health check
- `GET /api/auth/linkedin/login` – start OAuth (returns `auth_url`)
- `GET /api/auth/linkedin/callback` – exchanges code, redirects to frontend with token in URL
- `POST /api/data/collect` – fetch all LinkedIn domains (requires `user_id`, `access_token` query params)

### Current Flow Diagram

```
┌─────────────────┐
│   Frontend      │
│   (Browser)     │
└────────┬────────┘
         │
         │ 1. Login request
         ↓
┌─────────────────────────────────────────┐
│     LinkedIn DMA API (Stateless)        │
│                                         │
│  ┌──────────────────────────────────┐   │
│  │ Auth Endpoint                    │   │
│  │ - Build OAuth URL                │   │
│  │ - Exchange code for token        │   │
│  │ - Redirect with token in URL     │   │
│  └──────────────────────────────────┘   │
│                                         │
│  ┌──────────────────────────────────┐   │
│  │ Data Collection Endpoint         │   │
│  │ - Parallel domain fetching       │   │
│  │ - No persistence                 │   │
│  │ - Direct response return         │   │
│  └──────────────────────────────────┘   │
│                                         │
│  ┌──────────────────────────────────┐   │
│  │ LinkedIn API Client              │   │
│  │ - Retry logic (3 attempts)       │   │
│  │ - Timeout: 30s per domain        │   │
│  │ - Backoff strategy               │   │
│  └──────────────────────────────────┘   │
└─────────────────────────────────────────┘
         │
         │ 2. Parallel requests
         ↓
    ┌─────────────┐
    │ LinkedIn API│
    │ 8 domains   │
    └─────────────┘
         │
         │ 3. Data + Errors
         ↓
┌─────────────────┐
│   Frontend      │
│   (Display)     │
└─────────────────┘
```

### Domain Fetching (Parallel)

```
/api/data/collect (user_id, access_token)
         │
         ├─────────────────┬─────────────────┬──────────────────┬──────────┐
         ↓                 ↓                 ↓                  ↓          ↓
    Bio Service      Skills Service   Certifications     Educations   Occupations
         │                 │                 │                  │          │
         └─────────────────┼─────────────────┼──────────────────┼──────────┘
                           ↓
                   LinkedIn API (asyncio.gather)
                           ↓
              Media Service + Email + Phone
                           │
                           ↓
                    Combined Response
                           │
         ┌─────────────────┼─────────────────┐
         ↓                 ↓                 ↓
    Results           Errors             Summary
    (Success)         (Failed)           (Stats)
```

---

## How It Works

### 1. Authentication Flow

```mermaid
graph TD
    A["Frontend<br/>(User clicks Login)"] -->|Request: /login?user_id=X| B["Backend<br/>(Auth Endpoint)"]
    B -->|Generates state token<br/>Builds LinkedIn URL| C["LinkedIn OAuth<br/>Authorization URL"]
    C -->|Redirect| D["User<br/>(LinkedIn Login)"]
    D -->|Consents| E["LinkedIn Callback<br/>(Redirects with code)"]
    E -->|/callback?code=X&state=Y| F["Backend<br/>(Exchange Code)"]
    F -->|POST token_url| G["LinkedIn Token<br/>Endpoint"]
    G -->|Returns access_token| F
    F -->|Redirect with params<br/>in URL| A
    A -->|Extracts token<br/>from URL| H["localStorage"]
```

### 2. Data Collection Flow

```mermaid
graph TD
    A["Frontend<br/>(Has access_token)"] -->|POST /collect| B["Backend<br/>(Data Endpoint)"]
    B -->|Creates 8 service instances| C["Service Layer"]
    C -->|asyncio.gather| D["LinkedIn API Client"]
    D -->|8 parallel requests| E["LinkedIn API<br/>(Different domains)"]
    E -->|Responses| D
    D -->|Results + Errors| C
    C -->|Mappers flatten data| F["Response Object"]
    F -->|JSON| A
```

### 3. Domain Structure

Each domain follows this pattern:

```
domains/
├── <domain>/
│   ├── __init__.py
│   ├── models.py        # Pydantic models (API response schema)
│   ├── service.py       # BusinessLogic (fetch + transform)
│   └── (no repo, no mapper - stateless)
```

**Example: Email Addresses Domain**

```python
# models.py - Defines the data schema
class SnapshotDataItem(BaseModel):
    Email_Address: Optional[str]
    Confirmed: Optional[str]
    Primary: Optional[str]
    Updated_On: Optional[str]

class EmailAddressesResponse(BaseSnapshotResponse[SnapshotDataItem]):
    pass

# service.py - Fetches and returns data
class EmailAddressesService(BaseDomainService):
    async def fetch_and_store(self, user_id, access_token, ...):
        snapshot = await self.fetch(access_token, DomainEnum.EMAIL_ADDRESSES)
        return {"user_id": user_id, "email_addresses": snapshot}
```

---

## Quick Start (Docker)

```bash
cd linkedin-service
docker-compose up --build
# API at http://localhost:8000
# Swagger at http://localhost:8000/docs
# Frontend at http://localhost:8000/linkedin-service/example_frontend.html
```

## Testing

```bash
# 1. Start the server
uvicorn app.main:app --reload

# 2. Visit frontend
# http://localhost:8000/linkedin-service/example_frontend.html

# Or test via cURL:
# Step 1: Get LinkedIn auth URL
curl http://localhost:8000/api/auth/linkedin/login?user_id=test-user

# Step 2: After OAuth, fetch data
curl -X POST "http://localhost:8000/api/data/collect?user_id=test-user&access_token=YOUR_TOKEN"
```

---

---

