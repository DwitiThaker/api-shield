# API Shield

**A configurable API rate-limiting service built with Python, FastAPI, and Redis.**

API Shield explores different rate-limiting algorithms and demonstrates how to enforce request limits in a distributed application.

The project covers in-memory rate-limiting algorithms, Redis-backed distributed rate limiting, configurable policies, concurrent request handling, and API-level enforcement.

---

## 1. Project Overview

Rate limiting controls how frequently a client can access an API within a specified time period.

For example, an API might allow a client to make 60 requests per minute. Once the client exceeds that limit, subsequent requests are rejected until the applicable rate-limit window allows them again.

Rate limiting helps to:

- Protect APIs from excessive traffic.
- Prevent accidental or intentional request flooding.
- Control resource consumption.
- Apply different usage limits to different subscription plans.
- Protect expensive operations with stricter limits.

API Shield explores these requirements through different algorithms and storage approaches.

## 2. Technology Stack

| Technology     | Purpose                                      |
| -------------- | -------------------------------------------- |
| Python         | Backend implementation                       |
| FastAPI        | API framework and dependency injection       |
| Redis          | Shared rate-limit counter storage            |
| Redis Lua      | Atomic counter operations                    |
| Docker Compose | Running Redis locally                        |
| Pytest         | Automated testing                            |
| asyncio        | Asynchronous and concurrent request handling |

## 3. Rate-Limiting Algorithms

The project implements three algorithms using in-memory storage and implements Fixed Window again using Redis.

### 3.1 Fixed Window Counter

**Implementation: In-memory and Redis-backed**

Fixed Window divides time into fixed-duration intervals.

For example, with a limit of 5 requests per 60 seconds:

- The first 5 requests are allowed.
- The 6th request is rejected.
- The counter expires after the window duration.
- A new window starts with a fresh counter.

Example:

```text
Window 1: 12:00:00 - 12:01:00

Request 1  -> Allowed
Request 2  -> Allowed
Request 3  -> Allowed
Request 4  -> Allowed
Request 5  -> Allowed
Request 6  -> Rejected

Window 2: 12:01:00 - 12:02:00

Request 1  -> Allowed
```

**Advantages**

- Simple to understand and implement.
- Low memory consumption.
- Efficient counter operations.

**Limitations**

- Can allow a burst of requests around a window boundary.
- Requests near the end of one window and beginning of the next can effectively exceed the intended rolling-period limit.

**Why we implemented it:** It provides a simple baseline for understanding counters, expiration, and rate-limit enforcement.

### 3.2 Sliding Window Log

**Implementation: In-memory**

Sliding Window Log maintains the timestamp of each incoming request.

Instead of resetting a counter at fixed boundaries, it considers the requests made during the previous time interval.

For example, with a limit of 5 requests per 60 seconds:

1. Store the timestamp of every request.
2. When a new request arrives, remove timestamps older than 60 seconds.
3. Count the remaining timestamps.
4. Allow the request if the count is below the configured limit.
5. Otherwise, reject it.

Example:

```text
Current time: 12:01:30

Request timestamps:

12:00:10
12:00:35
12:00:50
12:01:05
12:01:20

All five requests are within the last 60 seconds.

Next request -> Rejected
```

**Advantages**

- Accurate rolling-window enforcement.
- Avoids the boundary-burst problem of Fixed Window.

**Limitations**

- Stores individual request timestamps.
- Memory consumption increases with request volume.
- Requires removing expired timestamps.

**Why we implemented it:** To understand how a rolling time window differs from a fixed time window and how accuracy affects storage requirements.

### 3.3 Sliding Window Counter

**Implementation: In-memory**

Sliding Window Counter combines the previous fixed window's count and the current window's count.

It estimates how many requests occurred in the most recent rolling time interval by weighting the previous window's count according to how much of that window overlaps the interval.

The calculation is:

```text
Estimated Requests =
    Previous Window Count × Previous Window Weight
    + Current Window Count
```

For example:

- Previous window count: 40
- Current window count: 20
- Current window progress: 25%
- Previous window weight: 75%

Calculation:

```text
Estimated Requests = (40 × 0.75) + 20

                   = 50
```

If the configured limit is 60, the next request can be allowed.

**Advantages**

- More memory-efficient than Sliding Window Log.
- Reduces boundary-burst problems.
- Uses simple counter-based storage.

**Limitations**

- It is an approximation, not an exact request count.
- Accuracy depends on the distribution of requests within the previous window.

**Why we implemented it:** To understand the trade-off between the accuracy of Sliding Window Log and the efficiency of Fixed Window.

---

## 4. Redis-Based Distributed Rate Limiting

### Why Redis?

An in-memory rate limiter works well for a single application instance.

However, consider an application running on two servers:

```text
             Incoming Requests
                    |
             Load Balancer
               /       \
              /         \
         Server A     Server B
             |            |
        Local Counter  Local Counter
```

