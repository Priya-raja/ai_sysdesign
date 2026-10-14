Why this works
Piece	Why it matters
SET NX	Atomic — only ONE thread can succeed. No race.
EX 10	Auto-release — if the leader crashes, lock expires. No deadlock.
Double-check after lock	Handles the case where cache got filled while we were acquiring
Follower polling loop	Followers don't spam Redis — 10 polls/sec max, cheap
finally: delete lock	Normal release path — don't wait for TTL
⚠️ The 3 traps seniors know about
1. Lock TTL must exceed LLM latency.
If LLM takes 15s and lock TTL is 10s, the lock expires mid-call and a second leader starts. Rule: TTL = 2× p99 latency. LLM p99 = 5s → TTL = 10s.

2. Follower timeout must exceed leader time.
Follower waits 10s, leader takes 12s → follower gives up and errors. Rule: follower timeout > lock TTL.

3. Lock release should be atomic.
The code above does r.delete(lock_key) blindly. If the leader's lock already expired and someone else grabbed it, you just deleted their lock. Correct version: only delete if the value is yours, atomically:

python
LUA_RELEASE = """
if redis.call('GET', KEYS[1]) == ARGV[1] then
    return redis.call('DEL', KEYS[1])
else
    return 0
end
"""

def release_lock(lock_key: str, token: str):
    r.eval(LUA_RELEASE, 1, lock_key, token)

# usage: token = str(uuid.uuid4()); r.set(lock_key, token, nx=True, ex=10)
#        release_lock(lock_key, token)
This is the Redlock-lite pattern. Real Redlock (used by Redis, Stripe, etc.) is more sophisticated, but this Lua version handles 95% of cases.

🎯 Homework (15 min)
Add the token check (trap #3 above). Generate a UUID when acquiring, only release if it matches.

Add lock metrics: after the fixed run, print:

How many users became the leader (should be 1)

How many were followers (should be 99)

How many followers timed out (should be 0)

Test the crash scenario: make real_llm sleep for 15s (longer than lock TTL of 10s). What happens? Do you get 2 leaders? Then set lock TTL to 30s and re-test.

BONUS — with jitter: followers all poll at sleep(0.1). Change to sleep(0.1 + random.random() * 0.05) and see if latency improves. This is called "jitter" and it's how you prevent synchronized retries.

❓ Reply with:
Output of python day3_stampede.py — the llm_calls numbers for both broken and fixed

From homework #3: what happened when LLM took longer than lock TTL?

In your own words: why is SET NX EX safe but if not cached: call_llm() is not? (This is the same lesson as Day 2, applied to a money problem.)

Then Day 4: Retries + Exponential Backoff + Jitter — how to handle "the LLM API returned 429 Too Many Requests" without melting your own service. You'll build a bulletproof retry wrapper that you'll use in every AI project forever. 🔁

You just killed a $1000/hour bug. Feel good about that. 💪

great and what is p99?
📊 p99 — The Metric Seniors Live By
🎯 Definition (one line)
p99 = the 99th percentile of latency. 99% of requests are faster than this number; 1% are slower.

If your p99 is 500ms, then:

99 out of 100 requests finish in ≤ 500ms

1 out of 100 takes longer than 500ms

📈 Why not just use the average?
Because averages lie. Watch this:

text
100 requests to your LLM API:
  99 requests: 200ms each
   1 request:  30,000ms  (someone hit a cold cache / network blip)

Average = (99×200 + 1×30000) / 100 = 498ms
p50     = 200ms   ← half the requests are faster than this
p99     = 30,000ms ← 1% are slower than 30 SECONDS
Average says "~500ms, fine." p99 says "1% of your users wait 30 seconds." Which story matters more?

For an AI system: the user who waits 30s is the user who churns, posts on Twitter, and refunds. The average hides them. p99 exposes them.

🧮 The percentile family (what to actually track)
Percentile	What it tells you	Who cares
p50 (median)	Typical user experience	Product managers
p95	The "unhappy but tolerable" tail	SREs, dashboards
p99	The "outage-ish" tail	On-call engineers
p99.9	The "this is broken" tail	Big companies (FAANG)
Rule of thumb: if p99 = 10× p50, you have a tail-latency problem. If p99 ≈ p50, your system is well-behaved.

🔢 How to compute it (don't memorize the formula)
Sort all latencies, pick the value at position ceil(0.99 × N):

python
latencies = [200, 210, 195, 30000, 205, ..., 220]   # 100 values
latencies.sort()
p99 = latencies[int(0.99 * len(latencies)) - 1]
In practice you use a library:

python
import numpy as np
p50 = np.percentile(latencies, 50)
p95 = np.percentile(latencies, 95)
p99 = np.percentile(latencies, 99)
Or HDR Histogram / Prometheus in prod — they compute rolling percentiles from millions of samples without storing all of them.

🎯 Why p99 matters specifically for AI systems
1. Tail latency kills lock TTLs
From Day 3:

python
r.set(lock_key, "1", nx=True, ex=10)   # 10s lock TTL
If your LLM's p99 is 8s but p99.9 is 25s, then occasionally a leader holds the lock past TTL → another leader starts → duplicate LLM calls. You size TTLs against p99, not average.

2. Tail latency kills retry budgets
From Day 4 (tomorrow):

python
for attempt in range(3):
    try: return call_llm()
    except: time.sleep(2 ** attempt)
If normal call = 2s but p99 = 30s, a "slow" call isn't failed — it's just unlucky. Retrying too aggressively turns one slow call into three slow calls.

3. Tail latency kills SLAs
You promise "responses in under 5s." If your p50 is 1s but p99 is 8s, you're breaking your SLA for 1% of users every minute. At 10k req/min, that's 100 angry users/min.

4. Tail latency is where money hides
The slowest requests are usually the ones that hit the LLM. If p50 comes from cache (200ms) and p99 comes from LLM (5s), then p99 ≈ your LLM cost per user. Tracking p99 = tracking your actual compute spend.

🧠 The p99 mental model
Think of p99 as "the worst-case user experience you're willing to call 'fine.'" Engineers design systems against p99 because:

Averages tell you what's typical

p99 tells you what's going to wake you up at 3am

Famous example: Amazon famously found that every 100ms of added latency cost 1% of sales. They didn't measure averages — they measured p99.

📊 What "good" p99 looks like
System type	Typical p99
Cache hit (Redis GET)	1–5ms
DB query (indexed)	5–50ms
Internal microservice	50–200ms
LLM call (GPT-4 class)	3,000–15,000ms
Vector search (RAG)	50–300ms
Full RAG pipeline (p99)	5,000–20,000ms
Notice: everything downstream of the LLM has p99 measured in seconds. That's why caching (Day 1), locks (Day 3), and retries (Day 4) matter so much. Every layer you remove from the critical path drops p99 by orders of magnitude.

🎯 Quick check
You're designing an AI chatbot. Two options:

A: Cache-first. p50 = 100ms, p99 = 6s (LLM cold path).

B: No cache. p50 = 3s, p99 = 8s.

Which is better? → A, obviously. p50 says "most users get instant answers." p99 says "the unlucky 1% wait 6s instead of 8s." Both metrics improved because you added the cache.

Now add the Day 3 lock: p99 stays ~6s but your LLM bill drops 100×. That's the compounding effect of every technique we're learning.

❓ Reply with
Just a ✅ — did the p99 concept land?

Any one of the Day 3 homework items (token-check lock, LLM-slower-than-TTL test, or jitter) — even just the output.