"""Switch API. Receives transactions from e-wallets and forwards them to banks."""

import json
import logging
import threading
from contextlib import asynccontextmanager

import httpx
import redis
from confluent_kafka import KafkaException, Producer
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from pydantic import BaseModel, Field

from app.common import (
    BANK_TIMEOUT_SECONDS,
    BANK_URL,
    KAFKA_BOOTSTRAP,
    KAFKA_TOPIC,
    REDIS_URL,
    get_logger,
    log,
)

# A transaction in progress is locked for a short time. If the API crashes,
# the lock expires and the e-wallet can safely try again.
LOCK_SECONDS = 30
RESULT_SECONDS = 24 * 60 * 60

logger = get_logger("switch-api")
store = redis.Redis.from_url(REDIS_URL, decode_responses=True)
bank = httpx.Client(base_url=BANK_URL, timeout=BANK_TIMEOUT_SECONDS)
producer = Producer({
    "bootstrap.servers": KAFKA_BOOTSTRAP,
    "enable.idempotence": True,
    "message.timeout.ms": 5000,
})

REQUESTS = Counter("switch_transactions_total", "Transactions by result", ["result"])
DURATION = Histogram("switch_transaction_seconds", "Time to answer the e-wallet")


class Transaction(BaseModel):
    transaction_id: str = Field(pattern=r"^[A-Za-z0-9-]{1,64}$")
    source: str = Field(pattern=r"^[A-Z0-9_]{1,32}$", examples=["EWALLET_A"])
    destination: str = Field(pattern=r"^[A-Z0-9_]{1,32}$", examples=["BANK_B"])
    merchant_id: str = Field(pattern=r"^[A-Z0-9-]{1,32}$", examples=["M-1001"])
    amount: int = Field(gt=0, le=1_000_000_000, description="Amount in rupiah")


@asynccontextmanager
async def lifespan(_: FastAPI):
    stop = threading.Event()

    def poll_kafka() -> None:
        while not stop.is_set():
            producer.poll(0.1)

    thread = threading.Thread(target=poll_kafka, daemon=True)
    thread.start()
    yield
    stop.set()
    thread.join()
    producer.flush(5)


app = FastAPI(title="Payment switch API", lifespan=lifespan)


@app.exception_handler(redis.RedisError)
def redis_unavailable(_: Request, error: redis.RedisError) -> JSONResponse:
    # Without Redis we cannot detect repeats, so refuse instead of guessing.
    log(logger, logging.ERROR, "redis unavailable", reason=type(error).__name__)
    return JSONResponse({"detail": "temporarily unavailable, retry"}, status_code=503)


def publish(transaction: dict) -> None:
    """Send the event and wait until Kafka confirms that it is stored."""
    done = threading.Event()
    errors = []

    def on_delivery(error, _message) -> None:
        if error:
            errors.append(error)
        done.set()

    producer.produce(
        KAFKA_TOPIC,
        key=transaction["transaction_id"],
        value=json.dumps(transaction),
        on_delivery=on_delivery,
    )
    if not done.wait(6) or errors:
        raise KafkaException(errors[0] if errors else "delivery not confirmed")


def answer_repeat(transaction: dict, saved: dict) -> dict:
    """Answer a transaction ID that has been seen before."""
    transaction_id = transaction["transaction_id"]
    if saved["transaction"] != transaction:
        REQUESTS.labels("conflict").inc()
        log(logger, logging.WARNING, "same id with different content",
            transaction_id=transaction_id)
        raise HTTPException(409, "transaction_id was already used with different content")
    if saved["status"] == "PROCESSING":
        REQUESTS.labels("in_progress").inc()
        raise HTTPException(409, "transaction is still being processed, try again")

    REQUESTS.labels("duplicate").inc()
    log(logger, logging.INFO, "duplicate ignored",
        transaction_id=transaction_id, status=saved["status"])
    return {"transaction_id": transaction_id, "status": saved["status"], "duplicate": True}


@app.post("/transactions")
@DURATION.time()
def create_transaction(request: Transaction) -> dict:
    transaction = request.model_dump()
    transaction_id = request.transaction_id
    if request.source == request.destination:
        raise HTTPException(422, "source and destination must be different")

    # 1. Claim the ID. NX means "only if it does not exist yet", so two
    #    identical requests arriving together cannot both pass.
    key = f"txn:{transaction_id}"
    lock = json.dumps({"status": "PROCESSING", "transaction": transaction})
    if not store.set(key, lock, nx=True, ex=LOCK_SECONDS):
        saved = store.get(key)
        if saved is None:
            raise HTTPException(409, "transaction is still being processed, try again")
        return answer_repeat(transaction, json.loads(saved))

    try:
        # 2. Forward to the bank.
        reply = bank.post("/credit", json={
            "transaction_id": transaction_id,
            "merchant_id": request.merchant_id,
            "amount": request.amount,
        })
        reply.raise_for_status()
        status = reply.json()["status"]

        # 3. Record approved transactions for settlement.
        if status == "APPROVED":
            publish(transaction)
    except (httpx.HTTPError, KafkaException, BufferError) as error:
        # The result is unknown. Release the ID so the e-wallet can retry.
        # The bank and the worker both ignore IDs they have already handled.
        store.delete(key)
        REQUESTS.labels("retry_needed").inc()
        log(logger, logging.ERROR, "result unknown, retry needed",
            transaction_id=transaction_id, reason=type(error).__name__)
        raise HTTPException(503, "no confirmed result, retry with the same transaction_id")

    # 4. Remember the final result, then answer the e-wallet.
    result = json.dumps({"status": status, "transaction": transaction})
    store.set(key, result, ex=RESULT_SECONDS)
    REQUESTS.labels(status.lower()).inc()
    log(logger, logging.INFO, "transaction finished",
        transaction_id=transaction_id, status=status, amount=request.amount)
    return {"transaction_id": transaction_id, "status": status, "duplicate": False}


@app.get("/settlement")
def settlement() -> list[dict]:
    """Show how much each institution owes another."""
    totals = store.hgetall("settlement:amount")
    counts = store.hgetall("settlement:count")
    rows = []
    for pair, amount in sorted(totals.items()):
        payer, receiver = pair.split(">")
        rows.append({"payer": payer, "receiver": receiver,
                     "transactions": int(counts[pair]), "amount": int(amount)})
    return rows


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/ready")
def ready() -> dict:
    """Ready only when Redis and Kafka can be reached."""
    try:
        store.ping()
        producer.list_topics(timeout=2)
    except (redis.RedisError, KafkaException):
        raise HTTPException(503, "redis or kafka is not reachable")
    return {"status": "ready"}


@app.get("/metrics")
def metrics() -> Response:
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
