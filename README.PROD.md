# 🚀 Production Architecture (Event-Driven with Webhooks)

## Overview

**Architecture Pattern**: Event-Driven Webhooks with Real-time Dashboard Monitoring

**Goals**:

- Decouple microservices via webhooks (external backends subscribe to events)
- Enable interested backends to filter events by type
- Real-time flow monitoring via WebSocket dashboard for developers
- Async, scalable, and loosely-coupled microservice ecosystem
- Complete event traceability with trace_id

## Production Architecture Diagram

```
┌────────────────────────────────────────────────────────────────────────────────────────────────┐
│                    EVENT-DRIVEN WEBHOOK ARCHITECTURE                                         │
│                       (Production Environment)                                                │
│                                                                                               │
│  ┌──────────────────┐  ┌──────────────────┐  ┌──────────────────┐                           │
│  │  API Gateway LB  │  │  API Gateway LB  │  │  API Gateway LB  │  (Multi-AZ)             │
│  └────────┬─────────┘  └────────┬─────────┘  └────────┬─────────┘                           │
│           │                     │                     │                                      │
│           └─────────────────────┼─────────────────────┘                                      │
│                                 │                                                             │
│        ┌────────────────────────▼────────────────────────┐                                  │
│        │  FastAPI Auth Service (Stateless, 3x replicas) │                                  │
│        │  - OAuth 2.0 flow                              │                                  │
│        │  - Emit user.authenticated event via webhook   │                                  │
│        │  - Rate limiting, token validation             │                                  │
│        └────────────┬─────────────────────────────────────┘                                │
│                     │                                                                        │
│                     │ Event: user.authenticated {user_id, access_token, trace_id}          │
│                     │ Via: HTTP POST to /webhooks/emit                                      │
│                     ↓                                                                        │
│  ┌─────────────────────────────────────────────────────────────────────────────────────┐   │
│  │              WEBHOOK MANAGER & EVENT ROUTER (Central Hub)                          │   │
│  │                                                                                     │   │
│  │  Responsibilities:                                                                 │   │
│  │  ✓ Receive events from internal services                                           │   │
│  │  ✓ Validate & enrich with trace_id, timestamp                                      │   │
│  │  ✓ Route to subscribed external backends (with filtering)                          │   │
│  │  ✓ Retry failed webhook deliveries (exponential backoff, max 24h)                  │   │
│  │  ✓ Store event in MongoDB event store                                              │   │
│  │  ✓ Emit to Redis streams for real-time dashboard                                   │   │
│  │  ✓ DLQ for failed webhook deliveries                                               │   │
│  │                                                                                     │   │
│  │  Event Subscriptions Registry (Per Backend):                                       │   │
│  │  • Backend A: {urls: [https://...], events: [domain.fetched, data.enriched]}      │   │
│  │  • Backend B: {urls: [...], events: [data.enriched], filter: {score: >0.8}}      │   │
│  │  • Warehouse: {urls: [...], events: [data.enriched, task.completed]}               │   │
│  │  • ML Service: {urls: [...], events: [data.enriched], retry_policy: custom}        │   │
│  │                                                                                     │   │
│  │  Webhook Delivery:                                                                 │   │
│  │  • HTTP POST to subscribed endpoint with full event data + payload                 │   │
│  │  • HMAC-SHA256 signature in X-Webhook-Signature header                             │   │
│  │  • Retry: 5x with exponential backoff (2s, 4s, 8s, 16s, 32s = max 62s)             │   │
│  │  • Timeout: 30s per delivery, with circuit breaker                                 │   │
│  └──────────────┬───────────────────────────────────────┬────────────────────────────┘   │
│                 │                                       │                                 │
│                 │ Emit: domain.fetch.requested         │ Store: Event Log              │
│                 │       domain.fetched                 │ Stream: Redis streams         │
│                 │       domain.validated               │ Broadcast: WebSocket          │
│                 ↓                                       ↓                                 │
│  ┌──────────────────────────────────────────────────────────────────────────────┐         │
│  │  INTERNAL WORKERS (Background Tasks) + MONITORING                            │         │
│  │                                                                               │         │
│  │  ┌────────────────────────────────────┐  ┌─────────────────────────────────┐ │         │
│  │  │ Domain Fetchers (10-20 replicas)  │  │ WebSocket Hub (Real-time)       │ │         │
│  │  │ • Fetch LinkedIn domains          │  │                                  │ │         │
│  │  │ • Emit domain.fetched events      │  │ Broadcasts to dev dashboards:   │ │         │
│  │  │ • Retry: 3x backoff               │  │ • Event type, user_id, status   │ │         │
│  │  │                                    │  │ • Timestamp, trace_id            │ │         │
│  │  │ Validators (5-10 replicas)        │  │ • Duration, metadata             │ │         │
│  │  │ • Schema validation               │  │ • Filter by: user, event_type    │ │         │
│  │  │ • Emit domain.validated events    │  │                                  │ │         │
│  │  │                                    │  │ ┌─────────────────────────────┐ │ │         │
│  │  │ NLP Enrichers (3-5 replicas)      │  │ │ Developer Dashboard (React) │ │ │         │
│  │  │ • Extract entities, skills        │  │ │                             │ │ │         │
│  │  │ • Emit data.enriched events       │  │ │ Features:                   │ │ │         │
│  │  │                                    │  │ │ ✓ Live event stream        │ │ │         │
│  │  │ Completion Handler (2-3 replicas) │  │ │ ✓ Filter by event type     │ │ │         │
│  │  │ • Aggregate results               │  │ │ ✓ Trace tree view          │ │ │         │
│  │  │ • Emit task.completed events      │  │ │ ✓ Performance metrics       │ │ │         │
│  │  │                                    │  │ │ ✓ Error/DLQ alerts        │ │ │         │
│  │  │ All: Listen to Redis streams      │  │ │ ✓ Search by trace_id        │ │ │         │
│  │  │ Pull-based, consumer groups       │  │ │ ✓ Export logs               │ │ │         │
│  │  │ ACK after processing              │  │ │ ✓ Webhook delivery status   │ │ │         │
│  │  └────────────────────────────────────┘  │ └─────────────────────────────┘ │ │         │
│  │                                           │                                  │ │         │
│  │  Redis Streams (Internal):                │                                  │ │         │
│  │  • user.authenticated                    │  Webhook Subscription Mgmt:       │ │         │
│  │  • domain.fetch.requested                │  • Self-service API              │ │         │
│  │  • domain.fetched                        │  • Register/update subscriptions │ │         │
│  │  • domain.validated                      │  • Filter predicates             │ │         │
│  │  • data.enriched                         │  • Retry policies per subscriber │ │         │
│  │  • task.completed                        │  • Verification via HMAC         │ │         │
│  │  • task.failed                           │                                  │ │         │
│  │  → All broadcast via WebSocket            │                                  │ │         │
│  └──────────────────────────────────────────────────────────────────────────────┘         │
│                                                                                               │
│  ┌──────────────────────────────────────────────────────────────────────────────────────┐  │
│  │        EXTERNAL BACKENDS (Subscribe to Webhooks via Self-Service API)               │  │
│  │                                                                                      │  │
│  │  ┌────────────────────────┐  ┌────────────────────────┐  ┌──────────────────────┐  │  │
│  │  │  Backend Service A     │  │  Backend Service B     │  │  Data Warehouse      │  │  │
│  │  │  (Analytics)           │  │  (ML Pipeline)         │  │  (BigQuery)          │  │  │
│  │  │                        │  │                        │  │                      │  │  │
│  │  │  Subscribed to:        │  │  Subscribed to:        │  │  Subscribed to:      │  │  │
│  │  │  - domain.fetched      │  │  - data.enriched       │  │  - data.enriched     │  │  │
│  │  │  - data.enriched       │  │    (with filter:       │  │  - task.completed    │  │  │
│  │  │  - task.completed      │  │     score > 0.8)       │  │                      │  │  │
│  │  │                        │  │                        │  │  Webhook Endpoint:   │  │  │
│  │  │  Webhook Endpoint:     │  │  Webhook Endpoint:     │  │  POST /ingest        │  │  │
│  │  │  POST /events/ingest   │  │  POST /webhooks/data   │  │                      │  │  │
│  │  │                        │  │                        │  │  Process:            │  │  │
│  │  │  Process:              │  │  Process:              │  │  • Validate payload  │  │  │
│  │  │  • Store in local DB   │  │  • Train ML models     │  │  • Normalize         │  │  │
│  │  │  • Generate reports    │  │  • Score predictions   │  │  • Store in DW       │  │  │
│  │  │  • Emit local events   │  │  • Trigger alerts      │  │  • Index             │  │  │
│  │  │  • ACK to webhook mgr  │  │  • Return 200 OK       │  │  • ACK webhook       │  │  │
│  │  └────────────────────────┘  └────────────────────────┘  └──────────────────────┘  │  │
│  │                                                                                      │  │
│  │  Webhook Request Format:                                                            │  │
│  │  POST /webhooks/ingest                                                              │  │
│  │  Headers:                                                                           │  │
│  │    X-Webhook-ID: abc-123                                                            │  │
│  │    X-Webhook-Signature: sha256=xxx...                                               │  │
│  │    X-Delivery-ID: delivery-id                                                       │  │
│  │  Body: {event_type, user_id, data, trace_id, timestamp}                            │  │
│  │                                                                                      │  │
│  │  Backend Response: 200 OK → Event marked as delivered                               │  │
│  │                   4xx     → Event marked as permanent failure, sent to DLQ          │  │
│  │                   5xx/timeout → Retry with backoff                                  │  │
│  └──────────────────────────────────────────────────────────────────────────────────────┘  │
│                                                                                               │
│  ┌──────────────────────────────────────────────────────────────────────────────────────┐  │
│  │        PERSISTENCE LAYER (MongoDB + Redis)                                          │  │
│  │                                                                                      │  │
│  │  MongoDB Collections:                  Redis Structures:                             │  │
│  │  • events (append-only)                • Streams (real-time events)                 │  │
│  │  • webhook_subscriptions               • Cache (tokens, sessions)                   │  │
│  │  • webhook_delivery_log                • DLQ (failed webhooks)                      │  │
│  │    (for retry tracking)                • Idempotency keys                           │  │
│  │  • user_snapshots                      • Rate limits                                │  │
│  │  • dlq_events                          • WebSocket connection state                 │  │
│  │                                                                                      │  │
│  │  Indexing:                                                                          │  │
│  │  • events: {user_id, event_type, trace_id, timestamp}                              │  │
│  │  • webhooks: {backend_id, event_types, active, created_at}                         │  │
│  │  • delivery_log: {webhook_id, status, timestamp, attempt}                          │  │
│  └──────────────────────────────────────────────────────────────────────────────────────┘  │
│                                                                                               │
│  ┌──────────────────────────────────────────────────────────────────────────────────────┐  │
│  │        ELK STACK + MONITORING (Elasticsearch, Logstash, Kibana)                     │  │
│  │                                                                                      │  │
│  │  Elasticsearch:                        Kibana Dashboards:                            │  │
│  │  • All service logs                    • Event flow visualization                    │  │
│  │  • Event traces                        • Webhook delivery status                     │  │
│  │  • Webhook failures                    • DLQ monitoring & alerts                    │  │
│  │  • Error analytics                     • Heatmaps (latency, throughput)              │  │
│  │  • Retention: 30 days                  • Trace viewer (follow trace_id)              │  │
│  │                                                                                      │  │
│  │  Logstash:                                                                          │  │
│  │  • Consumes Redis streams                                                           │  │
│  │  • Parses JSON events & logs                                                        │  │
│  │  • Enriches with context (service, env)                                             │  │
│  │  • Routes to Elasticsearch indices by event_type                                    │  │
│  └──────────────────────────────────────────────────────────────────────────────────────┘  │
│                                                                                               │
└────────────────────────────────────────────────────────────────────────────────────────────────┘
```