Suppose the configured limit is 10 requests.

- Server A receives 6 requests.
- Server B receives 6 requests.
- Each server maintains its own counter.
- Both servers may allow all 6 requests.

The client has now made 12 requests, exceeding the intended limit.

The problem is that the counters are not shared.

### Shared Redis Storage

API Shield uses Redis to maintain a shared counter.

```text
             Incoming Requests
                    |
             Load Balancer
               /       \
              /         \
         Server A     Server B
              \         /
               \       /
                 Redis
              Shared Counter
```

Both application instances access the same Redis counter.

This ensures that requests are evaluated against shared state rather than independent application memory.

### Redis Fixed Window Implementation

The Redis-backed implementation uses:

- Redis `INCR` to increment the request counter.
- Redis `EXPIRE` to assign the window expiration.
- Redis Lua scripting to execute the counter increment and initial expiration assignment atomically.
- Redis TTL to determine the remaining window duration when a request is rejected.

The counter follows this general flow:

```text
Incoming Request
       |
       v
Increment Redis Counter
       |
       v
Is this the first request?
       |
       +---- Yes ----> Set Expiration
       |
       v
Compare Counter with Limit
       |
       +---- Within Limit ----> Allow
       |
       +---- Exceeded --------> Reject
```

The Lua script makes the increment and initial expiration assignment one atomic Redis operation.

**Important:** Redis-backed Fixed Window is implemented. The Sliding Window algorithms currently use in-memory storage; they have not been converted to Redis.

---

## 5. Configurable Rate-Limit Policies

API Shield uses configurable policies to apply different request limits to different subscription plans and endpoints.

### Current Policies

| Policy    | Requests |     Window | Redis Failure Behaviour |
| --------- | -------: | ---------: | ----------------------- |
| Anonymous |       20 | 60 seconds | Fail open               |
| Free      |       60 | 60 seconds | Fail open               |
| Premium   |      300 | 60 seconds | Fail closed             |
| Export    |        5 | 60 seconds | Fail closed             |

### Policy Resolution

The policy resolver selects the applicable policy based on the request endpoint and user plan.

Endpoint-specific policies take priority over subscription-plan policies.

For example:

```text
Request: GET /api/exports
User Plan: Premium

Selected Policy: Export
Limit: 5 requests / 60 seconds
```

### Request Identity

The rate-limiting context carries:

- Client IP address
- User ID
- API key
- Endpoint
- Subscription plan

The service supports selecting a user-based identifier when an authenticated user ID is available, otherwise falling back to the client's IP address.

**Current limitation:** Authentication middleware is not yet implemented. User ID and subscription-plan values must be populated by an upstream authentication component before authenticated identity-based enforcement can be used.

API-key-based enforcement is also not implemented.

## 6. FastAPI Integration

API Shield integrates rate limiting into FastAPI using a reusable dependency.

### Request Lifecycle

When a request reaches a protected endpoint:

1. FastAPI executes the `rate_limit` dependency.
2. The dependency extracts request context, including the client IP, user ID, endpoint, and subscription plan.
3. `RateLimitService` resolves the applicable rate-limit policy.
4. The service selects the corresponding Redis-backed rate limiter.
5. Redis executes an atomic Lua script to update the request counter and retrieve the remaining window TTL.
6. The service determines whether the request is allowed.

If the request exceeds its configured limit, the dependency raises an HTTP `429 Too Many Requests` response.

### Response Headers

Successful requests include rate-limit metadata:

| Header                  | Description                                    |
| ----------------------- | ---------------------------------------------- |
| `X-RateLimit-Limit`     | Maximum requests allowed in the current window |
| `X-RateLimit-Remaining` | Requests remaining in the current window       |

Rejected requests additionally include:

| Header        | Description                     |
| ------------- | ------------------------------- |
| `Retry-After` | Seconds to wait before retrying |

When Redis is unavailable and the policy uses fail-open behaviour, the remaining request count is unknown. In this case, `X-RateLimit-Remaining` is omitted rather than reporting an inaccurate value.

### Redis Failure Handling

API Shield supports two failure strategies:

- **Fail open:** Requests are allowed when Redis is unavailable.
- **Fail closed:** Requests are rejected when Redis is unavailable.

The behaviour is configured per rate-limit policy.

### Protected Endpoints

Rate limiting is applied through FastAPI's dependency mechanism:

```python
@app.get("/api/products", dependencies=[Depends(rate_limit)])
async def get_products():
    return {"message": "Products retrieved successfully"}
```

This keeps rate-limiting logic separate from individual endpoint implementations.

## 7. Concurrency and Testing

API Shield includes tests covering rate-limit behaviour, Redis coordination, failure handling, and FastAPI integration.

### Shared Redis State

The Redis integration test creates two independent rate-limiter instances that share the same Redis backend.

Both instances process concurrent requests from the same client identity.

