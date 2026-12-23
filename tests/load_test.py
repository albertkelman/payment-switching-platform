"""Load test: acts as an e-wallet that sends many transactions at once.

It behaves like a real e-wallet. When there is no confirmed result, it sends
the same transaction ID again. At the end it checks that the settlement total
matches the approved transactions exactly.

Example:
  python3 tests/load_test.py --url http://10.20.1.151:30080 --seconds 120
"""

import argparse
import json
import sys
import threading
import time
import urllib.error
import urllib.request
import uuid

AMOUNT = 1000
GIVE_UP_AFTER = 180  # seconds to keep retrying one transaction


def call(url, body=None):
    """Return (status code, parsed reply). Status 0 means no answer."""
    data = json.dumps(body).encode() if body else None
    request = urllib.request.Request(url, data, {"Content-Type": "application/json"})
    try:
        # A new connection each time, so new API pods also receive traffic.
        with urllib.request.urlopen(request, timeout=15) as reply:
            return reply.status, json.load(reply)
    except urllib.error.HTTPError as error:
        return error.code, None
    except (OSError, ValueError):
        return 0, None


class Results:
    def __init__(self):
        self.lock = threading.Lock()
        self.approved = 0
        self.unresolved = 0
        self.retries = 0
        self.duplicates_blocked = 0
        self.times = []


def send_until_answered(url, transaction, results):
    deadline = time.time() + GIVE_UP_AFTER
    while time.time() < deadline:
        started = time.time()
        status, reply = call(f"{url}/transactions", transaction)
        if status == 200:
            with results.lock:
                results.times.append(time.time() - started)
            return reply
        with results.lock:
            results.retries += 1
        time.sleep(1)
    return None


def sender(url, wallet, stop_at, results):
    count = 0
    while time.time() < stop_at:
        count += 1
        transaction = {
            "transaction_id": f"LOAD-{uuid.uuid4().hex[:16]}",
            "source": wallet,
            "destination": "BANK_B",
            "merchant_id": "M-1001",
            "amount": AMOUNT,
        }
        reply = send_until_answered(url, transaction, results)
        with results.lock:
            if reply and reply["status"] == "APPROVED":
                results.approved += 1
            else:
                results.unresolved += 1

        # Send every tenth transaction a second time, on purpose.
        if reply and count % 10 == 0:
            status, repeat = call(f"{url}/transactions", transaction)
            if status == 200 and repeat["duplicate"]:
                with results.lock:
                    results.duplicates_blocked += 1


def settled(url, wallet):
    _, rows = call(f"{url}/settlement")
    for row in rows or []:
        if row["payer"] == wallet:
            return row["transactions"], row["amount"]
    return 0, 0


def show_progress(results, started, stop_at):
    previous = 0
    while time.time() < stop_at:
        time.sleep(10)
        with results.lock:
            approved, retries = results.approved, results.retries
        print(f"  {time.time() - started:4.0f}s  approved {approved:6d}"
              f"  ({(approved - previous) / 10:5.1f} per second)  retries {retries}",
              flush=True)
        previous = approved


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://localhost:8000")
    parser.add_argument("--seconds", type=int, default=120)
    parser.add_argument("--senders", type=int, default=20)
    options = parser.parse_args()

    results = Results()
    wallet = f"LOAD_{uuid.uuid4().hex[:6].upper()}"
    started = time.time()
    stop_at = started + options.seconds
    print(f"Sending as {wallet} with {options.senders} senders for {options.seconds} seconds")

    threads = [threading.Thread(target=sender, args=(options.url, wallet, stop_at, results))
               for _ in range(options.senders)]
    threads.append(threading.Thread(target=show_progress, args=(results, started, stop_at)))
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    elapsed = time.time() - started

    # Settlement runs in the background, so give the worker time to finish.
    deadline = time.time() + 120
    while time.time() < deadline and settled(options.url, wallet)[0] < results.approved:
        time.sleep(1)
    time.sleep(3)  # leave time for an unwanted extra settlement to appear
    count, amount = settled(options.url, wallet)

    times = sorted(results.times)
    p50 = times[len(times) // 2] * 1000 if times else 0
    p95 = times[int(len(times) * 0.95)] * 1000 if times else 0
    correct = (count == results.approved and amount == results.approved * AMOUNT
               and results.unresolved == 0)

    print(f"""
Approved transactions   {results.approved}
Settled transactions    {count}
Settled amount          {amount} (expected {results.approved * AMOUNT})
Duplicates blocked      {results.duplicates_blocked}
Retries                 {results.retries}
Without a final answer  {results.unresolved}
Average throughput      {results.approved / elapsed:.1f} per second
Response time           p50 {p50:.0f} ms, p95 {p95:.0f} ms

RESULT: {"PASS - nothing lost, nothing counted twice" if correct else "FAIL - totals do not match"}""")
    sys.exit(0 if correct else 1)


if __name__ == "__main__":
    main()