## Overview

**Goals**:

- Handle thousands of concurrent users
- Ensure data reliability and traceability
- Support retry, idempotency, and failure recovery
- Scale horizontally
- Add data validation and enrichment (NLP)
- Persistent data backend

## Production Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────────────────────┐
│                         EVENT-DRIVEN ARCHITECTURE                                   │
│                          (Production Environment)                                    │
│                                                                                     │
│  ┌──────────────────┐  ┌──────────────────┐  ┌──────────────────┐                 │
│  │  API Gateway LB  │  │  API Gateway LB  │  │  API Gateway LB  │  (Multi-AZ)   │
│  └────────┬─────────┘  └────────┬─────────┘  └────────┬─────────┘                 │
│           │                     │                     │                            │
│           └─────────────────────┼─────────────────────┘                            │
│                                 │                                                   │
│        ┌────────────────────────▼────────────────────────┐                         │
│        │  FastAPI Auth Service (Stateless, 3x replicas) │                         │
│        │  - OAuth 2.0 flow                              │                         │
│        │  - Emit user.authenticated events              │                         │
│        │  - Rate limiting                               │                         │
│        │  - Token validation                            │                         │
│        └────────────┬─────────────────────────────────────┘                       │
│                     │                                                              │
│                     │ Emit Event: user.authenticated                               │
│                     │ {user_id, access_token, timestamp, trace_id}                │
│                     ↓                                                              │
│  ┌─────────────────────────────────────────────────────────────────────────────┐  │
│  │              REDIS EVENT QUEUE & MESSAGE BUS (Cluster Mode)                 │  │
│  │  ┌──────────────────────────────────────────────────────────────────────┐  │  │
│  │  │  Channels / Streams:                                                 │  │  │
│  │  │  • user.authenticated        (→ Collection Manager)                  │  │  │
│  │  │  • domain.fetch.requested    (→ Domain Fetchers)                    │  │  │
│  │  │  • domain.fetched            (→ Validators)                         │  │  │
│  │  │  • domain.validated          (→ NLP Enrichers)                      │  │  │
│  │  │  • data.enriched             (→ Backend Service)                    │  │  │
│  │  │  • task.completed            (→ Notifications, Analytics)           │  │  │
│  │  │  • task.failed               (→ DLQ, Alerting)                      │  │  │
│  │  │  • Persistence: AOF + RDB snapshots (5m interval)                  │  │  │
│  │  └──────────────────────────────────────────────────────────────────────┘  │  │
│  │                                                                              │  │
│  │  ┌──────────────────────────────────────────────────────────────────────┐  │  │
│  │  │  Dead Letter Queue (Redis Streams)                                   │  │  │
│  │  │  • Failed events storage (TTL: 30 days)                              │  │  │
│  │  │  • Indexed by: user_id, event_type, timestamp                        │  │  │
│  │  │  • Manual retry capability via admin interface                       │  │  │
│  │  │  • Alerting on DLQ arrival (threshold: > 100/min)                    │  │  │
│  │  └──────────────────────────────────────────────────────────────────────┘  │  │
│  │                                                                              │  │
│  │  ┌──────────────────────────────────────────────────────────────────────┐  │  │
│  │  │  Redis Caching Layer (Cluster Mode - Sharded)                        │  │  │
│  │  │  • Access tokens (TTL: token expiry, usually 1h)                     │  │  │
│  │  │  • User session data (TTL: 24h)                                      │  │  │
│  │  │  • Idempotency keys (TTL: 1h) - tracks processed request IDs         │  │  │
│  │  │  • Domain fetch results (TTL: 6h) - per user, per domain             │  │  │
│  │  │  • Rate limit counters (TTL: sliding window, 15m)                    │  │  │
│  │  │  • Circuit breaker state (TTL: 5m) - per external service            │  │  │
│  │  └──────────────────────────────────────────────────────────────────────┘  │  │
│  └──────────────────────────────────────────────────────────────────────────────┘  │
│                                 ▲                                                   │
│                 ┌───────────────┴───────────────┐                                   │
│                 │                               │                                   │
│  ┌──────────────▼────────────────┐  ┌──────────▼──────────────────┐               │
│  │  COLLECTION MANAGER           │  │  BACKGROUND TASKS           │               │
│  │  (Event Orchestrator)          │  │  (Worker Pools - Auto-scale)│               │
│  │                                │  │                            │               │
│  │  Listens to:                   │  │  Pool 1: Domain Fetchers    │               │
│  │  • user.authenticated          │  │  • Subscribes: domain.fetch.requested  │   │
│  │  • domain.fetched (aggregator) │  │  • Fetches from LinkedIn    │               │
│  │                                │  │  • Emits: domain.fetched    │               │
│  │  Responsibilities:             │  │  • Retry: 3x with backoff   │               │
│  │  ✓ Route domains to workers    │  │  • Circuit breaker enabled  │               │
│  │  ✓ Track idempotency (Redis)   │  │  • Max concurrency: 8       │               │
│  │  ✓ Orchestrate event pipeline  │  │  • Replicas: 10-20         │               │
│  │  ✓ Aggregate partial results   │  │                            │               │
│  │  ✓ Handle timeouts             │  │  Pool 2: Validators        │               │
│  │  ✓ Emit to next stage          │  │  • Subscribes: domain.fetched       │      │
│  │  ✓ DLQ on orchestration fail   │  │  • Schema validation       │               │
│  │                                │  │  • Deduplication check     │               │
│  │  Persistence: Redis + NoSQL    │  │  • Emits: domain.validated │               │
│  │  Event Store                   │  │  • Replicas: 5-10          │               │
│  └────────────────────────────────┘  │                            │               │
│                                       │  Pool 3: NLP Enrichers     │               │
│                                       │  • Subscribes: domain.validated      │     │
│                                       │  • Entity extraction       │               │
│                                       │  • Skill normalization     │               │
│                                       │  • Sentiment analysis      │               │
│                                       │  • Emits: data.enriched    │               │
│                                       │  • Replicas: 3-5           │               │
│                                       │                            │               │
│                                       │  Pool 4: Completion Handler│               │
│                                       │  • Subscribes: data.enriched        │      │
│                                       │  • Emit completion event   │               │
│                                       │  • Alert on failures       │               │
│                                       │  • Replicas: 2-3           │               │
│                                       └────────────────────────────┘               │
│                                                                                     │
│  ┌──────────────────────────────────────────────────────────────────────────────┐  │
│  │        NOSQL EVENT STORE (Immutable Event Log - MongoDB Atlas)               │  │
│  │                                                                               │  │
│  │  Collections (Append-Only, Immutable):                                       │  │
│  │                                                                               │  │
│  │  • events (Primary Event Store)                                              │  │
│  │    Events: user.authenticated, domain.fetch.requested, domain.fetched,     │  │
│  │            domain.validated, data.enriched, task.completed, task.failed    │  │
│  │    Indexed: {user_id: 1, event_type: 1, timestamp: 1, trace_id: 1}        │  │
│  │    TTL: Permanent (immutable history for audit & replay)                     │  │
│  │    Sharding: By user_id                                                     │  │
│  │                                                                               │  │
│  │  • idempotency_ledger (Exactly-Once Semantics)                               │  │
│  │    Track: {user_id, request_id, event_id, processed_at}                    │  │
│  │    TTL: 7 days (after which re-processing is allowed)                       │  │
│  │    Indexed: {user_id: 1, request_id: 1}                                     │  │
│  │                                                                               │  │
│  │  • user_snapshots (Current State Materialization)                            │  │
│  │    Latest LinkedIn profile data per user                                     │  │
│  │    Updated by data.enriched events                                           │  │
│  │    TTL: 90 days                                                              │  │
│  │                                                                               │  │
│  │  • dlq_events (Failed Events Log)                                            │  │
│  │    Stored for post-mortems, analysis, and replay                             │  │
│  │    TTL: 30 days                                                              │  │
│  │    Indexed: {user_id: 1, error_type: 1, created_at: 1}                     │  │
│  │                                                                               │  │
│  │  Backup Strategy: Daily snapshots to S3, Point-in-time restore               │  │
│  └──────────────────────────────────────────────────────────────────────────────┘  │
│                                      │                                             │
│                         ┌────────────┴────────────┐                                │
│                         │                         │                                │
│        ┌────────────────▼──────────────┐  ┌────────▼────────────────────────┐    │
│        │  BACKEND DATA SERVICE         │  │  ELK STACK (Logging & Monitor)  │    │
│        │  (Another Microservice)       │  │                                 │    │
│        │                               │  │  Elasticsearch Cluster:         │    │
│        │  Listens to:                  │  │  • Ingests logs via Redis       │    │
│        │  • data.enriched              │  │  • Indexes: logs-*, events-*    │    │
│        │  • task.completed             │  │  • Retention: 30 days (hot)     │    │
│        │  • task.failed                │  │  • Replicas: 2, Shards: 5       │    │
│        │                               │  │                                 │    │
│        │  Responsibilities:            │  │  Logstash:                      │    │
│        │  ✓ Consume enriched events    │  │  • Redis XREAD consumer         │    │
│        │  ✓ Normalize & deduplicate    │  │  • Parses JSON payloads         │    │
│        │  ✓ Store in warehouse DB      │  │  • Enriches with context        │    │
│        │  ✓ API for data access        │  │  • Routes by event_type         │    │
│        │  ✓ Trigger ML/Analytics       │  │                                 │    │
│        │  ✓ Emit to downstream systems │  │  Kibana:                        │    │
│        │                               │  │  • Real-time dashboards         │    │
│        │  State: Eventual consistency  │  │  • Error aggregation            │    │
│        │  (via event sourcing)         │  │  • Performance heatmaps         │    │
│        └───────────────────────────────┘  │  • Distributed trace viewer     │    │
│                                           │  • DLQ monitoring & alerts      │    │
│                                           │  • Custom metrics & anomalies   │    │
│                                           └─────────────────────────────────┘    │
│                                                                                    │
└────────────────────────────────────────────────────────────────────────────────────┘
```

## Webhook-Based Event Flow

```
1. USER AUTHENTICATION EVENT
┌──────────────────────────────────────────────────────────────────────────────┐
│ Frontend: "Login with LinkedIn"                                              │
│ Auth Service: Emits event via POST /webhooks/emit                           │
│ Event: {type: "user.authenticated", user_id, access_token, trace_id}       │
│                                                                              │
│ Webhook Manager:                                                             │
│ → Store in MongoDB event store (append-only)                                │
│ → Check subscriptions: Who wants user.authenticated events?                 │
│ → Emit to Redis stream user.authenticated for internal workers              │
│ → Broadcast to WebSocket: Connected dev dashboards see event                │
│ → For each subscribed external backend:                                     │
│    POST https://backend-a.com/webhooks/ingest                               │
│    Headers: X-Webhook-Signature: sha256=...                                 │
│    Body: {type, user_id, access_token, trace_id, timestamp, ...}           │
│                                                                              │
│ External Backend A:                                                          │
│ → Receive webhook                                                            │
│ → Verify HMAC signature                                                      │
│ → Process event (store in local DB, trigger logic)                          │
│ → Return 200 OK → Webhook marked as delivered                               │
│ → (Or return 5xx → Webhook Manager retries 5x with backoff)                 │
└──────────────────────────────────────────────────────────────────────────────┘

