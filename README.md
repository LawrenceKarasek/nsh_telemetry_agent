# Telemetry Platform

This repository contains a scheduled telemetry processing system for Wi-Fi outage detection and configuration-aware analysis. The platform is designed to run as an ECS Fargate worker that reads scheduled jobs from Amazon SQS, queries time-series telemetry, applies outage rules, and writes normalized results to DynamoDB. [web:103][web:114]

## Repository layout

The repository is intended to be structured into three main areas:

- `app/` — the deployable telemetry application that runs in ECS Fargate and processes SQS messages. [web:103]
- `bootstrap/` — scripts for creating local and production data dependencies, including DynamoDB, InfluxDB, and Amazon Timestream resources. [web:115][web:122][web:53]
- `infra/` — infrastructure as code for provisioning AWS resources such as ECS, SQS, EventBridge Scheduler, IAM, and logging. [web:151]

Example structure:

```text
telemetry-platform/
├── README.md
├── app/
├── bootstrap/
├── infra/
└── tests/
```

## Architecture

The runtime flow is:

1. EventBridge Scheduler publishes a job message on a schedule. [web:114]
2. Amazon SQS buffers the scheduled work. [web:37]
3. The ECS Fargate worker polls SQS, processes a tenant and time window, and writes results. [web:103][web:107]
4. DynamoDB stores config, batch counters, run locks, and normalized output. [web:55][web:115]
5. In local development, InfluxDB stores telemetry; in production, Amazon Timestream stores telemetry. [web:53][web:124]

## Components

### App

The app is the application runtime. It contains the LangGraph orchestration flow, DynamoDB adapter, time-series adapter, business rules, Dockerfile, and runtime configuration. The app is the only part that should be packaged into the ECS container image. [web:103][web:153]

### Bootstrap

Bootstrap contains setup and seeding scripts. It is used for local environment preparation and production initialization, not for runtime execution inside ECS. Keeping setup code separate from application runtime code makes the project easier to maintain and reason about. [web:152][web:164]

### Infrastructure

Infrastructure code should define queueing, scheduling, container execution, IAM permissions, autoscaling, and logging. Keeping IaC in its own folder helps separate deployment ownership from application logic. [web:151][web:157]

## Local development

A typical local flow is:

1. Start DynamoDB Local and InfluxDB with Docker Compose from the `bootstrap/` folder. [web:53]
2. Run the bootstrap scripts to create tables and seed sample data. [web:115][web:122]
3. Run the worker locally against the local dependencies.

## Deployment summary

The production deployment model uses EventBridge Scheduler to enqueue jobs, Amazon SQS to buffer work, and ECS Fargate to run the worker process. This is a standard background-worker pattern that supports retries, buffering, and scaling based on queue depth. [web:114][web:103][web:107]

## Documentation map

- `app/README.md` — how to run, configure, and deploy the worker
- `bootstrap/README.md` — how to create and seed local or production data stores
- `infra/README.md` — how to provision AWS infrastructure
