import os
from typing import Any, Dict, List, Optional

import boto3
from boto3.dynamodb.conditions import Key


class DynamoDBAdapter:
    def __init__(self):
        self.resource = boto3.resource("dynamodb", region_name=os.getenv("AWS_REGION", "us-east-1"))
        self.config_table = self.resource.Table(os.environ["DDB_CONFIG_TABLE"])
        self.locations_table = self.resource.Table(os.environ["DDB_LOCATIONS_TABLE"])
        self.runs_table = self.resource.Table(os.environ["DDB_RUNS_TABLE"])

    def load_networks_for_tenant(self, tenant_id: str) -> List[Dict[str, Any]]:
        resp = self.config_table.query(KeyConditionExpression=Key("tenant_id").eq(tenant_id))
        items = resp.get("Items", [])
        networks = []
        seen = set()
        for item in items:
            location_id = item.get("location_id")
            network_id = item.get("network_id")
            if not location_id or not network_id:
                continue
            key = (location_id, network_id)
            if key in seen:
                continue
            seen.add(key)
            networks.append({
                "tenant_id": tenant_id,
                "location_id": location_id,
                "network_id": network_id,
            })
        return networks

    def load_ssid_config(self, tenant_id: str, location_id: str, ssid_number: int) -> Optional[Dict[str, Any]]:
        location_ssid_key = f"{location_id}#{ssid_number}"
        resp = self.config_table.get_item(
            Key={
                "tenant_id": tenant_id,
                "location_ssid_key": location_ssid_key,
            }
        )
        item = resp.get("Item")
        return item.get("ssid_config") if item else None

    def acquire_run_lock(self, tenant_id: str, window_start: str) -> bool:
        run_key = f"{tenant_id}#{window_start}"
        try:
            self.runs_table.put_item(
                Item={"run_key": run_key, "tenant_id": tenant_id, "window_start": window_start},
                ConditionExpression="attribute_not_exists(run_key)",
            )
            return True
        except Exception:
            return False

    def write_locations(self, documents: List[Dict[str, Any]]) -> None:
        with self.locations_table.batch_writer() as batch:
            for doc in documents:
                location_key = f"{doc['network_id']}#{doc['timestamp']}#{doc['batch_number']}"
                batch.put_item(
                    Item={
                        "tenant_id": doc["tenant_id"],
                        "location_key": location_key,
                        "location_id": doc.get("location_id"),
                        "network_id": doc["network_id"],
                        "timestamp": doc["timestamp"],
                        "batch_number": doc["batch_number"],
                        "window_start": doc.get("window_start"),
                        "window_end": doc.get("window_end"),
                        "error_data": doc.get("error_data", {}),
                        "connection_data": doc.get("connection_data", []),
                        "ssids": doc.get("ssids", []),
                        "serials": doc.get("serials", []),
                        "config_data": doc.get("config_data", []),
                    }
                )