import redis, time, threading, hashlib, json, random

r = redis.Redis(host="localhost", port=6379, decode_responses=True,
                max_connections=500)

LLM_CALLS = 0          # global counter to prove the fix
LLM_LOCK = threading.Lock()
LLM_P99 = 15.0                       # known from your metrics (Day 4 lesson)
LOCK_TTL = int(LLM_P99 * 2)          # 30s — Rule 1
FOLLOWER_TIMEOUT = LOCK_TTL + 5 

def real_llm(prompt: str) -> str:
    """Simulates an LLM call: 2s latency, costs money."""
    global LLM_CALLS
    with LLM_LOCK:
        LLM_CALLS += 1
    time.sleep(15)
    return f"AI answer for: {prompt}"

def cache_key(prompt: str) -> str:
    return f"llm:{hashlib.sha256(prompt.encode()).hexdigest()}"

# ---------- ❌ BROKEN: no lock ----------
def get_answer_broken(prompt: str) -> str:
    key = cache_key(prompt)
    cached = r.get(key)
    if cached:
        return cached
    answer = real_llm(prompt)
    r.set(key, answer, ex=60)
    return answer

# ---------- ✅ FIXED: distributed lock ----------
def get_answer_fixed(prompt: str, timeout: float = 30.0) -> str:
    key = cache_key(prompt)
    lock_key = f"lock:{key}"
    
    # 1. Fast path: cache hit
    cached = r.get(key)
    if cached:
        return cached
    
    # 2. Try to become the leader
    got_lock = r.set(lock_key, "1", nx=True, ex=LOCK_TTL)
    if got_lock:
        try:
            # Double-check: someone may have filled cache while we waited
            cached = r.get(key)
            if cached:
                return cached
            answer = real_llm(prompt)
            r.set(key, answer, ex=60)
            return answer
        finally:
            r.delete(lock_key)          # release lock
    else:
        # 3. We're a follower. Wait for leader to fill cache.
        deadline = time.time() + FOLLOWER_TIMEOUT
        while time.time() < deadline:
            time.sleep(0.1 + random.random() * 0.05)
            cached = r.get(key)
            if cached:
                return cached
        raise TimeoutError("Leader never filled cache")

# ---------- TEST ----------
def hammer(fn, prompt: str, n: int = 100):
    global LLM_CALLS
    LLM_CALLS = 0
    r.delete(cache_key(prompt), f"lock:{cache_key(prompt)}")

    results = []
    def worker():
        results.append(fn(prompt))

    t0 = time.time()
    threads = [threading.Thread(target=worker) for _ in range(n)]
    for t in threads: t.start()
    for t in threads: t.join()
    elapsed = time.time() - t0

    return {
        "users": n,
        "llm_calls": LLM_CALLS,
        "elapsed_s": round(elapsed, 2),
        "unique_answers": len(set(results)),
    }

if __name__ == "__main__":
    prompt = "What is the capital of France?"

    print("🐌 BROKEN (no lock), 100 concurrent users...")
    print(" ", hammer(get_answer_broken, prompt, 100))
    print("  → llm_calls should be ~100 (BAD)\n")

    print("✅ FIXED (SET NX lock), 100 concurrent users...")
    print(" ", hammer(get_answer_fixed, prompt, 100))
    print("  → llm_calls should be 1 (GOOD)")