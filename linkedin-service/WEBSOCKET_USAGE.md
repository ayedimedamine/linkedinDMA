# WebSocket Endpoint Usage

## New WebSocket Endpoint: `/data/ws/fetch/{user_id}`

This endpoint fetches all 6 LinkedIn domains in parallel and streams real-time status updates.

### How It Works

1. **Client connects** to WebSocket: `ws://localhost:8000/data/ws/fetch/{user_id}`
2. **Client sends** access token: `{"access_token": "your_token_here"}`
3. **Server starts** fetching all 6 domains in parallel
4. **Server streams** real-time updates for each domain:
   - `started` - Domain fetch started
   - `completed` - Domain fetch successful (includes data)
   - `failed` - Domain fetch failed (includes error)
5. **Server sends** final summary when all domains complete

### Message Types

#### Client → Server

```json
{
  "access_token": "your_linkedin_access_token"
}
```

#### Server → Client

**All Started**

```json
{
  "status": "all_started",
  "domains": [
    "bio",
    "skills",
    "certifications",
    "educations",
    "occupations",
    "media"
  ],
  "timestamp": "2026-01-03T10:00:00.000Z"
}
```

**Domain Started**

```json
{
  "domain": "bio",
  "status": "started",
  "timestamp": "2026-01-03T10:00:00.100Z"
}
```

**Domain Completed (Success)**

```json
{
  "domain": "bio",
  "status": "completed",
  "data": {
    "headline": "Software Engineer",
    "summary": "...",
    ...
  },
  "timestamp": "2026-01-03T10:00:02.500Z"
}
```

**Domain Failed**

```json
{
  "domain": "skills",
  "status": "failed",
  "error": "Rate limit exceeded",
  "timestamp": "2026-01-03T10:00:03.200Z"
}
```

**All Completed (Summary)**

```json
{
  "status": "all_completed",
  "summary": {
    "total_domains": 6,
    "successful": 5,
    "failed": 1,
    "results": {
      "bio": {...},
      "certifications": {...},
      ...
    },
    "errors": {
      "skills": "Rate limit exceeded"
    }
  },
  "timestamp": "2026-01-03T10:00:05.000Z"
}
```

### Testing with the HTML Client

1. Start the service:

   ```bash
   docker-compose up
   ```

2. Open `test_websocket.html` in your browser

3. Enter:

   - LinkedIn User ID (e.g., `linkedin_user_123`)
   - Access Token

4. Click "Start Fetching All Domains"

5. Watch real-time updates as each domain is fetched

### Testing with JavaScript

```javascript
const ws = new WebSocket("ws://localhost:8000/data/ws/fetch/linkedin_user_123");

ws.onopen = () => {
  console.log("Connected");
  ws.send(
    JSON.stringify({
      access_token: "your_access_token",
    })
  );
};

ws.onmessage = (event) => {
  const message = JSON.parse(event.data);
  console.log("Received:", message);

  if (message.status === "all_completed") {
    console.log("All domains fetched!");
    console.log("Results:", message.summary.results);
    console.log("Errors:", message.summary.errors);
  }
};

ws.onerror = (error) => {
  console.error("WebSocket error:", error);
};

ws.onclose = () => {
  console.log("Disconnected");
};
```

### Testing with Python

```python
import asyncio
import websockets
import json

async def fetch_linkedin_data():
    uri = "ws://localhost:8000/data/ws/fetch/linkedin_user_123"

    async with websockets.connect(uri) as websocket:
        # Send access token
        await websocket.send(json.dumps({
            "access_token": "your_access_token"
        }))

        # Receive messages
        async for message in websocket:
            data = json.loads(message)
            print(f"Received: {data['status']}")

            if data.get('domain'):
                print(f"  Domain: {data['domain']}")
                if data['status'] == 'completed':
                    print(f"  Data: {data['data']}")
                elif data['status'] == 'failed':
                    print(f"  Error: {data['error']}")

            if data['status'] == 'all_completed':
                print(f"Summary: {data['summary']}")
                break

asyncio.run(fetch_linkedin_data())
```

### Features

✅ **Real-time updates** - Get instant feedback as each domain is fetched  
✅ **Parallel processing** - All 6 domains fetch simultaneously  
✅ **Error handling** - Failed domains don't block others  
✅ **Complete data** - Successful fetches include full domain data  
✅ **Summary** - Final message includes aggregated results and errors  
✅ **Timestamps** - All messages include ISO8601 timestamps

### Error Handling

The endpoint handles:

- Missing or invalid access token
- Individual domain fetch failures (sent as failed status)
- WebSocket disconnection
- JSON parsing errors

Failed domains are reported individually and don't stop other domains from fetching.
