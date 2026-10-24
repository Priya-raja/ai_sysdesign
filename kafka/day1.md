1. Pattern 1: Batch embedding 
API → Kafka: "embed this doc" → 100 workers → vector DB

2. Pattern 2: Async LLM completions

API → Kafka: "complete this prompt" → workers → SSE/webhook
For long-running tasks (agent runs, batch generation), don't block the request. Push to Kafka, notify user when done.

3. Pattern 3: Fan-out

Kafka topic → 3 consumer groups:
  - fine-tuning pipeline
  - analytics pipeline  
  - content moderation pipeline
  
4. Pattern 4: Event sourcing

Every user action → Kafka (append-only log)
Rebuild state by replaying events. This is how you make AI apps auditable and debuggable.