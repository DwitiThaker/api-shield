# API Shield — Concepts Explained

A question-led guide to the backend concepts explored in this project.

## Rate Limiting Fundamentals

**1. What happens when a client sends too many API requests?**

Rate Limiting restricts how many requests a client can make within a defined period.

**2. What if we reset the request count after a fixed duration?**

Fixed Window counts requests in fixed time intervals and rejects requests beyond the limit.

**3. What if we need to track the exact time of each request?**

Sliding Window Log stores request timestamps and removes entries outside the rolling time window.

**4. What if storing every timestamp becomes expensive?**

Sliding Window Counter estimates usage using counts from the current and previous windows.

## Redis and Distributed Systems

**5. What if multiple application servers need to share request counts?**

Redis provides shared counter storage instead of separate in-memory counters.

**6. What if two requests update the same counter simultaneously?**

Atomic operations prevent concurrent requests from corrupting the counter; our Redis Lua script combines increment and initial expiry assignment.

**7. Why should a rate-limit counter expire automatically?**

TTL (Time to Live) lets Redis remove expired counters without manual cleanup.

**8. Why use asynchronous Redis operations?**

Async operations let the application handle other work while waiting for Redis responses.

**9. What if Redis takes too long to respond?**

Connection and socket timeouts prevent the application from waiting indefinitely.

## Policies and Request Identity

**10. Should every user receive the same request limit?**

Rate-Limit Policies define different limits for anonymous, free, premium and export requests.

**11. What if an endpoint needs a stricter limit than a user's plan?**

Endpoint-Specific Policies override the general plan policy; our export endpoint uses this approach.

**12. How do we identify whose requests we are counting?**

Request Identity uses an authenticated user ID when available, otherwise the client's IP address.

**13. What if two users share the same public IP address?**

User-based keys can distinguish authenticated users; IP-based fallback may group people behind the same network.

**14. Why separate the request context from the rate limiter?**

A Request Context carries identity and endpoint information without coupling the limiter to FastAPI's Request object.

**15. Why keep policy configuration immutable?**

A frozen dataclass prevents accidental runtime changes to configured rate-limit policies.

**16. Why separate policy resolution from execution?**

A Policy Resolver selects the applicable policy, while the Rate-Limit Service executes it.

## Failure Handling and API Behaviour

**17. What if Redis becomes unavailable?**

Fail-Open allows requests to continue; Fail-Closed rejects them when the rate-limit check fails.

**18. How does a client know its remaining request allowance?**

Rate-Limit Headers communicate the configured limit and remaining requests when known.

**19. What happens when a client exceeds its limit?**

HTTP 429 — Too Many Requests — rejects the request; Retry-After tells the client when to retry.

**20. How does FastAPI apply rate limiting before an endpoint runs?**

Dependency Injection lets us enforce the rate-limit check before executing the endpoint handler.

**21. Why use separate modules for different responsibilities?**

Separation of Responsibilities keeps algorithms, policies, Redis operations and HTTP integration independently manageable.

## Testing and Engineering

**22. How do we know separate limiter instances share the same counter?**

Redis concurrency tests use independent limiter instances and simultaneous requests to verify shared enforcement.

**23. How do we test Redis failures without depending on a real outage?**

Mocking Redis errors lets us verify both fail-open and fail-closed behaviour.

**24. Why test request identity separately?**

Identity tests verify that authenticated users and anonymous clients produce the expected client keys.

**25. Why test HTTP response headers?**

Header tests verify the information returned for allowed requests, rejected requests and unknown remaining counts.

**26. Why test each rate-limiting algorithm independently?**

Algorithm tests verify its counting behaviour and help compare the trade-offs between approaches.

---

## How Real Companies Use Rate Limiting

**27. How does GitHub protect its APIs from excessive usage?**

GitHub documents primary and secondary rate limits, including controls on concurrent requests and endpoint usage.

Reference: [GitHub REST API rate limits](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api).

**28. How does Cloudflare protect applications from abusive traffic?**

Cloudflare provides configurable rate-limiting rules to control excessive traffic and help prevent credential-stuffing attacks.

Reference: [Cloudflare rate-limiting best practices](https://developers.cloudflare.com/waf/rate-limiting-rules/best-practices/).

---

## Project Implementation Scope

- **Implemented:** Redis Fixed Window, Lua-based atomic counter update, TTL, configurable policies, policy resolution, request identity fallback, fail-open/fail-closed handling, timeouts, FastAPI integration and response headers.
- **Explored and tested separately:** In-memory Fixed Window, Sliding Window Log and Sliding Window Counter.
- **Not yet implemented:** Authentication middleware, API-key-based identity, trusted-proxy IP resolution and Redis application lifecycle management.

**Test status:** 23 tests passed in the last test run reported during development.
