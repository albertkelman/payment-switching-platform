"""Simulated bank. It approves or declines a credit to a merchant.

Special merchant IDs trigger test scenarios:
  M-DECLINE  the bank rejects the transaction
  M-SLOW     the bank approves, but its first reply arrives too late
"""

import logging
import time

from fastapi import FastAPI
from pydantic import BaseModel

from app.common import BANK_TIMEOUT_SECONDS, get_logger, log

app = FastAPI(title="Bank simulator")
logger = get_logger("bank-simulator")

# Kept in memory only, so the bank forgets everything when it restarts.
processed: dict[str, str] = {}


class CreditRequest(BaseModel):
    transaction_id: str
    merchant_id: str
    amount: int


@app.post("/credit")
def credit(request: CreditRequest) -> dict:
    # The bank also recognises repeated IDs and returns its first answer.
    if request.transaction_id in processed:
        return {"status": processed[request.transaction_id]}

    status = "DECLINED" if request.merchant_id == "M-DECLINE" else "APPROVED"
    processed[request.transaction_id] = status
    log(logger, logging.INFO, "credit processed",
        transaction_id=request.transaction_id, status=status)

    if request.merchant_id == "M-SLOW":
        time.sleep(BANK_TIMEOUT_SECONDS + 1)
    return {"status": status}


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}
