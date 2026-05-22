import json
from datetime import datetime


def build_location_output_item(
    tenant_id: str,
    location_id: str,
    network_id: str,
    batch_number: int,
    error_data: dict,
    connection_data: list,
    ssids: list,
    serials: list,
    config_data: list,
    location_meta: dict,
) -> dict:
    return {
        "tenant_id": tenant_id,
        "location_key": f"NETWORK#{network_id}#BATCH#{batch_number}",
        "batch_network_key": f"BATCH#{batch_number}#NETWORK#{network_id}",
        "location_id": location_id,
        "network_id": network_id,
        "batch_number": batch_number,
        "timestamp": datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%S.%f"),
        "error_data": error_data,
        "connection_data": connection_data,
        "ssids": ssids,
        "serials": serials,
        "config_data": config_data,
        "name": location_meta.get("name"),
        "Customer Site Id": location_meta.get("Customer Site Id"),
        "Location Street": location_meta.get("Location Street"),
        "Location Street2": location_meta.get("Location Street2"),
        "Location City": location_meta.get("Location City"),
        "Location State": location_meta.get("Location State"),
        "Location Zip (Postal Code)": location_meta.get("Location Zip (Postal Code)"),
        "Location Country": location_meta.get("Location Country"),
        "Latitude": location_meta.get("Latitude"),
        "Longitude": location_meta.get("Longitude"),
    }


if __name__ == "__main__":
    item = build_location_output_item(
        tenant_id="tenant-demo",
        location_id="L_1001",
        network_id="N_12345",
        batch_number=105,
        error_data={"error_type": "dns", "value": 3},
        connection_data=[
            {"type": "assoc", "percentage_val": 2.1, "is_critical": False},
            {"type": "dns", "percentage_val": 12.7, "is_critical": True},
            {"type": "success", "percentage_val": 70.9, "is_critical": False},
        ],
        ssids=[
            {
                "ssidNumber": 3,
                "types": [
                    {
                        "type": "dns",
                        "count": 84,
                        "clientMac_count": 29,
                        "serial_count": 7,
                        "percent_error": 63.2,
                    }
                ],
            }
        ],
        serials=[
            {
                "serial": "Q2XX-AAAA-BBBB",
                "connectionStats": {"assoc": 1, "dns": 14, "success": 74},
            }
        ],
        config_data=[
            {
                "ssid_number": 3,
                "error_type": "dns",
                "ssid_config": {
                    "name": "Corporate WiFi",
                    "authMode": "wpa2-enterprise",
                    "dnsRewrite": False,
                    "vlan": 120,
                },
            }
        ],
        location_meta={
            "name": "Los Angeles Main Office",
            "Customer Site Id": "SITE-1001",
            "Location Street": "123 Main St",
            "Location Street2": "Suite 400",
            "Location City": "Los Angeles",
            "Location State": "CA",
            "Location Zip (Postal Code)": "90017",
            "Location Country": "US",
            "Latitude": "34.0522",
            "Longitude": "-118.2437",
        },
    )
    print(json.dumps(item, indent=2))