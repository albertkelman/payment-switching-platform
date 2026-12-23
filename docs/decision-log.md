# Decision Log

Each entry records what was decided, why, and what was given up.

## 1. Use Redis to detect repeated transactions

- **Decision:** Store each transaction ID in Redis before processing it.
- **Why:** The check runs on every request, so it has to be fast. Redis keeps data in memory and can expire old IDs automatically.
- **Trade-off:** Redis is a fast duplicate check, not a permanent ledger. A production system also needs a unique transaction ID in its main database.

## 2. Use Kafka between the API and settlement

- **Decision:** The API writes results to Kafka, and a separate worker calculates settlement.
- **Why:** The e-wallet does not wait for settlement. Events stay in Kafka while the worker is down.
- **Trade-off:** The worker can receive an event more than once, so it must also ignore repeated IDs.

## 3. Run Kafka inside the cluster instead of Amazon MSK

- **Decision:** Run one Kafka broker in Kubernetes.
- **Why:** Amazon MSK is not included in the AWS free plan used for this project.
- **Trade-off:** One broker has no redundancy. A production design needs at least three brokers in different zones.

## 4. Use k3s on one EC2 server instead of Amazon EKS

- **Decision:** Install k3s, a lightweight Kubernetes distribution, on one server.
- **Why:** The EKS control plane costs USD 0.10 per hour before any server is added. k3s uses the same Kubernetes manifests.
- **Trade-off:** If the server fails, the whole platform stops. Production needs several servers in different zones.

## 5. Use Terraform for infrastructure

- **Decision:** Create all AWS resources with Terraform.
- **Why:** The environment can be reviewed, recreated and removed from code. This also reduces the risk of leaving a paid resource behind.
- **Trade-off:** The state file has to be kept safe and must not be pushed to GitHub.

## 6. Use the Sydney region

- **Decision:** Run the demo in Sydney (`ap-southeast-2`).
- **Why:** My AWS account was already set up there, and the demo contains no real data.
- **Trade-off:** A real payment system for Indonesia should run in Jakarta (`ap-southeast-3`), to be closer to users and to follow local data rules.
