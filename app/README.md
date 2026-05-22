# src/Telemetry_worker

This directory contains the deployable telemetry worker application. The worker polls Amazon SQS, loads SSID configuration from DynamoDB, queries telemetry from InfluxDB locally or Amazon Timestream in production, applies outage rules, and writes normalized results back to DynamoDB. [web:103][web:53][web:124]

## Files

Expected files in this directory:

- `worker.py` — long-running SQS polling process for ECS Fargate. [web:103]
- `graph_app.py` — reusable LangGraph workflow and execution entrypoint.
- `db_adapter.py` — DynamoDB access for config, run locks, and normalized output.
- `timeseries_adapter.py` — time-series backend abstraction for InfluxDB or Timestream.
- `rules.py` — telemetry aggregation and outage classification logic.
- `batch.py` — batch counter access.
- `Dockerfile` — ECS container image build.
- `requirements.txt` — Python dependencies.
- `.env.example` — worker runtime configuration.
- `scheduler_message_example.json` — example SQS payload.

## Runtime responsibilities

The worker is responsible for:

- Polling SQS with long polling. [web:103]
- Processing one scheduled job at a time.
- Enforcing idempotency with a DynamoDB run-lock table.
- Querying telemetry for a bounded time window.
- Writing normalized output documents to DynamoDB.
- Respecting ECS shutdown by stopping after the current message when it receives `SIGTERM`. Graceful shutdown handling is important for ECS workloads. [web:106]

## Environment variables

The worker expects runtime variables such as:

- AWS and queue config: `AWS_REGION`, `SQS_QUEUE_URL`, `SQS_VISIBILITY_TIMEOUT`, `SQS_WAIT_TIME_SECONDS`
- Window config: `DEFAULT_WINDOW_MINUTES`
- DynamoDB config: `DDB_CONFIG_TABLE`, `DDB_LOCATIONS_TABLE`, `DDB_BATCH_TABLE`, `DDB_RUNS_TABLE`, `BATCH_COUNTER_KEY`
- Time-series config: `TIMESERIES_BACKEND`, plus either InfluxDB or Timestream settings

Use `.env.example` in this directory as the runtime reference.

## DynamoDB schema expected

The worker assumes these DynamoDB tables exist:

| Table | Key design | Purpose |
|---|---|---|
| `SSID_Config` | PK `tenant_id`, SK `location_ssid_key` | SSID config lookup by `location_id#ssid_number` |
| `Locations` | PK `tenant_id`, SK `location_key` | Normalized output documents |
| `BatchCounter` | PK `counter_name` | Monotonic batch counter |
| `TelemetryRuns` | PK `run_key` | Idempotency lock per tenant/window |

This key design matches the bootstrap package and avoids ambiguous SSID lookups. DynamoDB access patterns are best modeled directly in the table key design. [web:55][web:115]

## Time-series schema expected

### Local InfluxDB

The worker expects one bucket with these logical measurements:

- `ssid_errors`
- `serial_connection_stats` [web:53]

### Production Timestream

The worker expects one database with these tables:

- `ssid_errors`
- `serial_connection_stats` [web:122][web:124]

Recommended modeling:

- `ssid_errors` — event rows containing `tenant_id`, `network_id`, `ssidNumber`, `type`, `clientMac`, `serial`, `time`
- `serial_connection_stats` — multi-measure rows containing `tenant_id`, `network_id`, `serial`, `assoc`, `auth`, `dhcp`, `dns`, `success`, `time` [web:77][web:78][web:81]

## Local run

Typical local run flow:

1. Start local dependencies from `../bootstrap/`. [web:53]
2. Export environment variables from `worker/.env.example`.
3. Run the worker:

```bash
python worker.py
```

## Docker

Build the worker image with:

```bash
docker build -t telemetry-worker .
```

The image is intended to be used in an ECS Fargate task definition. Containerized Python apps are typically easier to deploy consistently when the runtime and dependencies are bundled into the image. [web:150][web:153]

## Scheduler message format

Example SQS payload:

```json
{
  "tenant_id": "tenant-demo",
  "window_start": "2026-05-18T05:00:00Z",
  "window_end": "2026-05-18T05:05:00Z",
  "run_type": "telemetry_batch"
}
```

Using explicit time windows avoids overlap from repeatedly querying a rolling period on every scheduled run.

## Deployment notes

The worker should run as an ECS Fargate service that polls SQS. Visibility timeout must be longer than the worst-case processing time, and a DLQ should be configured for retry exhaustion. This pattern is commonly used for background workers because it supports buffering and scaling based on queue depth. [web:103][web:107][web:109]
