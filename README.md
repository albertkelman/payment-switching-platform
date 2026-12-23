# Payment Switching Platform

A small-scale payment switch that sits between e-wallets and banks. It prevents duplicate and lost transactions, and makes every transaction traceable.

> **Learning project.** All companies, accounts and transactions are simulated. No real money or customer data is used.

## The problem

When an e-wallet does not receive a reply in time, it sends the same transaction again. Without protection, the receiving side can be credited twice. A payment switch also has to keep a reliable record of every transaction, because that record decides how much each institution owes the others.

## How it works

1. A simulated e-wallet sends a transaction to the switch API.
2. The API checks the transaction ID in **Redis**. A repeated ID gets the original answer and is not processed again.
3. The API forwards the transaction to a simulated bank.
4. The API writes the result to **Kafka** and replies to the e-wallet.
5. A worker reads from Kafka and calculates settlement between institutions.

## Technology

| Area | Tool |
|---|---|
| Application | Python |
| Duplicate protection | Redis |
| Event streaming | Kafka |
| Containers | Docker, Kubernetes (k3s) |
| Cloud | AWS |
| Infrastructure as code | Terraform |
| Monitoring and logging | Prometheus, Grafana, CloudWatch |

## Progress

| Phase | Scope | Status |
|---|---|---|
| 0 | Planning | In progress |
| 1 | Local application | Not started |
| 2 | AWS infrastructure | Not started |
| 3 | Kubernetes deployment | Not started |
| 4 | Monitoring and logging | Not started |
| 5 | Load and failure testing | Not started |
| 6 | Cost report and documentation | Not started |

## Documentation

- [Implementation plan](docs/implementation-plan.md)
- [Decision log](docs/decision-log.md)