2. DOMAIN FETCHING EVENTS (Parallel, Internal)
┌──────────────────────────────────────────────────────────────────────────────┐
│ Webhook Manager routes user.authenticated to Redis stream                   │
│                                                                              │
│ Collection Manager:                                                          │
│ → Subscribes to Redis stream: user.authenticated                            │
│ → Checks idempotency (Redis)                                                │
│ → Emits 8 events to Redis stream: domain.fetch.requested                    │
│ → Broadcasts to WebSocket dashboard                                         │
│                                                                              │
│ Domain Fetcher Workers:                                                      │
│ → Pull from Redis stream: domain.fetch.requested                            │
│ → Call LinkedIn API                                                          │
│ → Success: Emit domain.fetched event                                        │
│   Event: {type: "domain.fetched", user_id, domain, raw_data, trace_id}     │
│   → Webhook Manager forwards to interested backends via webhook             │
│   → Broadcast to WebSocket                                                  │
│ → Failure: Retry 3x with backoff, then send to DLQ                         │
│   Event: {type: "domain.fetch_failed", user_id, domain, error, trace_id}   │
│   → Webhook Manager: DLQ subscribers notified                               │
│   → Alert in Kibana                                                         │
│                                                                              │
│ Validators:                                                                  │
│ → Pull from Redis stream: domain.fetched                                    │
│ → Validate schema, check duplicates                                          │
│ → Success: Emit domain.validated event                                      │
│   Event: {type: "domain.validated", user_id, domain, validated_data, ...}  │
└──────────────────────────────────────────────────────────────────────────────┘

