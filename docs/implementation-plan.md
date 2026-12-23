# Implementation Plan

| | |
|---|---|
| Owner | Albert Kelman Sitorus |
| AWS spending limit | USD 20 |

## Objective

Build a working payment switch that proves three things:

1. The same transaction sent twice is processed once.
2. Transactions recorded in Kafka are still settled after the worker stops and restarts.
3. Any transaction can be found in the logs by its ID.

## Scope

**Built and tested in this project:** switch API, settlement worker, bank simulator, Redis, Kafka, Kubernetes on one AWS server, dashboards, alerts, load test and cost report.

**Design only:** multi-zone high availability, managed Kafka, disaster recovery and the capacity needed for a large national switch. These are listed under Limits in the README and are not deployed.

## Phases and checks

A phase is finished only when its check has passed.

| Phase | Deliverable | Check before moving on | Estimate |
|---|---|---|---|
| 0. Planning | Repository, plan, decision log | Documents are on GitHub | 45 min |
| 1. Local application | API, worker, Redis and Kafka in Docker Compose | A repeated transaction ID does not change the settlement total | 1.5-2 h |
| 2. AWS infrastructure | Budget alert, network, server and access roles in Terraform | Server is reachable and all resources are tagged | 1-1.5 h |
| 3. Kubernetes | Manifests, health checks, autoscaling | A deleted API pod is replaced automatically | 1.5-2 h |
| 4. Monitoring and logging | Dashboard, alert, saved log query | One transaction is found by ID | 1-1.5 h |
| 5. Testing | Load test, worker failure test, runbook | Settlement total matches the accepted transactions | 1 h |
| 6. Reporting | Cost report, case study, final README | AWS resources are destroyed and the cost is recorded | 1.5-2 h |

## Cost plan

| Item | Estimate |
|---|---|
| One `m7i-flex.large` server, Sydney region | About USD 0.12 per hour |
| Server, disk and public IP together | About USD 0.13 per hour |
| 24 hours of running time | About USD 3 |

The budget alert is created before the server. The server is destroyed when the demo evidence has been collected.

## Risks

| Risk | Effect | Response |
|---|---|---|
| Server left running | Credits are used up | Budget alert, and a teardown step in Phase 6 |
| 8 GB of memory is not enough | Kafka or the API restarts | Set memory limits and run one Kafka broker |
| Credentials pushed to GitHub | Account can be misused | Ignore variable and state files, use IAM roles on the server |
| Phase takes longer than planned | Deadline is missed | Finish Phases 0-3 first, then 4, 6 and 5 |

## Rollback

- **Application:** return to the previous image version in Kubernetes.
- **Infrastructure:** run `terraform destroy`, then recreate from code.
