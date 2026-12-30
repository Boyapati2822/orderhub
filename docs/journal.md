# Journal

## 2026-11-17 (Day 1)

- Built: Set up the orderhub monorepo with uv, the tooling, and a README.
- Confused by: pip and uv 
- Open question: none

## 2026-11-19 (Day 2)

- Built: Domain models OrderItem, Customer, Product, and Order in services/orders/models.py. OrderItem rejects quantity 0 or less. Order.total() computes the total from the items and product prices. 6 pytest tests pass.

## 2026-11-19 (Day 3)

- Built: Raw HTTP server with http.server (GET, POST, 411 on missing Content-Length) and an httpx client. Findings in docs/http-notes.md.

## Day 4: FastAPI products and orders

Built FastAPI products CRUD (create, list, get, update, delete) with 404s on missing ids, plus POST /orders that rejects unknown product ids. Store is in memory for now.

## Day 5: Unit tests and first CI pipeline

Wrote pytest tests for the products and orders API with FastAPI TestClient, covering every route and its 404, 409, and 422 cases. Coverage is 100% for services/orders. Added a GitHub Actions workflow that runs ruff and pytest on every push and pull request.

## Day 6: SQL and PostgreSQL

Ran Postgres 16 with pgvector in Docker. Wrote the schema for customers, products, orders and order_items with primary and foreign keys, plus seed data and 10 practice queries (joins, GROUP BY, window function). EXPLAIN showed Hash Join and Seq Scan on the small tables. Open question: when an index on order_items.order_id starts to pay off.

## Day 7: SQLAlchemy models and Alembic migrations
Mapped the four tables (products, customers, orders, order_items) to SQLAlchemy 2 classes in services/orders/db.py. Created two Alembic migrations and applied them to the orderhub_orm database. Money uses Numeric(10,2), not float, because float cannot store decimal currency amounts exactly. The database URL comes from the DATABASE_URL value in the .env file, read by load_dotenv().

## Day 8: Postgres persistence in the API
Product routes now read and write Postgres through ProductRepository. Tests use a fake repository, so they don't touch the database. Errors go through one Problem Details handler. Open question: should commit() move from the repository to the service layer?

## Rebuild: clean layout from scratch (2026-12-06 to 2026-12-08)
The old code mixed Pydantic models, table classes and database code, so I deleted it and rebuilt in plan order. Pydantic classes stay in models.py, SQLAlchemy table classes moved to tables.py, and db.py only has the engine, SessionLocal and get_db. ProductRepository and OrderRepository hold all the database code, and main.py only handles HTTP. GET /products has page, size and a name filter. Tests swap in fake repositories with dependency_overrides, so 22 tests pass without Postgres. Learned: Base.metadata.create_all only creates missing tables, while an Alembic migration can also alter existing ones and is versioned in alembic_version.

## ## Day 9: integration tests with Testcontainers (2026-12-08)
- Added Testcontainers fixtures in tests/integration/conftest.py: a session fixture starts a Postgres container, creates the tables and yields the engine; after all tests the engine is disposed and the container is stopped and removed.
- An autouse fixture truncates the tables before each test so tests don't affect each other.
- 7 integration tests for ProductRepository and OrderRepository run against a real database.
- Learned: unit tests with fake repos missed a broken ilike query; the integration test caught it.
- CI: integration tests run in a separate job that fails if coverage drops below 80%.

## 2026-12-17 - Week 2 Day 5: caching and API robustness
- Built: Redis cache-aside for GET /products/{id} (TTL 300s, cache deleted on PUT/DELETE); ETag + If-None-Match returning 304; Idempotency-Key on POST /orders (response saved in Redis for 24h, retries return the same order); all routes moved under /v1 with APIRouter.
- Tests: FakeRedis monkeypatched in the autouse fixture so unit tests don't need a real Redis; 25 unit + 7 integration pass.
- Confusing: Redis only stores strings, so Pydantic objects must be turned into JSON before saving.

## Week 3 Day 1: Docker (2026-12-19)

-Built: .dockerignore and a multi-stage Dockerfile for orders-service (services/orders/Dockerfile). Stage 1 installs dependencies with uv; stage 2 is a clean python:3.11-slim that copies only the code and .venv, runs as a non-root user (appuser), and has a HEALTHCHECK on /health.
-Image size: naive single-stage 459MB -> multi-stage 59.7MB.
-Learned: inside a container uvicorn must bind to 0.0.0.0; with 127.0.0.1 the browser got "connection reset". Copying uv.lock before the code keeps the dependency install cached.

## Week 3 Day 2: Docker Compose + Makefile (2026-12-19)

