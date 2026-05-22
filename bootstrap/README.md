# Bootstrap

This directory contains local development bootstrap resources for telemetry ingestion and storage.

## Local services

For local development, run **InfluxDB with Docker Compose** and run **DynamoDB Local directly via the JAR**, not through Docker. DynamoDB Local’s downloadable version is the standard local setup AWS documents, and it supports the same local endpoint workflow used by AWS SDKs and CLI commands.[web:480][web:325]

### InfluxDB

Start InfluxDB from this directory:

```bash
docker compose up -d influxdb
```

InfluxDB will be exposed on `http://localhost:8086`.[web:478]

### DynamoDB Local

Run DynamoDB Local directly on your machine with the downloadable JAR instead of Docker. DynamoDB Local supports local access through the normal DynamoDB APIs when you provide an endpoint override such as `http://127.0.0.1:8000`.[web:480][web:325]

#### 1. Download DynamoDB Local

Create a local directory and download the archive:

```bash
mkdir -p ~/dynamodb-local
cd ~/dynamodb-local
curl -O https://s3.us-west-2.amazonaws.com/dynamodb-local/dynamodb_local_latest.tar.gz
tar -xzf dynamodb_local_latest.tar.gz
```

AWS provides DynamoDB Local as a downloadable archive containing `DynamoDBLocal.jar` and the required native libraries.[web:480]

#### 2. Start DynamoDB Local

create a directory for local dynamodb: (creates (or ensures) a folder at: /Users/<your-username>/dynamodb-local)

mkdir -p ~/dynamodb-local

 cd ~/dynamodb-local

From the extracted directory, run:

```bash
java -Djava.library.path=./DynamoDBLocal_lib \
  -jar DynamoDBLocal.jar \
  -sharedDb \
  -port 8000
```

This starts DynamoDB Local on port 8000 using a shared local database file.[web:480][web:325]

#### 3. Export local environment variables

Before running bootstrap scripts, export local AWS-style settings in the same shell:

```bash
export DDB_ENDPOINT_URL=http://127.0.0.1:8000
export AWS_ACCESS_KEY_ID=local
export AWS_SECRET_ACCESS_KEY=local
export AWS_DEFAULT_REGION=us-east-1
```

AWS SDKs and CLI tools commonly still require credentials and a region for DynamoDB Local, even though the credential values can be dummy values.[web:325][web:436]

#### 4. Verify the local instance

List local tables:

```bash
aws dynamodb list-tables \
  --endpoint-url http://127.0.0.1:8000 \
  --region us-east-1
```

If the local instance is healthy, this should return a `TableNames` response, which may be empty on first startup.[web:455][web:489]

#### 5. Create bootstrap tables

From the `bootstrap/` directory:

```bash
../.venv/bin/python create_dynamodb_tables.py
```

This script should be run in the same shell where the local DynamoDB environment variables were exported.[web:325]

## Viewing local data

Useful ways to inspect your local DynamoDB instance:

- AWS CLI: `aws dynamodb list-tables --endpoint-url http://127.0.0.1:8000 --region us-east-1`.[web:489]
- Browser shell: open `http://localhost:8000/shell/` when DynamoDB Local is running.[web:480][web:479]
- GUI option: `dynamodb-admin` can connect to DynamoDB Local and provide a table browser.[web:485][web:483]

## Notes

- The `version:` field in `docker-compose.yml` is obsolete in modern Docker Compose and can be removed without changing runtime behavior.[web:433]
- If a script appears to hang while talking to local DynamoDB, verify that the JAR process is still running and that the endpoint and local AWS variables are exported in the current shell.[web:325]
