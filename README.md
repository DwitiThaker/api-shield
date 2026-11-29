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

API Shield supports different rate limits for different subscription plans and endpoints.

Current policies:

| Policy    | Requests |     Window |
| --------- | -------: | ---------: |
| Anonymous |       20 | 60 seconds |
| Free      |       60 | 60 seconds |
| Premium   |      300 | 60 seconds |
| Export    |        5 | 60 seconds |

### Policy Resolution

The policy resolver determines which policy applies to an incoming request.

For example:

```text
Request: GET /api/products
User Plan: Free

Selected Policy: Free
Limit: 60 requests / 60 seconds
```

For an export endpoint:

```text
Request: GET /api/exports
User Plan: Premium

Selected Policy: Export
Limit: 5 requests / 60 seconds
```

The export policy takes precedence over the subscription plan policy.

### Current Implementation Scope

The project currently simulates the user ID and subscription plan.

The active Redis rate-limiting identifier is the client's IP address.

The request context is designed to carry additional information:

- IP address
- User ID
- API key
- Endpoint
- Subscription plan

Actual authentication, user-based Redis counters, and API-key-based enforcement are not implemented.

---

## 6. FastAPI Integration

Rate limiting is integrated into FastAPI using dependencies.

The request passes through the following components:

```text
Incoming HTTP Request
        |
        v
FastAPI Rate-Limit Dependency
        |
        v
RateLimitContext
        |
        v
RateLimitService
        |
        v
Policy Resolver
        |
        v
Redis Fixed Window Limiter
        |
        v
Allow / Reject
```

### Separation of Responsibilities

| Component               | Responsibility                                                |
| ----------------------- | ------------------------------------------------------------- |
| `context.py`            | Holds information about the incoming request                  |
| `dependencies.py`       | Extracts request information and handles HTTP-level rejection |
| `service.py`            | Coordinates rate-limit enforcement                            |
| `policy_resolver.py`    | Selects the applicable policy                                 |
| `policies.py`           | Defines rate-limit configurations                             |
| `redis_fixed_window.py` | Implements Redis-backed Fixed Window                          |
| `redis_client.py`       | Configures the Redis connection                               |

### HTTP 429 Response

When a client exceeds the configured limit, API Shield returns:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 35
```

The `Retry-After` header communicates the remaining time before the current rate-limit window expires.

---

## 7. Concurrency and Testing

Concurrency is an important consideration in distributed rate limiting.

If multiple requests arrive simultaneously, the rate limiter must ensure that they do not incorrectly exceed the configured limit.

API Shield uses asynchronous request handling and Redis atomic operations.

### Two-Instance Shared Counter Test

One of the Redis tests simulates two independent limiter instances sharing the same Redis counter.

Test configuration:

```text
Rate Limit: 10 requests
Window: 60 seconds

Server A: 6 concurrent requests
Server B: 6 concurrent requests

Total: 12 requests
```

Expected result:

```text
Total Allowed:   10
Total Rejected:   2
```

This verifies that separate limiter instances use shared Redis state rather than maintaining independent counters.

### Running Tests

```bash
python -m pytest -v
```

---

## 8. Project Structure

```text
api-shield/
│
├── app/
│   ├── main.py
│   │
│   ├── api/
│   │   └── routes/
│   │
│   ├── core/
│   │
│   ├── rate_limiter/
│   │   ├── algorithms/
│   │   ├── context.py
│   │   ├── dependencies.py
│   │   ├── policies.py
│   │   ├── policy_resolver.py
│   │   ├── redis_client.py
│   │   ├── redis_fixed_window.py
│   │   └── service.py
│   │
│   ├── models/
│   │
├── tests/
│
├── docker-compose.yml
├── Dockerfile
├── requirements.txt
└── README.md
```

---

## 9. Getting Started

### Prerequisites

- Python
- Docker Desktop
- Git

### Step 1: Clone the repository

```bash
git clone <https://github.com/DwitiThaker/api-shield>
cd api-shield
```

### Step 2: Create a virtual environment

```bash
python -m venv .venv
```

Activate it in Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

### Step 3: Install dependencies

```bash
python -m pip install -r requirements.txt
```

### Step 4: Start Redis

```bash
docker compose up -d
```

Verify that Redis is running:

```bash
docker compose ps
```

Test the Redis connection:

```bash
docker exec -it <redis-container-name> redis-cli ping
```

Expected response:

```text
PONG
```

### Step 5: Start the FastAPI application

```bash
uvicorn app.main:app --reload
```

API:

```text
http://127.0.0.1:8000
```

Swagger documentation:

```text
http://127.0.0.1:8000/docs
```

### Step 6: Run tests

```bash
python -m pytest -v
```

---

## 10. Key Engineering Concepts Explored

Through this project, the following backend engineering concepts were explored:

- Rate-limiting algorithms and their trade-offs.
- In-memory versus distributed state.
- Redis counters and expiration.
- Atomic operations using Lua scripts.
- Concurrent asynchronous requests.
- Shared state across application instances.
- Policy-based request enforcement.
- FastAPI dependency injection.
- HTTP 429 responses and retry behaviour.
- Automated testing of concurrency and rate limits.

---

**API Shield**

_A practical backend engineering project exploring rate limiting, distributed state management, Redis, and API protection._
