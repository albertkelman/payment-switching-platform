"""End-to-end tests. They need the full stack to be running."""

import os
import time
import uuid
from concurrent.futures import ThreadPoolExecutor

import httpx
import pytest

client = httpx.Client(base_url=os.getenv("API_URL", "http://localhost:8000"), timeout=15)


def send(transaction_id: str, wallet: str, amount: int = 150_000,
         merchant_id: str = "M-1001") -> httpx.Response:
    return client.post("/transactions", json={
        "transaction_id": transaction_id,
        "source": wallet,
        "destination": "BANK_B",
        "merchant_id": merchant_id,
        "amount": amount,
    })


def settled(wallet: str) -> tuple[int, int]:
    for row in client.get("/settlement").json():
        if row["payer"] == wallet:
            return row["transactions"], row["amount"]
    return 0, 0


def wait_for(wallet: str, expected: tuple[int, int]) -> None:
    deadline = time.time() + 20
    while settled(wallet) != expected and time.time() < deadline:
        time.sleep(0.3)
    time.sleep(1.5)  # leave time for an unwanted extra settlement to appear
    assert settled(wallet) == expected


@pytest.fixture
def wallet() -> str:
    """A new e-wallet name for each test, so totals do not mix."""
    return f"TEST_{uuid.uuid4().hex[:8].upper()}"


@pytest.fixture
def transaction_id() -> str:
    return f"TRX-{uuid.uuid4().hex[:12]}"


def test_repeated_transaction_is_settled_once(wallet, transaction_id):
    first = send(transaction_id, wallet).json()
    second = send(transaction_id, wallet).json()
    assert (first["status"], first["duplicate"]) == ("APPROVED", False)
    assert (second["status"], second["duplicate"]) == ("APPROVED", True)
    wait_for(wallet, (1, 150_000))


def test_same_id_with_different_amount_is_rejected(wallet, transaction_id):
    send(transaction_id, wallet, amount=150_000)
    assert send(transaction_id, wallet, amount=999_000).status_code == 409
    wait_for(wallet, (1, 150_000))


def test_late_bank_reply_is_settled_once_after_retry(wallet, transaction_id):
    assert send(transaction_id, wallet, merchant_id="M-SLOW").status_code == 503
    assert send(transaction_id, wallet, merchant_id="M-SLOW").json()["status"] == "APPROVED"
    wait_for(wallet, (1, 150_000))


def test_declined_transaction_is_not_settled(wallet, transaction_id):
    assert send(transaction_id, wallet, merchant_id="M-DECLINE").json()["status"] == "DECLINED"
    wait_for(wallet, (0, 0))


def test_simultaneous_copies_are_settled_once(wallet, transaction_id):
    with ThreadPoolExecutor(10) as pool:
        replies = list(pool.map(lambda _: send(transaction_id, wallet), range(10)))
    processed = [r for r in replies if r.status_code == 200 and not r.json()["duplicate"]]
    assert len(processed) == 1
    wait_for(wallet, (1, 150_000))


def test_different_ids_are_added_together(wallet):
    for _ in range(3):
        send(f"TRX-{uuid.uuid4().hex[:12]}", wallet, amount=50_000)
    wait_for(wallet, (3, 150_000))
