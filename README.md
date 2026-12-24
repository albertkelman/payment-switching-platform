# Payment Switching Platform

A small payment switch that sits between e-wallets and banks. It makes sure a payment is never counted twice and never lost, even when parts of the system fail.

Built with Python, Redis, Kafka, Kubernetes, Terraform and AWS.

> **Learning project.** All companies, accounts and transactions are simulated. No real money or customer data is used.

## Results

| Test on AWS | Approved | Settled | Outcome |
|---|---|---|---|
| Heavy traffic for 3 minutes | 53,243 | 53,243 | Kubernetes added API pods, from 2 to 5 |
| Kafka stopped for 30 seconds during traffic | 18,276 | 18,276 | The system recovered without manual repair |

**Approved** is what the e-wallets were told. **Settled** is what the banks will be paid. The two numbers must always match.

![Dashboard at the end of the load test](docs/images/load-test-dashboard.png)

The dashboard counts every payment since the system started, so it also includes 310 payments from earlier tests (53,243 + 310 = 53,553).

## Case study

NusaSwitch is a company I made up for this project. It connects banks and e-wallets, so a customer of one can pay a shop that uses another. On paydays it gets much busier than usual, and that is when its problems show up.

| Problem | What it causes | What I built |
|---|---|---|
| An e-wallet gets no reply and sends the payment again | The shop is credited twice | Redis checks the transaction ID first |
| The settlement program stops | Payments are missing from the totals | Kafka keeps them until the program is back |
| Traffic rises suddenly | Payments fail or become slow | Kubernetes adds API pods |
| A bank asks where its payment went | Hours of searching on different servers | All logs in one place, searched by ID |
| The cloud bill goes up | Nobody can explain why | A budget alert and a cost report |

## How it works

![Architecture on AWS](docs/images/architecture.png)

| Question | Answer |
|---|---|
| The same payment arrives twice? | Redis recognises the ID. The first answer is returned and nothing is processed again. |
| The settlement worker stops? | Payments wait in Kafka until the worker is back. |
| Kafka stops? | The API stops approving and asks the e-wallet to retry. It never reports a payment as approved before it is recorded. |
| An API pod stops? | The other pod keeps serving, and Kubernetes starts a replacement. |

## Infrastructure

Everything on AWS is created with Terraform in `infra/`:

- **One EC2 server** in its own VPC, running Kubernetes (k3s)
- **No open inbound ports.** Access goes through AWS Session Manager instead of SSH
- **An IAM role with two managed policies**, so no access keys are stored on the server
- **Encrypted disk**, and tags on every resource for cost tracking
- **A budget of USD 20** with email alerts at 50% and 100%, based on usage before credits

## Monitoring

| Need | Tool |
|---|---|
| Is something wrong? | Email alert from CloudWatch |
| How serious is it? | Grafana dashboard with Prometheus metrics |
| What happened to one payment? | CloudWatch Logs, searched by transaction ID |

An error in the switch sends an email within a few minutes:

![Alert email from CloudWatch](docs/images/error-alert-email.png)

One payment, followed through every service. The repeated request is ignored:

![Log entries of one payment](docs/images/trace-one-transaction.png)

## What happened when a pod was deleted

I deleted one of the two API pods while sending ten payments. All ten were approved, and Kubernetes started a new pod by itself. It was 15 seconds old when I checked.

![Ten approved payments while a pod is replaced](docs/images/pod-replaced.png)

## What happened when Kafka stopped

![Test result with Kafka stopped](docs/images/kafka-outage-result.png)

- Approvals stopped for about one minute: 30 seconds of outage, and about 30 seconds until Kafka and the API were ready again.
- The settlement worker restarted once. Nothing was lost, because it saves the amount before it marks the event as read.
- Some requests still needed a retry after the recovery. The cause is not known yet and is the next thing to investigate.

## What I learned

- **Redis and Kafka do different jobs.** I mixed them up at first. Redis answers "have I seen this before?" and Kafka keeps the list of work to do.
- **Set up logging before you need it.** I searched for payment `TRX-015` and found nothing, because I sent it before the log group existed.
- **More pods do not always mean more speed.** Five pods on one small server still share the same 2 CPUs.
- **It is better to say "try again" than to say "approved" too early.** When Kafka was down, approving nothing was the correct result.

## Limits

- **One server.** If it fails, everything stops. Production needs several servers in different zones.
- **One Kafka broker and one Redis instance.** Production needs replicas of both.
- **CPU was the limit.** Going from 2 to 5 pods raised throughput only from about 270 to 305 payments per second, because all pods, and the load test itself, shared 2 CPUs.
- **Redis is not a permanent ledger.** A real switch also needs a database with a unique transaction ID.

## Run it on your computer

You need Docker.

```bash
docker compose build
docker compose up -d
docker compose run --rm tests
```

The tests cover repeated payments, changed amounts, late bank replies, declined payments and simultaneous copies.

## Repository

| Folder | Content |
|---|---|
| `app/` | API, bank simulator and settlement worker |
| `tests/` | End-to-end tests and the load test |
| `infra/` | Terraform for AWS |
| `k8s/` | Kubernetes manifests, with monitoring in `k8s/monitoring/` |
| `docs/` | Plan, decisions, runbook and cost report |

## Documentation

- [Implementation plan](docs/implementation-plan.md)
- [Decision log](docs/decision-log.md): why each tool was chosen, and what was given up
- [Runbook](docs/runbook.md): what to do when an alert arrives
- [Cost report](docs/cost-report.xlsx)

## About this project

I built this to learn how payment infrastructure runs on the cloud. An AI assistant helped me write the code. I ran every step and every test myself, and made sure I understood each one before moving on.
