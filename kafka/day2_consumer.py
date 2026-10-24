import json
import time
from kafka import KafkaConsumer


consumer = KafkaConsumer(
    "embedding-jobs",
    bootstrap_servers="localhost:9092",
    group_id="embedding-workers-fresh",
    value_deserializer=lambda v: json.loads(v.decode()),
    key_deserializer=lambda k: k.decode() if k else None,
    auto_offset_reset="earliest",
    enable_auto_commit=False,
    max_poll_records=10,
)


print("👷 Worker started. Waiting for jobs...")
for msg in consumer:
    event = msg.value
    print(f"  [p{msg.partition}:o{msg.offset}] {event['doc_id']} "
          f"user={event['user']}")

    time.sleep(0.1)   # simulate embedding work

    consumer.commit()