3. NLP ENRICHMENT EVENTS
┌──────────────────────────────────────────────────────────────────────────────┐
│ NLP Enrichers:                                                               │
│ → Pull from Redis stream: domain.validated                                  │
│ → Extract skills, sentiment, entities                                        │
│ → Emit data.enriched event                                                  │
│   Event: {type: "data.enriched", user_id, domain, enriched_data, ...}      │
│   → Webhook Manager routes to:                                              │
│      - Backend B (subscribed to data.enriched)                              │
│      - Warehouse (subscribed, no filter)                                    │
│      - ML Service (subscribed, filter: score > 0.8)                         │
│   → Each backend receives webhook with event data                           │
└──────────────────────────────────────────────────────────────────────────────┘

4. COMPLETION & BACKEND PROCESSING
┌──────────────────────────────────────────────────────────────────────────────┐
│ Completion Handler:                                                          │
│ → Track all 8 domain.validated events                                       │
│ → Emit task.completed event                                                 │
│   Event: {type: "task.completed", user_id, all_domains_data, ...}          │
│   → Webhooks sent to any subscribed backends                                │
│                                                                              │
│ External Backend B (Warehouse):                                             │
│ → Receives webhooks for: data.enriched, task.completed                      │
│ → Stores in warehouse DB                                                    │
│ → Returns 200 OK → Marked as delivered                                      │
│                                                                              │
│ All events immutable in MongoDB event store (audit trail)                   │
│ All webhooks tracked in webhook_delivery_log (for retry/monitoring)         │
└──────────────────────────────────────────────────────────────────────────────┘

