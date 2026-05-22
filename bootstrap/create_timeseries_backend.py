import os
import boto3

try:
    from influxdb_client import InfluxDBClient, BucketRetentionRules, Point, WritePrecision
except Exception:
    InfluxDBClient = None
    BucketRetentionRules = None
    Point = None
    WritePrecision = None

BACKEND = os.getenv("TIMESERIES_BACKEND", "timestream").lower()
AWS_REGION = os.getenv("AWS_REGION", "us-east-1")
TIMESTREAM_DATABASE = os.getenv("TIMESTREAM_DATABASE", "meraki")
TIMESTREAM_SSID_ERRORS_TABLE = os.getenv("TIMESTREAM_SSID_ERRORS_TABLE", "ssid_errors")
TIMESTREAM_SERIAL_STATS_TABLE = os.getenv("TIMESTREAM_SERIAL_STATS_TABLE", "serial_connection_stats")
MEMORY_HOURS = int(os.getenv("TIMESTREAM_MEMORY_HOURS", "24"))
MAGNETIC_DAYS = int(os.getenv("TIMESTREAM_MAGNETIC_DAYS", "30"))
INFLUXDB_URL = os.getenv("INFLUXDB_URL", "http://localhost:8086")
INFLUXDB_TOKEN = os.getenv("INFLUXDB_TOKEN", "")
INFLUXDB_ORG = os.getenv("INFLUXDB_ORG", "local-org")
INFLUXDB_BUCKET = os.getenv("INFLUXDB_BUCKET", "meraki")
INFLUXDB_RETENTION_SECONDS = int(os.getenv("INFLUXDB_RETENTION_SECONDS", "0"))


def create_timestream():
    client = boto3.client("timestream-write", region_name=AWS_REGION)
    try:
        client.create_database(DatabaseName=TIMESTREAM_DATABASE)
        print(f"Created database: {TIMESTREAM_DATABASE}")
    except client.exceptions.ConflictException:
        print(f"Database already exists: {TIMESTREAM_DATABASE}")

    retention = {
        "MemoryStoreRetentionPeriodInHours": MEMORY_HOURS,
        "MagneticStoreRetentionPeriodInDays": MAGNETIC_DAYS,
    }

    for table_name in [TIMESTREAM_SSID_ERRORS_TABLE, TIMESTREAM_SERIAL_STATS_TABLE]:
        try:
            client.create_table(
                DatabaseName=TIMESTREAM_DATABASE,
                TableName=table_name,
                RetentionProperties=retention,
            )
            print(f"Created table: {TIMESTREAM_DATABASE}.{table_name}")
        except client.exceptions.ConflictException:
            print(f"Table already exists: {TIMESTREAM_DATABASE}.{table_name}")


def create_influx():
    if InfluxDBClient is None:
        raise RuntimeError("influxdb-client is not installed. pip install influxdb-client")

    client = InfluxDBClient(url=INFLUXDB_URL, token=INFLUXDB_TOKEN, org=INFLUXDB_ORG)
    orgs_api = client.organizations_api()
    buckets_api = client.buckets_api()

    org = next((o for o in orgs_api.find_organizations() if o.name == INFLUXDB_ORG), None)
    if not org:
        org = orgs_api.create_organization(name=INFLUXDB_ORG)
        print(f"Created organization: {INFLUXDB_ORG}")
    else:
        print(f"Organization already exists: {INFLUXDB_ORG}")

    bucket = next((b for b in buckets_api.find_buckets().buckets if b.name == INFLUXDB_BUCKET), None)
    if not bucket:
        retention_rules = []
        if INFLUXDB_RETENTION_SECONDS > 0:
            retention_rules = [BucketRetentionRules(type="expire", every_seconds=INFLUXDB_RETENTION_SECONDS)]
        buckets_api.create_bucket(bucket_name=INFLUXDB_BUCKET, org_id=org.id, retention_rules=retention_rules)
        print(f"Created bucket: {INFLUXDB_BUCKET}")
    else:
        print(f"Bucket already exists: {INFLUXDB_BUCKET}")

    print("Logical measurements to use inside the bucket:")
    print("- ssid_errors")
    print("- serial_connection_stats")
    client.close()


def main():
    if BACKEND == "influxdb":
        create_influx()
    elif BACKEND == "timestream":
        create_timestream()
    else:
        raise ValueError("TIMESERIES_BACKEND must be either 'influxdb' or 'timestream'")


if __name__ == "__main__":
    main()