With a configured limit of 10 requests, the test verifies that:

- Exactly 10 requests are allowed.
- Subsequent requests are rejected.
- Both instances observe the same rate-limit counter.

This demonstrates atomic counter updates and shared rate-limit state across independent limiter instances.

### Failure-Policy Tests

Tests simulate Redis connection failures and verify both configured behaviours:

- Fail-open policies allow requests when Redis is unavailable.
- Fail-closed policies reject requests when Redis is unavailable.

### Identity Tests

Tests verify that the service constructs different client identifiers depending on the available request identity:

- Authenticated user: `user:{user_id}`
- Anonymous client: `ip:{ip_address}`

### HTTP Response Tests

Tests verify that FastAPI responses expose the expected rate-limit headers, including:

- `X-RateLimit-Limit`
- `X-RateLimit-Remaining`
- `Retry-After`

They also verify that the remaining-request header is omitted when its value is unknown.

### Test Execution

Run the test suite with:

```bash
pytest
```

The test suite currently contains 23 passing tests.

## 8. Project Structure

```text
api-shield/
│
├── app/
│   ├── main.py
│   │
│   └── rate_limiter/
│       ├── context.py
│       ├── dependencies.py
│       ├── fixed_window.py
│       ├── policies.py
│       ├── policy_resolver.py
│       ├── redis_client.py
│       ├── redis_fixed_window.py
│       ├── service.py
│       ├── sliding_window_counter.py
│       └── sliding_window_log.py
│
└── tests/
    ├── test_fixed_window.py
    ├── test_policy_resolver.py
    ├── test_rate_limit_headers.py
    ├── test_rate_limit_identity.py
    ├── test_redis_failure_policy.py
    ├── test_redis_fixed_window.py
    ├── test_sliding_window_counter.py
    └── test_sliding_window_log.py
```

### Key Module Responsibilities

| Module                      | Responsibility                                      |
| --------------------------- | --------------------------------------------------- |
| `context.py`                | Defines request context                             |
| `dependencies.py`           | Integrates rate limiting with FastAPI               |
| `policies.py`               | Defines configurable rate-limit policies            |
| `policy_resolver.py`        | Selects the applicable policy                       |
| `service.py`                | Coordinates policy resolution and limiter selection |
| `redis_fixed_window.py`     | Implements Redis-backed fixed-window limiting       |
| `redis_client.py`           | Configures the Redis client                         |
| `fixed_window.py`           | In-memory fixed-window algorithm                    |
| `sliding_window_log.py`     | In-memory sliding-window log algorithm              |
| `sliding_window_counter.py` | In-memory sliding-window counter algorithm          |

The `tests/` directory contains unit tests, Redis integration tests, failure-policy tests, identity tests, and FastAPI response-header tests.

## 9. Getting Started

### Prerequisites

- Python 3.11+
- Redis server
- Git

### 1. Clone the Repository

```bash
git clone https://github.com/DwitiThaker/api-shield.git
cd api-shield
```

### 2. Create a Virtual Environment

**Windows:**

```powershell
python -m venv .venv
.venv\Scripts\activate
```

**macOS / Linux:**

```bash
python -m venv .venv
source .venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Start Redis

Make sure a Redis server is running and accessible at the host and port configured in `app/rate_limiter/redis_client.py`.

Default configuration:

```text
Host: localhost
Port: 6379
```

### 5. Run the Application

```bash
uvicorn app.main:app --reload
```

The API will be available at:

```text
http://127.0.0.1:8000
```

FastAPI interactive documentation:

```text
http://127.0.0.1:8000/docs
```

### 6. Run Tests

```bash
pytest
```

## 10. Key Engineering Concepts Explored

Building API Shield involved exploring several backend engineering concepts:

- **Rate-Limiting Algorithms:** Understanding the trade-offs between Fixed Window, Sliding Window Log, and Sliding Window Counter algorithms.
- **Atomic Redis Operations:** Using Redis Lua scripting to perform counter updates and expiry management atomically.
- **Shared State:** Coordinating rate limits across independent application instances through a shared Redis backend.
- **Policy-Based Design:** Separating rate-limit configuration from enforcement logic and resolving policies based on endpoint and subscription plan.
- **Failure Handling:** Exploring fail-open and fail-closed strategies when Redis becomes unavailable.
- **Request Identity:** Designing rate-limit keys around authenticated user IDs, with IP-based fallback for anonymous clients.
- **Asynchronous Backend Operations:** Working with asynchronous Redis operations and connection and socket timeouts.
- **Testing Distributed Behaviour:** Testing concurrent requests, shared counters, failure scenarios, identity resolution, and HTTP response headers.
- **FastAPI Dependency Injection:** Integrating reusable rate-limiting logic into protected endpoints without coupling it to endpoint implementations.

The project helped me understand how algorithm selection, shared state, failure policies, and request identity affect the design of backend infrastructure.
