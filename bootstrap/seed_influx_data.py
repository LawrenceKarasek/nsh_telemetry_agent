import os
from datetime import datetime, timezone

from influxdb_client import InfluxDBClient, Point, WritePrecision

url = os.getenv("INFLUXDB_URL", "http://localhost:8086")
token = os.getenv("INFLUXDB_TOKEN", "")
org = os.getenv("INFLUXDB_ORG", "local-org")
bucket = os.getenv("INFLUXDB_BUCKET", "meraki")

client = InfluxDBClient(url=url, token=token, org=org)
write_api = client.write_api()
now = datetime.now(timezone.utc)

points = [
    Point("serial_connection_stats")
        .tag("tenant_id", "tenant-demo")
        .tag("network_id", "net-001")
        .tag("serial", "Q3AC-VVNC-88NV")
        .field("assoc", 0)
        .field("auth", 1)
        .field("dhcp", 2)
        .field("dns", 0)
        .field("success", 47)
        .time(now, WritePrecision.S),
    Point("ssid_errors")
        .tag("tenant_id", "tenant-demo")
        .tag("network_id", "net-001")
        .tag("clientMac", "aa:bb:cc:dd:ee:01")
        .tag("serial", "Q3AC-VVNC-88NV")
        .field("ssidNumber", 0)
        .field("type", "assoc")
        .time(now, WritePrecision.S),
    Point("ssid_errors")
        .tag("tenant_id", "tenant-demo")
        .tag("network_id", "net-001")
        .tag("clientMac", "aa:bb:cc:dd:ee:02")
        .tag("serial", "Q3AC-VVNC-88NV")
        .field("ssidNumber", 0)
        .field("type", "assoc")
        .time(now, WritePrecision.S),
]

write_api.write(bucket=bucket, org=org, record=points)
client.close()
print("Seeded InfluxDB sample measurements")