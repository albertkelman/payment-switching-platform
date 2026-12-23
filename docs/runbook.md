# Runbook

What to do when an alert arrives. All commands run on the server.

## First three steps, for every alert

1. **Dashboard.** Is it one failed payment, or many? Are all API pods running?
2. **Pods.** Look for anything that is not `Running` or has restarted.
   ```bash
   kubectl -n payment get pods
   ```
3. **Logs.** Run the saved query *Errors by reason* in CloudWatch Logs Insights.

## Alert: payment-switching-errors

The API could not confirm a payment. The e-wallet was asked to send the same ID again.

| Reason in the log | Meaning | Action |
|---|---|---|
| `ReadTimeout` | The bank answered too late | Check the bank service. A single case resolves itself when the e-wallet retries. |
| `KafkaException` | The payment could not be recorded | Follow *Kafka is down*. |

## Kafka is down

**Signs:** approvals drop to zero, and API pods show `0/1`.

```bash
kubectl -n payment get pod kafka-0
kubectl -n payment logs kafka-0 --tail=50
kubectl -n payment rollout restart statefulset/kafka
```

Expect about 30 seconds before approvals start again. Do not restart the API. It reconnects by itself.

## Settlement is behind

**Signs:** payments are approved, but the settlement total does not grow.

```bash
kubectl -n payment logs deployment/settlement-worker --tail=50
kubectl -n payment rollout restart deployment/settlement-worker
```

This is safe. The worker continues where it stopped and ignores payments it has already counted.

## Follow one payment

Run the saved query *Find a transaction by ID* with the transaction ID. A complete payment has three entries:

1. `credit processed` from the bank
2. `transaction finished` from the API
3. `settled` from the worker

If the third entry is missing, follow *Settlement is behind*.

## After every incident

Compare approved and settled totals. The incident is closed only when they match. Then write down the time, the cause, the effect and the follow-up.
