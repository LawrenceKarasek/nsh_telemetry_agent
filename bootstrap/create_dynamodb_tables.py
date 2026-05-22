import os
import sys
import time
import boto3
from botocore.exceptions import ClientError

AWS_REGION = os.getenv("AWS_REGION", "us-east-1")
DDB_ENDPOINT_URL = os.getenv("DDB_ENDPOINT_URL")
LOCATIONS_TABLE = os.getenv("DDB_LOCATIONS_TABLE", "Locations")
BATCH_TABLE = os.getenv("DDB_BATCH_TABLE", "BatchCounter")
SSID_CONFIG_TABLE = os.getenv("DDB_CONFIG_TABLE", "SSID_Config")
RUNS_TABLE = os.getenv("DDB_RUNS_TABLE", "TelemetryRuns")
LOCATIONS_GSI_NAME = os.getenv("LOCATIONS_GSI_NAME", "tenant-batch-index")
BILLING_MODE = os.getenv("DDB_BILLING_MODE", "PAY_PER_REQUEST")


def ddb_client():
    kwargs = {"region_name": AWS_REGION}
    if DDB_ENDPOINT_URL:
        kwargs["endpoint_url"] = DDB_ENDPOINT_URL
    return boto3.client("dynamodb", **kwargs)


def table_exists(client, table_name: str) -> bool:
    try:
        client.describe_table(TableName=table_name)
        return True
    except client.exceptions.ResourceNotFoundException:
        return False


def wait_for_table(client, table_name: str):
    waiter = client.get_waiter("table_exists")
    waiter.wait(TableName=table_name)


def create_locations_table(client):
    if table_exists(client, LOCATIONS_TABLE):
        print(f"Table already exists: {LOCATIONS_TABLE}")
        return

    params = {
        "TableName": LOCATIONS_TABLE,
        "BillingMode": BILLING_MODE,
        "KeySchema": [
            {"AttributeName": "tenant_id", "KeyType": "HASH"},
            {"AttributeName": "location_key", "KeyType": "RANGE"},
        ],
        "AttributeDefinitions": [
            {"AttributeName": "tenant_id", "AttributeType": "S"},
            {"AttributeName": "location_key", "AttributeType": "S"},
            {"AttributeName": "batch_network_key", "AttributeType": "S"},
        ],
        "GlobalSecondaryIndexes": [
            {
                "IndexName": LOCATIONS_GSI_NAME,
                "KeySchema": [
                    {"AttributeName": "tenant_id", "KeyType": "HASH"},
                    {"AttributeName": "batch_network_key", "KeyType": "RANGE"},
                ],
                "Projection": {"ProjectionType": "ALL"},
            }
        ],
    }

    if BILLING_MODE != "PAY_PER_REQUEST":
        params["ProvisionedThroughput"] = {"ReadCapacityUnits": 5, "WriteCapacityUnits": 5}
        params["GlobalSecondaryIndexes"][0]["ProvisionedThroughput"] = {"ReadCapacityUnits": 5, "WriteCapacityUnits": 5}

    client.create_table(**params)
    wait_for_table(client, LOCATIONS_TABLE)
    print(f"Created table: {LOCATIONS_TABLE}")


def create_batch_table(client):
    if table_exists(client, BATCH_TABLE):
        print(f"Table already exists: {BATCH_TABLE}")
        return

    params = {
        "TableName": BATCH_TABLE,
        "BillingMode": BILLING_MODE,
        "KeySchema": [
            {"AttributeName": "counter_name", "KeyType": "HASH"},
        ],
        "AttributeDefinitions": [
            {"AttributeName": "counter_name", "AttributeType": "S"},
        ],
    }
    if BILLING_MODE != "PAY_PER_REQUEST":
        params["ProvisionedThroughput"] = {"ReadCapacityUnits": 5, "WriteCapacityUnits": 5}

    client.create_table(**params)
    wait_for_table(client, BATCH_TABLE)
    print(f"Created table: {BATCH_TABLE}")


def create_ssid_config_table(client):
    if table_exists(client, SSID_CONFIG_TABLE):
        print(f"Table already exists: {SSID_CONFIG_TABLE}")
        return

    params = {
        "TableName": SSID_CONFIG_TABLE,
        "BillingMode": BILLING_MODE,
        "KeySchema": [
            {"AttributeName": "tenant_id", "KeyType": "HASH"},
            {"AttributeName": "location_ssid_key", "KeyType": "RANGE"},
        ],
        "AttributeDefinitions": [
            {"AttributeName": "tenant_id", "AttributeType": "S"},
            {"AttributeName": "location_ssid_key", "AttributeType": "S"},
            {"AttributeName": "network_id", "AttributeType": "S"},
        ],
        "GlobalSecondaryIndexes": [
            {
                "IndexName": "network_id-index",
                "KeySchema": [
                    {"AttributeName": "network_id", "KeyType": "HASH"},
                ],
                "Projection": {"ProjectionType": "ALL"},
            }
        ],
    }
    if BILLING_MODE != "PAY_PER_REQUEST":
        params["ProvisionedThroughput"] = {"ReadCapacityUnits": 5, "WriteCapacityUnits": 5}
        params["GlobalSecondaryIndexes"][0]["ProvisionedThroughput"] = {"ReadCapacityUnits": 5, "WriteCapacityUnits": 5}

    client.create_table(**params)
    wait_for_table(client, SSID_CONFIG_TABLE)
    print(f"Created table: {SSID_CONFIG_TABLE}")


def create_runs_table(client):
    if table_exists(client, RUNS_TABLE):
        print(f"Table already exists: {RUNS_TABLE}")
        return

    params = {
        "TableName": RUNS_TABLE,
        "BillingMode": BILLING_MODE,
        "KeySchema": [
            {"AttributeName": "run_key", "KeyType": "HASH"},
        ],
        "AttributeDefinitions": [
            {"AttributeName": "run_key", "AttributeType": "S"},
        ],
    }
    if BILLING_MODE != "PAY_PER_REQUEST":
        params["ProvisionedThroughput"] = {"ReadCapacityUnits": 5, "WriteCapacityUnits": 5}

    client.create_table(**params)
    wait_for_table(client, RUNS_TABLE)
    print(f"Created table: {RUNS_TABLE}")


def main():
    client = ddb_client()
    try:
        create_locations_table(client)
        create_batch_table(client)
        create_ssid_config_table(client)
        create_runs_table(client)
        print("All DynamoDB tables are ready.")
    except ClientError as exc:
        print(f"DynamoDB error: {exc}")
        sys.exit(1)


if __name__ == "__main__":
    main()