5. REAL-TIME DEVELOPER DASHBOARD (WebSocket)
┌──────────────────────────────────────────────────────────────────────────────┐
│ Developer opens: https://linkedindma.com/dashboard                          │
│                                                                              │
│ WebSocket Connection (auto-connect to /ws/events):                          │
│ → Webhook Manager broadcasts all events via WebSocket                       │
│ → Dashboard filters by:                                                      │
│    - User ID                                                                │
│    - Event type                                                              │
│    - Status (success, failure, pending)                                     │
│    - Time range                                                              │
│                                                                              │
│ Real-time Display:                                                           │
│ ┌────────────────────────────────────────────────┐                          │
│ │ Trace ID: abc-123-def                          │                          │
│ │ User: user-456                                 │                          │
│ │                                                 │                          │
│ │ ┌─ user.authenticated ──────────────────────┐ │                          │
│ │ │ ✓ Status: SUCCESS                         │ │                          │
│ │ │ ⏱ Duration: 2.1s                          │ │                          │
│ │ │ 🔗 Webhooks sent to: 3 backends           │ │                          │
│ │ └──────────────────────────────────────────┘ │                          │
│ │      ↓                                         │                          │
│ │ ┌─ domain.fetch.requested (8x) ────────────┐ │                          │
│ │ │ ✓ 6 succeeded                            │ │                          │
│ │ │ ✗ 2 failed (bio, media)                  │ │                          │
│ │ │ 🔄 Retrying... (attempt 2/3)             │ │                          │
│ │ └──────────────────────────────────────────┘ │                          │
│ │      ↓                                         │                          │
│ │ ┌─ domain.validated (6x) ───────────────────┐ │                          │
│ │ │ ✓ All passed                              │ │                          │
│ │ └──────────────────────────────────────────┘ │                          │
│ │      ↓                                         │                          │
│ │ ┌─ data.enriched (6x) ──────────────────────┐ │                          │
│ │ │ ✓ All enriched                            │ │                          │
│ │ │ 🔗 Webhooks: Warehouse ✓, Backend B ✓     │ │                          │
│ │ └──────────────────────────────────────────┘ │                          │
│ │      ↓                                         │                          │
│ │ ┌─ task.completed ──────────────────────────┐ │                          │
│ │ │ ✓ Status: PARTIAL_SUCCESS                 │ │                          │
│ │ │ ⏱ Total Duration: 18.5s                   │ │                          │
│ │ └──────────────────────────────────────────┘ │                          │
│ │                                                 │                          │
│ │ [Export Log] [View Webhook Details]            │                          │
│ └────────────────────────────────────────────────┘                          │
│                                                                              │
│ Dashboard also shows:                                                        │
│ • Webhook delivery status (Backend A: 3/3 delivered, Backend B: 2/2)        │
│ • DLQ events (if any)                                                       │
│ • Performance metrics (avg latency, throughput)                             │
│ • Error aggregation                                                         │
└──────────────────────────────────────────────────────────────────────────────┘
```

## Key Architecture Principles

### 1. **Webhook-Based Event Delivery**

- Internal services emit events via HTTP POST to webhook manager
- External backends subscribe via API, receive webhooks with full event data
- Signature verification (HMAC-SHA256) for security
- Automatic retry with exponential backoff (5 attempts, max 24h)

### 2. **Dual Event Transport**

- **Internal**: Redis Streams (low-latency, ordered by partition)
- **External**: Webhooks (HTTP POST, decoupled backends)
- **Dashboard**: WebSocket (real-time updates to dev UI)

### 3. **Event Filtering & Subscription**

- Backends subscribe to specific event types
- Optional filter predicates (e.g., enriched_score > 0.8)
- Self-service subscription API (no code deployment needed)
- Per-backend retry policies

### 4. **NoSQL Event Store (MongoDB)**

- Append-only immutable event log
- Complete audit trail: type, user_id, trace_id, timestamp
- Enables event sourcing, replay, debugging
- Sharded by user_id

### 5. **Real-Time Developer Dashboard**

- WebSocket connection to live event stream
- Filter by user, event type, status, time range
- Trace tree visualization (follow one trace_id through all events)
- Webhook delivery status per backend
- Export logs, search capabilities

### 6. **Background Workers (Pull-Based)**

- Workers subscribe to Redis streams
- Consumer groups for automatic redelivery
- ACK after successful processing
- Scales independently

---

## Failure & Recovery Scenarios

| Scenario                    | Handling                                                                        |
| --------------------------- | ------------------------------------------------------------------------------- |
| **Webhook delivery fails**  | Retry 5x with exponential backoff, send to DLQ after max retries                |
| **Backend times out (5xx)** | Automatic retry with backoff, circuit breaker after 3 consecutive failures      |
| **Domain fetch timeout**    | Worker retries 3x, then sends to DLQ (visible in dashboard)                     |
| **Partial data**            | Collection Manager waits, aggregates partial, marks task as PARTIAL_SUCCESS     |
| **Worker crash**            | Event stays in Redis stream, auto-redelivered to next worker via consumer group |
| **Redis down**              | Graceful degradation: events queued in MongoDB temporarily                      |

---

## Developer Dashboard Features

```
Real-Time Monitoring:
✓ Live event stream (filters: user, event type, status)
✓ Trace tree (follow request through all events via trace_id)
✓ Performance metrics (latency, throughput, error rate)
✓ Webhook delivery status (success/failure per backend per event)
✓ DLQ monitoring (failed events, retry options)
✓ Error analytics (aggregated by type, service)
✓ Search by trace_id, user_id, event type
✓ Export event logs (JSON, CSV)
✓ Alert configuration (Kibana integration)
```

---

## Webhook Subscription Management (Self-Service API)

```
POST /api/webhooks/subscriptions
{
  "backend_id": "backend-a",
  "webhook_urls": ["https://backend-a.com/webhooks/ingest"],
  "event_types": ["domain.fetched", "data.enriched"],
  "filter": {                        // Optional
    "enriched_score": {">": 0.8}
  },
  "retry_policy": {                  // Optional, defaults to exponential backoff
    "max_attempts": 5,
    "initial_delay_ms": 1000,
    "max_delay_ms": 60000
  },
  "signature_secret": "<generated>"  // HMAC secret for webhook verification
}

