import json
import time
from kafka import KafkaProducer


producer = KafkaProducer(
    bootstrap_servers='localhost:9092', 
    value_serializer=lambda v: json.dumps(v).encode('utf-8'),
    key_serializer=lambda k: k.encode() if k else None,
    acks="all",
    retries=5,
    linger_ms=10,
    )

TOPIC = "embedding-jobs"

users = ["alice", "bob", "carol"]
for i in range(100):
    event = {
        "job_id": i,
        "doc_id": f"doc-{i}",
        "user": users[i % 3],                  # ← 3 users now
        "text": f"Sample document content #{i}",
        "created_at": time.time(),
    }
    producer.send(TOPIC, key=event["user"], value=event)

producer.flush()
print(f"✅ Produced 100 messages to '{TOPIC}'") 