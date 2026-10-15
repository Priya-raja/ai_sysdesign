import time, random, functools, threading

class RetryableError(Exception): pass
class FatalError(Exception): pass

def with_retry(max_attempts=5, base=1.0, max_delay=30.0,
               jitter=True, max_total_time=60.0):
    def decorator(fn):
        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            started = time.monotonic()
            for attempt in range(max_attempts):
                try:
                    return fn(*args, **kwargs)
                except FatalError:
                    raise                          # never retry
                except RetryableError as e:
                    is_last = (attempt == max_attempts - 1)
                    out_of_time = (time.monotonic() - started) > max_total_time
                    if is_last or out_of_time:
                        raise
                    delay = min(base * (2 ** attempt), max_delay)
                    if jitter:
                        delay *= random.uniform(0.5, 1.5)
                    # don't exceed total budget
                    remaining = max_total_time - (time.monotonic() - started)
                    delay = min(delay, remaining)
                    print(f"  [retry] attempt {attempt+1} failed: {e} "
                          f"→ sleeping {delay:.2f}s")
                    time.sleep(delay)
        return wrapper
    return decorator

# ---------- Simulated flaky LLM ----------
def make_flaky_llm(fail_n_times: int, error: str = "503"):
    state = {"calls": 0}
    def call(prompt: str) -> str:
        state["calls"] += 1
        if state["calls"] <= fail_n_times:
            if error == "400":
                raise FatalError("400 Bad Request — bad prompt")
            raise RetryableError(f"{error} (call #{state['calls']})")
        return f"AI answer for: {prompt}"
    return call

# ---------- Test 1: transient failures → succeeds after retries ----------
print("=== Test 1: flaky LLM fails 3 times, then succeeds ===")
llm = make_flaky_llm(fail_n_times=3)
robust = with_retry(max_attempts=5, base=0.5, max_delay=5)(llm)
t0 = time.time()
result = robust("What is Redis?")
print(f"  ✅ {result}  (took {time.time()-t0:.2f}s)\n")

# ---------- Test 2: fatal error → NOT retried ----------
print("=== Test 2: 400 error → should fail immediately ===")
llm = make_flaky_llm(fail_n_times=99, error="400")
robust = with_retry(max_attempts=5, base=0.5)(llm)
t0 = time.time()
try:
    robust("bad prompt")
except FatalError as e:
    print(f"  ✅ correctly raised immediately: {e}  (took {time.time()-t0:.2f}s)\n")

# ---------- Test 3: retry storm vs jitter — the money shot ----------
print("=== Test 3: 200 threads all retrying, WITH jitter ===")
timestamps = []
lock = threading.Lock()

def flaky_once(prompt):
    # fails on first call per thread, succeeds on retry
    key = threading.get_ident()
    with lock:
        seen = hasattr(flaky_once, "_seen") and flaky_once._seen
        if not hasattr(flaky_once, "_seen"):
            flaky_once._seen = set()
        fail = key not in flaky_once._seen
        if fail:
            flaky_once._seen.add(key)
    if fail:
        raise RetryableError("503")
    return "ok"

def worker():
    t0 = time.time()
    try:
        with_retry(max_attempts=3, base=1.0, jitter=True)(flaky_once)("q")
    except Exception:
        pass
    timestamps.append(time.time() - t0)

threads = [threading.Thread(target=worker) for _ in range(200)]
t0 = time.time()
for t in threads: t.start()
for t in threads: t.join()

# bucket retries into 0.2s windows to see the "wave" pattern
buckets = {}
for ts in timestamps:
    b = round(ts, 1)
    buckets[b] = buckets.get(b, 0) + 1
print("  retry completion times (0.1s buckets):")
for b in sorted(buckets):
    bar = "█" * (buckets[b] // 2)
    print(f"    {b:.1f}s  {buckets[b]:4d}  {bar}")
print()