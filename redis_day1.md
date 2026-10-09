 Your Homework (10 min)
Modify the script: add a temperature param. Cache key should include it — same prompt with different temps = different answer.

Add a small "cache stats" print: total calls, hits, misses.

Experiment: set TTL to 5s and call after 6s. What happens?




llm:llm_cache:115049a298532be2f181edb03f766770c0db84c22aff39003fec340deaec7545:0.7
AI response for What is the capital of France? with temperature 0.7
First call time taken: 2.01 seconds
Cache miss
llm:llm_cache:115049a298532be2f181edb03f766770c0db84c22aff39003fec340deaec7545:0.8
AI response for What is the capital of France? with temperature 0.8
Second call time taken: 2.01 seconds
Cache stats: total calls: 2, hits: 0, misses: 2
(.venv) priyaraja@Priyas-MacBook-Pro ai-sysdesign % python day1_redis_cache.py
Cache hit
AI response for What is the capital of France? with temperature 0.7
First call time taken: 0.00 seconds
Cache hit
AI response for What is the capital of France? with temperature 0.7
Second call time taken: 0.00 seconds
Cache stats: total calls: 2, hits: 2, misses: 0
(.venv) priyaraja@Priyas-MacBook-Pro ai-sysdesign % python day1_redis_cache.py
Cache hit
AI response for What is the capital of France? with temperature 0.7
First call time taken: 0.01 seconds
Cache hit
AI response for What is the capital of France? with temperature 0.7
Second call time taken: 0.00 seconds
Cache stats: total calls: 2, hits: 2, misses: 0
(.venv) priyaraja@Priyas-MacBook-Pro ai-sysdesign % python day1_redis_cache.py
Cache miss
llm:llm_cache:115049a298532be2f181edb03f766770c0db84c22aff39003fec340deaec7545:0.7
AI response for What is the capital of France? with temperature 0.7
First call time taken: 2.01 seconds
Cache hit
AI response for What is the capital of France? with temperature 0.7
Second call time taken: 0.00 seconds
Cache stats: total calls: 2, hits: 1, misses: 1


Quick checks — reply with your answers
Why do we hash the prompt instead of using it raw as the key?

What happens if two servers both get a cache miss for the same prompt at the same time? (We'll solve this tomorrow — it's a real production issue.)

Where would you set TTL for: (a) "What's the capital of France?" vs (b) "What's today's stock price?"

Reply with your answers + paste any errors, and I'll give you Day 2: Rate limiting + atomic operations with Redis (INCR, Lua scripts, and why atomicity matters).

KEYS llm:*
> TTL llm:<paste-the-key>
> GET llm:<paste-the-key> what is the key to paste here?