# Testing the Stateless API

## Quick Start

### 1. Start the Application

```bash
docker-compose up
```

### 2. Test Auth Flow

#### Get Authorization URL

```bash
curl "http://localhost:8000/api/auth/login?user_id=test-user-123"
```

Response:

```json
{
  "auth_url": "https://www.linkedin.com/oauth/v2/authorization?response_type=code&client_id=YOUR_CLIENT_ID&scope=openid%20profile%20email%20w_member_social&redirect_uri=http%3A%2F%2Flocalhost%3A8000%2Fapi%2Fauth%2Fcallback&state=..."
}
```

#### Complete OAuth Flow

1. Open the `auth_url` in your browser
2. Authenticate with LinkedIn
3. LinkedIn redirects you with a code and state
4. The callback automatically returns the token

**Callback Response:**

```json
{
  "user_id": "test-user-123",
  "access_token": "AQVzSEzr...",
  "expires_in": 5184000
}
```

### 3. Fetch All Data

```bash
curl -X POST "http://localhost:8000/api/data/collect?user_id=test-user-123&access_token=AQVzSEzr..."
```

**Response (all 6 domains fetched in parallel):**

```json
{
  "user_id": "test-user-123",
  "timestamp": "2026-01-15T10:30:00.123456",
  "data": {
    "bio": {
      "elements": [...],
      ...
    },
    "skills": {
      "elements": [...],
      ...
    },
    "certifications": {...},
    "educations": {...},
    "occupations": {...},
    "media": {...}
  },
  "errors": {
    "bio": null,
    "skills": null,
    "certifications": null,
    "educations": null,
    "occupations": null,
    "media": null
  },
  "summary": {
    "total_domains": 6,
    "successful": 6,
    "failed": 0
  }
}
```

## API Documentation

Access the interactive API docs:

```
http://localhost:8000/api/docs
```

or

```
http://localhost:8000/api/redoc
```

## Key Points

- **No Database Storage**: Tokens and data are NOT persisted to MongoDB
- **Request-Response Only**: Each request returns data immediately
- **Client Responsibility**: Client must handle token storage and lifetime
- **Parallel Execution**: All 6 domains fetched concurrently (~same time as 1)
- **Error Handling**: Errors per domain are returned, request doesn't fail
- **Stateless**: Multiple API instances can run without coordination

## Debugging

### Check Logs

```bash
docker-compose logs -f api
```



## Architecture Diagram

```
Client
  |
  ├─→ GET /api/auth/login?user_id=X
  |   └─ Returns LinkedIn auth URL
  |
  ├─→ [Redirect to LinkedIn]
  |   └─ User authenticates
  |
  ├─→ GET /api/auth/callback?code=...&state=...
  |   └─ Returns access_token
  |
  └─→ POST /api/data/collect?user_id=X&access_token=TOKEN
      └─ Returns {data, errors, summary}
         (All 6 domains in parallel, nothing stored)
```

## No MongoDB Required

The stateless architecture means:

- ✅ Works without MongoDB
- ✅ No session storage
- ✅ No token persistence
- ✅ No data caching
- ✅ Scales horizontally with no coordination

Docker Compose includes MongoDB for backward compatibility only.
