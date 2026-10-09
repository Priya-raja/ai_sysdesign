import redis, time, hashlib,json
hits = 0
misses = 0
r = redis.Redis(host='localhost', port=6379, decode_responses=True)

def fake_llm(prompt:str, temperature:float) -> str:
    """Pretend this costs $0.01 and takes 2 seconds (real LLM call)."""
    time.sleep(2)
    return f"AI response for {prompt} with temperature {temperature}"

def cached_llm(prompt:str, temperature:float, ttl:int=300) -> str:
    """Check cache for prompt, otherwise call LLM and cache the result."""
    prompt_hash = hashlib.sha256(prompt.encode()).hexdigest()
    key = f"llm_cache:{prompt_hash}:{temperature}"
    global hits, misses
    
    # Check if the response is already cached
    cached_response = r.get(key)
   
   
    if cached_response:
        print("Cache hit")
        hits += 1
       
        return json.loads(cached_response)
    else:
        print("Cache miss")
        misses += 1 
        # Call the fake LLM function
        response = fake_llm(prompt, temperature )
        # Cache the response with a time-to-live (TTL)
        r.set(key, json.dumps(response), ex=ttl)
        print (f"llm:{key}")
       
        return response 

if __name__ == "__main__":
    prompt = "What is the capital of France?"

    t = time.time()
    print(cached_llm(prompt, temperature = 0.7))  # First call, should be a cache miss
    print(f"First call time taken: {time.time() - t:.2f} seconds")

    t= time.time()

    print(cached_llm(prompt, temperature=0.7))  # Second call, should be a cache hit     
    print(f"Second call time taken: {time.time() - t:.2f} seconds")
    print(f"Cache stats: total calls: 2, hits: {hits}, misses: {misses}")
    # Add a small "cache stats" print: total calls, hits, misses.
  