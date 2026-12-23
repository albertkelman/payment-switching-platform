"""Settlement worker. Reads approved transactions and adds up what is owed."""

import json
import logging
import signal

import redis
from confluent_kafka import Consumer

from app.common import KAFKA_BOOTSTRAP, KAFKA_TOPIC, REDIS_URL, get_logger, log

SETTLED_SECONDS = 7 * 24 * 60 * 60

# Runs inside Redis as one step: mark the ID as settled and add the amount.
# If the ID is already marked, nothing changes.
SETTLE_SCRIPT = """
if redis.call('SET', KEYS[1], '1', 'NX', 'EX', ARGV[3]) then
  redis.call('HINCRBY', 'settlement:amount', ARGV[1], ARGV[2])
  redis.call('HINCRBY', 'settlement:count', ARGV[1], 1)
  return 1
end
return 0
"""

logger = get_logger("settlement-worker")
running = True


def stop(*_) -> None:
    global running
    running = False


def main() -> None:
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)

    store = redis.Redis.from_url(REDIS_URL, decode_responses=True)
    settle = store.register_script(SETTLE_SCRIPT)
    consumer = Consumer({
        "bootstrap.servers": KAFKA_BOOTSTRAP,
        "group.id": "settlement",
        "auto.offset.reset": "earliest",
        "enable.auto.commit": False,
        "session.timeout.ms": 10000,  # notice a crashed worker within 10 seconds
        "topic.metadata.refresh.interval.ms": 5000,
    })
    consumer.subscribe([KAFKA_TOPIC])
    log(logger, logging.INFO, "worker started")

    try:
        while running:
            message = consumer.poll(1.0)
            if message is None:
                continue
            if message.error():
                log(logger, logging.WARNING, "kafka not ready",
                    reason=message.error().name())
                continue

            transaction = json.loads(message.value())
            pair = f"{transaction['source']}>{transaction['destination']}"
            added = settle(
                keys=[f"settled:{transaction['transaction_id']}"],
                args=[pair, transaction["amount"], SETTLED_SECONDS],
            )
            # Move the reading position only after the amount is saved. A crash
            # before this line means the event is read again, never skipped.
            consumer.commit(message, asynchronous=False)
            log(logger, logging.INFO, "settled" if added else "already settled",
                transaction_id=transaction["transaction_id"], amount=transaction["amount"])
    finally:
        consumer.close()
        log(logger, logging.INFO, "worker stopped")


if __name__ == "__main__":
    main()
