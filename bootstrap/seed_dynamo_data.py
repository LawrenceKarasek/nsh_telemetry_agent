import os
import boto3

AWS_REGION = os.getenv("AWS_REGION", "us-east-1")
DDB_ENDPOINT_URL = os.getenv("DDB_ENDPOINT_URL")
TABLE_NAME = os.getenv("DDB_CONFIG_TABLE", "SSID_Config")

resource = boto3.resource("dynamodb", region_name=AWS_REGION, endpoint_url=DDB_ENDPOINT_URL)
table = resource.Table(TABLE_NAME)

items = [
    {
        "tenant_id": "tenant-demo",
        "location_ssid_key": "loc-001#0",
        "location_id": "loc-001",
        "network_id": "net-001",
        "ssid_number": 0,
        "ssid_config": {"name": "CorpWiFi", "authMode": "wpa2-enterprise"},
    },
    {
        "tenant_id": "tenant-demo",
        "location_ssid_key": "loc-001#1",
        "location_id": "loc-001",
        "network_id": "net-001",
        "ssid_number": 1,
        "ssid_config": {"name": "GuestWiFi", "authMode": "open"},
    },
    {
        "tenant_id": "tenant-demo",
        "location_ssid_key": "loc-002#0",
        "location_id": "loc-002",
        "network_id": "net-002",
        "ssid_number": 0,
        "ssid_config": {"name": "BranchWiFi", "authMode": "wpa2-psk"},
    },
]

for item in items:
    table.put_item(Item=item)
    print(f"Inserted {item['location_ssid_key']}")