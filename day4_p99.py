import time, random, threading
from collections import deque

# -------- LatencyTracker (Level 2) --------
class LatencyTracker:
    def __init__(self, window=10_000):
        self._s = deque(maxlen=window)
        self._lock = threading.Lock()

    def record(self, sec):
        with self._lock:
            self._s.append(sec)

    def pct(self, p):
        with self._lock:
            if not self._s: return 0.0
            s = sorted(self._s)
        k = (len(s) - 1) * (p / 100)
        f = int(k); c = min(f + 1, len(s) - 1)
        return s[f] + (s[c] - s[f]) * (k - f)

    def report(self, label=""):
        with self._lock:
            n = len(self._s)
        if n == 0:
            print(f"{label} (no samples)"); return
        print(f"{label}  n={n}  "
              f"p50={self.pct(50)*1000:.0f}ms  "
              f"p95={self.pct(95)*1000:.0f}ms  "
              f"p99={self.pct(99)*1000:.0f}ms  "
              f"max={max(self._s)*1000:.0f}ms")

# -------- Simulated LLM with realistic variance --------
def fake_llm(prompt: str) -> str:
    # base latency 200ms
    # p50 ≈ 250ms, p99 ≈ 1200ms, occasional 3000ms (provider hiccup)
    r = random.random()
    if r < 0.90:
        latency = random.gauss(0.25, 0.05)          # fast path
    elif r < 0.99:
        latency = random.gauss(0.8, 0.2)            # slow path
    else:
        latency = random.gauss(3.0, 0.5)            # tail
    time.sleep(max(0.01, latency))
    return f"answer for: {prompt}"

# -------- Measure with 100 concurrent callers --------
tracker = LatencyTracker()

def worker(prompt):
    t0 = time.perf_counter()
    try:
        fake_llm(prompt)
    finally:
        tracker.record(time.perf_counter() - t0)

print("Running 1000 LLM calls across 100 threads...")
t0 = time.time()
threads = [threading.Thread(target=worker, args=(f"q{i}",)) for i in range(1000)]
# throttle concurrency to 100 at a time
for i in range(0, len(threads), 100):
    for t in threads[i:i+100]: t.start()
    for t in threads[i:i+100]: t.join()
print(f"Done in {time.time()-t0:.1f}s\n")

tracker.report("LLM latency:")