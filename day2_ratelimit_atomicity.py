import redis,time,threading

r = redis.Redis(host='localhost', port=6379, decode_responses=True,
                max_connections=500,       # <-- raise the ceiling
                # socket_timeout=5,
                # socket_connect_timeout=2,
                )

LIMIT = 5  # Max requests 
WINDOW = 10  # Time window in seconds

def rate_limit_broken(user:str) -> bool:
    """Broken rate limiting function that may allow more than LIMIT requests."""
    key = f"rl_broken:{user}"
    count = int(r.get(key) or 0)

    if count >= LIMIT:
        return False  # Limit exceeded

    r.set(key, count + 1)
    r.expire(key, WINDOW)
    return True  # Allowed

def rate_limit_atomic(user:str) -> bool:
    """Atomic rate limiting function that ensures no more than LIMIT requests."""
    key = f"rl:{user}"
    count = r.incr(key)  # Atomically increment the count
    if count == 1:
        r.expire(key, WINDOW)  # Set expiration only on first increment
    return count <= LIMIT  # Allowed if count is within limit    

# def rate_limit_atomic_v2(user: str):
#     key = f"rl:{user}"
#     count = r.incr(key)
#     if count == 1:
#         r.expire(key, WINDOW)
#     if count <= LIMIT:
#         return {"allowed": True, "remaining": LIMIT - count}
#     return {"allowed": False, "retry_after": r.ttl(key)}

def hammer(fn, user, n=200):
    """Hammer the rate limiting function with n requests."""
    r.delete(f"rl:{user}", f"rl_broken:{user}")
    results = []
    def worker():
        results.append(fn(user))
    threads = [threading.Thread(target=worker) for _ in range(n)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    allowed = sum(results)
    return allowed, n - allowed    

if __name__ == "__main__":
    print("Testing BROKEN rate limiter (limit=5)...")
    ok, blocked = hammer(rate_limit_broken, "alice")
    print(f"  Allowed: {ok}  Blocked: {blocked}   ← should be 5/15, likely wrong")

    print("\nTesting ATOMIC rate limiter (limit=5)...")
    ok, blocked = hammer(rate_limit_atomic, "bob")
    print(f"  Allowed: {ok}  Blocked: {blocked}   ← should be 5/15")


    # print("\nTesting ATOMIC rate limiter v2 (limit=5)...")
    # ok, blocked = hammer(rate_limit_atomic_v2, "charlie")
    # print(f"  Allowed: {ok}  Blocked: {blocked}   ← should be 5/15")