* Built: deploy/compose/docker-compose.yml with db (pgvector pg16), redis (redis:7) and orders (built from services/orders/Dockerfile). db and redis have healthchecks; orders uses depends_on with condition service_healthy, and its command runs alembic upgrade head before uvicorn.
* Makefile at repo root: make up, make down, make test (32 tests pass).
* Learned: Compose creates a default network, so services reach each other by service name (db:5432, redis:6379). The pgdata named volume kept product 1 after make down / make up.
* Confused by: Makefile commands must be indented with a Tab; PyCharm inserted spaces, giving "missing separator".

## Week 3 Day 3: GitHub Actions in depth (2026-12-20)

* Built: .github/workflows/image.yml builds the orders image, scans it with Trivy (CRITICAL/HIGH, fails the job), and on push to main logs in to ghcr.io with GITHUB_TOKEN and pushes ghcr.io/boyapati2822/orderhub-orders:<commit SHA>. On PRs it only builds and scans.
* ci.yml: uv dependency cache (enable-cache on setup-uv).
* Dependabot weekly for uv, docker and github-actions; CodeQL default setup enabled for Python and Actions.
* Learned: permissions sets what the per-run GITHUB_TOKEN can do (packages: write to push); `if: github.event_name == 'push'` skips the push on PRs.

## W3D4: Kubernetes with kind (2026-12-26)
- Created a local Kubernetes cluster with kind.
- Wrote YAML files in deploy/k8s/ to run Postgres, Redis and the orders API in the cluster.
- Opened the API on my Mac with kubectl port-forward. Health check and products worked.
- Problem: the image from GitHub was built for Intel/AMD chips (amd64), but my Mac is arm64, so the pod could not pull it.
- Fix: built the image on my Mac and copied it into the cluster with `kind load docker-image`.

Week 3 Day 5: probes, limits, ingress, Kustomize (2026-12-27)

* Added exec before uvicorn so the pod stops in 1 s instead of 30 s.
* Added readiness and liveness probes on /health.
* Added CPU and memory limits to orders.
* Installed the nginx Ingress controller and an Ingress for orders.
* Moved the YAML to deploy/k8s/base; overlays/dev runs 2 orders pods.
* Rolling update and rollback commands:
  kubectl set image deployment/orders orders=ghcr.io/boyapati2822/orderhub-orders:broken -n orderhub
  kubectl rollout status deployment/orders -n orderhub
  kubectl rollout history deployment/orders -n orderhub
  kubectl rollout undo deployment/orders -n orderhub

Week 4 Day 1: Kafka fundamentals (2026-12-29)

* Added Kafka (apache/kafka 4.4.0, KRaft mode, no ZooKeeper) to Compose on port 9092.
* Created topic orders-test with 3 partitions.
* Producer: the same key always went to the same partition, and offsets kept growing per partition.
* Consumer: a group saves its offsets, so a restart reads only new messages; a new group reads everything from offset 0.
* Two consumers in one group split the 3 partitions; with 4 consumers, one got nothing.
* Stopping a consumer: after ~45 s without heartbeats Kafka rebalanced and the idle one took over its partition.

Week 4 Day 2: outbox pattern and order events (2026-12-30)

* Dual-write problem: saving to Postgres and Kafka separately can lose events. Fixed with a transactional outbox: the order change and its event row are saved in one commit.
* order.created (in create) and order.status_changed (new PATCH /v1/orders/{id}/status) both write to the outbox table.
* services/orders/relay.py polls unsent rows, sends them to topic order-events (key = order_id, headers event_id/event_type), and marks published_at only after the delivery callback confirms.
* Tested live: relay stopped, Kafka stopped, and a 5 s delivery timeout. No event was lost; rows stayed unsent and were retried.
* Delivery is at-least-once (a duplicate order.created is visible in Kafka), so the Day 3 consumer must dedup by event_id.
* Fixed a clock bug: published_at now uses Postgres now(), like created_at.

Week 4 Day 3: notification service, idempotent consumer + DLQ (2026-12-30)

* New notifications table (event_id UNIQUE) + migration; consumer group "notifications" reads order-events.
* Dedup by event_id: a redelivered event hits the UNIQUE constraint (IntegrityError) and is skipped, so no second email. Save first, email only after a successful save.
* Manual offset commit (enable.auto.commit False), only after the message is fully handled. Auto-commit can mark a message done before it's processed.
* Poison messages (no headers, unknown event type) go to order-events.dlq with the original key/value and an "error" header, then the offset is committed.
* Retries: 3 tries, 2 s apart, on OperationalError (Postgres down), then DLQ. Seen live: ignoring the retry result sent an email for an unsaved event.
* Open: if the process crashes after the save but before the email, that email is lost (fix: email provider idempotency key).