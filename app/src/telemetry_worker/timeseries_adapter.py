import os
from abc import ABC, abstractmethod
from typing import Any, Dict, List

import boto3

try:
    from influxdb_client import InfluxDBClient
except Exception:
    InfluxDBClient = None


class TimeSeriesAdapter(ABC):
    @abstractmethod
    def query_failed_connections(self, tenant_id: str, network_id: str, window_start: str, window_end: str) -> List[Dict[str, Any]]:
        raise NotImplementedError

    @abstractmethod
    def query_connection_stats(self, tenant_id: str, network_id: str, window_start: str, window_end: str) -> List[Dict[str, Any]]:
        raise NotImplementedError


class InfluxDBTimeSeriesAdapter(TimeSeriesAdapter):
    def __init__(self):
        if InfluxDBClient is None:
            raise ImportError("influxdb-client is required for local InfluxDB mode")
        self.url = os.environ["INFLUXDB_URL"]
        self.token = os.environ["INFLUXDB_TOKEN"]
        self.org = os.environ["INFLUXDB_ORG"]
        self.bucket = os.environ["INFLUXDB_BUCKET"]
        self.client = InfluxDBClient(url=self.url, token=self.token, org=self.org)
        self.query_api = self.client.query_api()

    def query_failed_connections(self, tenant_id: str, network_id: str, window_start: str, window_end: str) -> List[Dict[str, Any]]:
        flux = f'''
from(bucket: "{self.bucket}")
  |> range(start: time(v: "{window_start}"), stop: time(v: "{window_end}"))
  |> filter(fn: (r) => r["_measurement"] == "ssid_errors")
  |> filter(fn: (r) => r["tenant_id"] == "{tenant_id}")
  |> filter(fn: (r) => r["network_id"] == "{network_id}")
  |> pivot(rowKey:["_time", "clientMac", "serial"], columnKey:["_field"], valueColumn:"_value")
'''
        tables = self.query_api.query(flux)
        rows = []
        for table in tables:
            for record in table.records:
                values = record.values
                rows.append({
                    "ssidNumber": int(values.get("ssidNumber", 0) or 0),
                    "type": values.get("type"),
                    "clientMac": values.get("clientMac"),
                    "serial": values.get("serial"),
                })
        return rows

    def query_connection_stats(self, tenant_id: str, network_id: str, window_start: str, window_end: str) -> List[Dict[str, Any]]:
        flux = f'''
from(bucket: "{self.bucket}")
  |> range(start: time(v: "{window_start}"), stop: time(v: "{window_end}"))
  |> filter(fn: (r) => r["_measurement"] == "serial_connection_stats")
  |> filter(fn: (r) => r["tenant_id"] == "{tenant_id}")
  |> filter(fn: (r) => r["network_id"] == "{network_id}")
  |> pivot(rowKey:["serial"], columnKey:["_field"], valueColumn:"_value")
'''
        tables = self.query_api.query(flux)
        rows = []
        for table in tables:
            for record in table.records:
                values = record.values
                rows.append({
                    "serial": values.get("serial"),
                    "connectionStats": {
                        "assoc": int(values.get("assoc", 0) or 0),
                        "auth": int(values.get("auth", 0) or 0),
                        "dhcp": int(values.get("dhcp", 0) or 0),
                        "dns": int(values.get("dns", 0) or 0),
                        "success": int(values.get("success", 0) or 0),
                    },
                })
        return rows


class TimestreamTimeSeriesAdapter(TimeSeriesAdapter):
    def __init__(self):
        self.client = boto3.client("timestream-query", region_name=os.getenv("AWS_REGION", "us-east-1"))
        self.database = os.environ["TIMESTREAM_DATABASE"]
        self.ssid_errors_table = os.environ["TIMESTREAM_SSID_ERRORS_TABLE"]
        self.serial_stats_table = os.environ["TIMESTREAM_SERIAL_STATS_TABLE"]

    def _parse_rows(self, response):
        cols = [c["Name"] for c in response.get("ColumnInfo", [])]
        out = []
        for row in response.get("Rows", []):
            data = {}
            for idx, cell in enumerate(row.get("Data", [])):
                data[cols[idx]] = cell.get("ScalarValue")
            out.append(data)
        return out

    def query_failed_connections(self, tenant_id: str, network_id: str, window_start: str, window_end: str) -> List[Dict[str, Any]]:
        q = f"""
        SELECT ssidNumber, type, clientMac, serial
        FROM \"{self.database}\".\"{self.ssid_errors_table}\"
        WHERE tenant_id = '{tenant_id}'
          AND network_id = '{network_id}'
          AND time BETWEEN from_iso8601_timestamp('{window_start}') AND from_iso8601_timestamp('{window_end}')
        """
        resp = self.client.query(QueryString=q)
        rows = self._parse_rows(resp)
        return [
            {
                "ssidNumber": int(r.get("ssidNumber", 0) or 0),
                "type": r.get("type"),
                "clientMac": r.get("clientMac"),
                "serial": r.get("serial"),
            }
            for r in rows
        ]

    def query_connection_stats(self, tenant_id: str, network_id: str, window_start: str, window_end: str) -> List[Dict[str, Any]]:
        q = f"""
        SELECT serial,
               SUM(assoc) AS assoc,
               SUM(auth) AS auth,
               SUM(dhcp) AS dhcp,
               SUM(dns) AS dns,
               SUM(success) AS success
        FROM \"{self.database}\".\"{self.serial_stats_table}\"
        WHERE tenant_id = '{tenant_id}'
          AND network_id = '{network_id}'
          AND time BETWEEN from_iso8601_timestamp('{window_start}') AND from_iso8601_timestamp('{window_end}')
        GROUP BY serial
        """
        resp = self.client.query(QueryString=q)
        rows = self._parse_rows(resp)
        return [
            {
                "serial": r.get("serial"),
                "connectionStats": {
                    "assoc": int(float(r.get("assoc", 0) or 0)),
                    "auth": int(float(r.get("auth", 0) or 0)),
                    "dhcp": int(float(r.get("dhcp", 0) or 0)),
                    "dns": int(float(r.get("dns", 0) or 0)),
                    "success": int(float(r.get("success", 0) or 0)),
                },
            }
            for r in rows
        ]


def build_timeseries_adapter() -> TimeSeriesAdapter:
    backend = os.getenv("TIMESERIES_BACKEND", "timestream").lower()
    if backend == "influxdb":
        return InfluxDBTimeSeriesAdapter()
    return TimestreamTimeSeriesAdapter()