GET /api/webhooks/subscriptions/{backend_id}
  → Returns subscription details, delivery status, recent events

DELETE /api/webhooks/subscriptions/{backend_id}
  → Unsubscribe backend
```

## Implementation Considerations

### Tech Stack Summary

| Layer               | Technology                     | Purpose                                    |
| ------------------- | ------------------------------ | ------------------------------------------ |
| **API Layer**       | FastAPI (Python)               | Stateless, non-blocking OAuth              |
| **Event Queue**     | Redis Streams                  | Low-latency, persistent, clusterable       |
| **Event Store**     | MongoDB Atlas                  | Immutable log, event sourcing              |
| **Caching**         | Redis Cluster                  | Tokens, sessions, rate limits, idempotency |
| **Logging**         | ELK Stack                      | Elasticsearch + Logstash + Kibana          |
| **Workers**         | Python async + Consumer groups | Pull-based event processing                |
| **Backend Service** | Microservice (independent)     | Data normalization & warehouse             |
| **Orchestration**   | Kubernetes                     | Auto-scaling, resilience                   |

## Frontend Example

See [example_frontend.html](example_frontend.html) for a minimal client that performs login, captures token, and fetches data.

## License

MIT License. See `LICENSE`.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Small, focused PRs with clear testing notes are welcome.
