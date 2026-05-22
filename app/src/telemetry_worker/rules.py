from typing import Any, Dict, List


def build_document_base(tenant_id: str, location_id: str, network_id: str, timestamp: str, batch_number: int, window_start: str, window_end: str) -> Dict[str, Any]:
    return {
        "tenant_id": tenant_id,
        "location_id": location_id,
        "network_id": network_id,
        "timestamp": timestamp,
        "batch_number": batch_number,
        "window_start": window_start,
        "window_end": window_end,
        "error_data": {},
        "connection_data": [],
        "ssids": [],
        "serials": [],
        "config_data": [],
    }


def aggregate_failed_connection_logs(document: Dict[str, Any], failed_logs: List[Dict[str, Any]]) -> Dict[str, Any]:
    log_type_totals = {}
    for log in failed_logs or []:
        ssid_number = int(log["ssidNumber"])
        ssid_entry = next((ssid for ssid in document["ssids"] if ssid["ssidNumber"] == ssid_number), None)
        if not ssid_entry:
            ssid_entry = {"ssidNumber": ssid_number, "types": []}
            document["ssids"].append(ssid_entry)
        log_type = log["type"]
        type_obj = next((t for t in ssid_entry["types"] if t["type"] == log_type), None)
        if not type_obj:
            type_obj = {"type": log_type, "count": 0, "unique_clientMacs": set(), "unique_serials": set()}
            ssid_entry["types"].append(type_obj)
        type_obj["count"] += 1
        if log.get("clientMac"):
            type_obj["unique_clientMacs"].add(log["clientMac"])
        if log.get("serial"):
            type_obj["unique_serials"].add(log["serial"])
        log_type_totals[log_type] = log_type_totals.get(log_type, 0) + 1

    for ssid_entry in document["ssids"]:
        for type_obj in ssid_entry["types"]:
            count = type_obj["count"]
            total_count = log_type_totals.get(type_obj["type"], 0)
            percent_error = (count / total_count) * 100 if total_count > 0 else 0
            type_obj["clientMac_count"] = len(type_obj["unique_clientMacs"])
            type_obj["serial_count"] = len(type_obj["unique_serials"])
            type_obj["percent_error"] = round(percent_error, 2)
            del type_obj["unique_clientMacs"]
            del type_obj["unique_serials"]
    return document


def aggregate_connection_stats(document: Dict[str, Any], serial_data: List[Dict[str, Any]]) -> Dict[str, Any]:
    total_counts = {"assoc": 0, "auth": 0, "dhcp": 0, "dns": 0, "success": 0}
    for serial in serial_data or []:
        stats = serial.get("connectionStats", {})
        document["serials"].append({"serial": serial.get("serial"), "connectionStats": stats})
        for key in total_counts:
            total_counts[key] += int(stats.get(key, 0) or 0)
    total_connections = sum(total_counts.values())
    if total_connections > 0:
        document["connection_data"] = [
            {"type": key, "percentage_val": round((value / total_connections) * 100, 2), "is_critical": ((value / total_connections) * 100 > 10) if key != "success" else False}
            for key, value in total_counts.items()
        ]
    else:
        document["connection_data"] = [{"type": key, "percentage_val": 0, "is_critical": False} for key in total_counts]
    return document


def apply_error_rules_and_attach_config(document: Dict[str, Any], config_lookup_fn) -> Dict[str, Any]:
    for ssid_entry in document["ssids"]:
        ssid_number = ssid_entry["ssidNumber"]
        error_type = None
        for connection_info in document["connection_data"]:
            if connection_info.get("is_critical"):
                if connection_info["type"] == "auth":
                    auth_fail = next((t for t in ssid_entry["types"] if t["type"] == "802.1X auth fail"), {})
                    if auth_fail.get("percent_error", 0) > 80 and auth_fail.get("clientMac_count", 0) > 4:
                        error_type = "ssid-auth802.1x"
                        break
                elif connection_info["type"] == "assoc":
                    assoc_attempts = next((t for t in ssid_entry["types"] if t["type"] == "Association attempts"), {})
                    if assoc_attempts.get("percent_error", 0) > 80 and assoc_attempts.get("clientMac_count", 0) > 4:
                        error_type = "ssid_assoc"
                        break
                elif connection_info["type"] == "dhcp":
                    dhcp_fail = next((t for t in ssid_entry["types"] if t["type"] == "NO DHCP response"), {})
                    if dhcp_fail.get("percent_error", 0) > 80 and dhcp_fail.get("clientMac_count", 0) > 4:
                        error_type = "ssid-dhcp"
                        break
                elif connection_info["type"] == "dns":
                    dns_fail = next((t for t in ssid_entry["types"] if t["type"] == "NO DNS response"), {})
                    if dns_fail.get("percent_error", 0) > 80 and dns_fail.get("clientMac_count", 0) > 4:
                        error_type = "ssid-dns"
                        break
        ssid_config_data = config_lookup_fn(document["tenant_id"], document["location_id"], ssid_number)
        document["config_data"].append({"ssid_number": ssid_number, "error_type": error_type, "ssid_config": ssid_config_data})
        if error_type is not None:
            document["error_data"] = {"error_type": error_type, "value": ssid_number}
    return document