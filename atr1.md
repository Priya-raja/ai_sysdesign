
---

# 1,000 Users, One Millisecond, and a $400 Bill I Never Saw Coming

### *The same math applies to a million. This is AI system design at its most unglamorous — and most important.*

*"Premature optimization is the root of all evil."* — Donald Knuth

Knuth was right. But he never had to explain to his credit card why 1,000 people asked his AI the exact same question at the exact same time.

Let me set the scene. I had an endpoint. User sends a prompt, my LLM answers, life is good. I'd already done the responsible thing—I'd added rate limiting. Each user gets 10 requests per minute. A bouncer at the door. I felt safe.

Then a traffic spike hit. And my bill told me I wasn't safe at all.

## Rate Limiting Doesn't Save You

Rate limiting answers one question: *"How many requests can this ONE user make?"*

It does not answer: *"What happens when 1,000 DIFFERENT users ask the SAME question at the SAME time?"*

Those are two different problems. And the second one is where your LLM bill goes to die.

A link to my app got shared. 1,000 users landed within the same second, and because of how the page was built, they all sent the **identical** prompt. My code did exactly what I told it to:

```
for each request:
    call_llm(prompt)  # 💸
    return response
```

One thousand LLM calls. One thousand GPU seconds. One thousand tokens billed.

For **one** unique question.

That's the difference between *rate limiting* and *deduplication*. Rate limiting protects you from **one** user being greedy. Deduplication protects you from **everyone** being identical. A bouncer stops the crowd at the door. He does nothing when all 1,000 are asking the same question at the counter.

And here's what took me longer to see: **in a normal web app, a duplicate request is annoying. In an AI system, it's a bill.** Every LLM call burns GPU time, tokens, and money — and you can't just throw more hardware at it. Your compute is expensive, finite, and metered. Deduplication isn't optimization here. It's survival.

## The Real Cost Math

Say your LLM call costs $0.02.

- 1,000 identical requests, no dedup = **$20**
- Same 1,000 requests, with dedup = **$0.02**

A 1000x difference. Scale that to a day. To a week. To launch day.

This is the difference between a project that survives and one shut down by its own cloud bill. Multiply it across a month and that "$400 bill" stops sounding dramatic and starts sounding like a discount. The headline says 1,000 because that's what happened to me — but the formula doesn't care. Swap in a million and the same 1000x gap is still there.

## The Fix: SET NX (The Lock You Didn't Know You Needed)

Here's the idea in one sentence: **before you call the expensive thing, check if someone else already is.**

Redis gives us a beautiful primitive: `SET key value NX EX seconds`.

- `NX` = "only set this key if it does **not** already exist"
- `EX` = "and automatically expire it after N seconds"

Atomic. Fast. One line.

```python
import redis

r = redis.Redis(host='localhost', port=6379, decode_responses=True)

def get_or_compute(prompt, ttl=60):
    key = f"lock:{hash(prompt)}"
    got_lock = r.set(key, "1", nx=True, ex=ttl)
    if got_lock:
        result = call_llm(prompt)
        r.set(f"result:{hash(prompt)}", result, ex=ttl)
        return result
    else:
        return r.get(f"result:{hash(prompt)}")
```

First caller wins the lock and does the work. Everyone else waits and reads the cached result.

One prompt. One LLM call. One bill.

## "Thread Lock" Is Doing Two Jobs Here

This confused me when I first tried it, so let me save you the headache. Two separate concerns are stacked here:

**1. The Lock (SET NX)** — "Only ONE worker should call the model right now." This is about *GPU concurrency*. It stops the stampede.

**2. The Cache (SET with EX)** — "This answer is good for N seconds, serve it free." This is about *inference cost reuse*. It stops repeat work.

You need both. The lock alone means the 999 other users get nothing. The cache alone means all 1,000 still call the model simultaneously.

My first attempt only had the cache. All 1,000 checked, all 1,000 found it empty, all 1,000 called the LLM, then all 1,000 wrote the same result. Useless. The lock is what makes the first check *exclusive*.

## The Three Ways This Breaks

