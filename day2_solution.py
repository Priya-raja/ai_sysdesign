import asyncio, redis.asyncio as redis

r = redis.Redis(host="localhost", port=6379, decode_responses=True,  
                max_connections=500)
LIMIT = 5  # Max requests 
WINDOW = 10  # Time window in seconds
async def rate_limit_atomic(user: str):
    key = f"rl:{user}"
    count = await r.incr(key)
    if count == 1:
        await r.expire(key, WINDOW)
    return count <= LIMIT

async def hammer_async(user, n=100):
    await r.delete(f"rl:{user}")
    tasks = [rate_limit_atomic(user) for _ in range(n)]
    results = await asyncio.gather(*tasks)
    return sum(results), n - sum(results)

if __name__ == "__main__":
    ok, blocked = asyncio.run(hammer_async("bob", 200))
    print(f"Async atomic → Allowed: {ok}  Blocked: {blocked}")