The code above works in a demo and falls apart in production. Not because the idea is wrong — because the **timing** is wrong.

### Trap 1: The lock expires before the LLM answers

Your lock has a 60s TTL. Your LLM call takes 90s. At t=60s the lock auto-expires, a second worker sees no lock, and starts the same expensive call. Two LLM calls for one prompt — the exact thing you were preventing.

**The formula:**

```
TTL_lock > 3 × P99_latency(LLM)
```

Size to the 99th percentile, not the average. If your average is 3s but your P99 is 45s, sizing to the average leaks locks constantly. The 3× gives headroom for slow tails, GC pauses, retries. And never set lock TTL equal to cache TTL — one is "is someone working," the other is "is the answer still good."

### Trap 2: The leader crashes mid-compute

The worker that grabbed the lock dies. Server restarts. Container gets OOM-killed. The lock will expire eventually — but until then, everyone waits on a leader that will never finish. And nobody knows he's gone.

**The formula:**

```
max_wait(follower) < TTL_lock
```

If followers wait longer than the lock lives, they spin forever on a dead leader. The wait loop needs a hard ceiling and a fallback:

```python
import time
from hashlib import sha256

def get_or_compute(prompt, ttl=180, max_wait=10):
    lock_key = f"lock:{sha256(prompt.encode()).hexdigest()}"
    result_key = f"result:{sha256(prompt.encode()).hexdigest()}"

    if r.set(lock_key, "1", nx=True, ex=ttl):
        try:
            result = call_llm(prompt)
            r.set(result_key, result, ex=ttl)
            return result
        except Exception:
            r.delete(lock_key)  # release so someone else can try
            raise

    waited = 0
    while waited < max_wait:
        cached = r.get(result_key)
        if cached:
            return cached
        time.sleep(0.1)
        waited += 0.1

    return fallback_response(prompt)  # degrade, don't hang
```

Three things the naive version didn't do: release the lock on failure, hard-cap the wait, and degrade gracefully instead of hanging.

### Trap 3: The thundering herd on expiry

When the cache TTL hits zero and 1,000 users are waiting, they all see "empty" at the same instant and all try to grab the lock. One wins; the other 999 go back to polling. At 100ms intervals, that's ~10,000 Redis reads per second for one key.

**The fix — jitter the poll:**

```python
import random
time.sleep(0.1 + random.uniform(0, 0.1))
```

Randomizing spreads the herd across time instead of syncing them. Small change, huge effect on Redis load.

### The summary

| Trap | Rule | Fix |
|---|---|---|
| Lock expires before LLM answers | `TTL_lock > 3 × P99_latency` | Size to worst case |
| Leader crashes | `max_wait < TTL_lock` | Release on failure; cap wait |
| Thundering herd | Jitter the poll | `sleep(0.1 + random())` |
| Lock vs cache confused | `TTL_lock ≠ TTL_cache` | One for work, one for freshness |

## Why This Is The Real "AI System Design" Lesson

Everyone talks about prompts, models, embeddings, agents. Nobody talks about the boring infrastructure that decides whether your AI product is *profitable* or *bankrupt*.

This is what AI system design actually looks like day to day. Not architecture diagrams. Not model selection. Just: **where is the expensive thing, and how do I stop doing it twice?** Asked over and over, that question is the whole job.

If I had to compress the discipline into one sentence:

> **AI system design is mostly the discipline of never paying for the same thought twice.**

Rate limiting stops the flood. Deduplication stops the flood from being *the same water* 1,000 times. Most people only build the first one, then wonder why their bill doesn't match their traffic.

Put SET NX in front of your expensive calls today. Your future self—and your credit card—will thank you.

## The Part Where You Try It

No matter how many AI systems you build, the first time you watch 1,000 requests collapse into ONE LLM call, it never fails to thrill—kind of a magic. That's the beauty.

Ten minutes of work. One less zero on your bill.

Next up: **batching**—because if you can't stop 1,000 requests, you can at least make them share one ride.

---

*If this was useful, hit subscribe — it helps more than you know. And if you've got a horror story about a surprise cloud bill, I want to hear it in the comments.*

---