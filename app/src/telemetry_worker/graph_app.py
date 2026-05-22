import json
import logging
import os
import time
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Dict, List, TypedDict

from langgraph.graph import END, START, StateGraph

from app.src.telemetry_worker.batch import BatchCounter
from app.src.telemetry_worker.db_adapter import DynamoDBAdapter
from app.src.telemetry_worker.rules import (
    aggregate_connection_stats,
    aggregate_failed_connection_logs,
    apply_error_rules_and_attach_config,
    build_document_base,
)
from app.src.telemetry_worker.timeseries_adapter import build_timeseries_adapter


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "@timestamp": datetime.now(timezone.utc).isoformat(),
            "log.level": record.levelname,
            "message": record.getMessage(),
            "logger": record.name,
        }
        for field in (
            "run_id",
            "tenant_id",
            "window_start",
            "window_end",
            "batch_number",
            "document_count",
            "network_count",
            "duration_ms",
            "status",
            "step",
        ):
            value = getattr(record, field, None)
            if value is not None:
                payload[field] = value
        if record.exc_info:
            payload["error"] = self.formatException(record.exc_info)
        return json.dumps(payload)


def configure_logging() -> logging.Logger:
    logger = logging.getLogger("telemetry_worker.graph")
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(JsonFormatter())
        logger.addHandler(handler)
        logger.setLevel(os.getenv("LOG_LEVEL", "INFO").upper())
        logger.propagate = False
    return logger


logger = configure_logging()


class GraphState(TypedDict, total=False):
    tenant_id: str
    timestamp: str
    batch_number: int
    window_start: str
    window_end: str
    run_id: str
    networks: List[Dict[str, Any]]
    documents: List[Dict[str, Any]]


def compute_default_window() -> tuple[str, str]:
    end_dt = datetime.now(timezone.utc).replace(second=0, microsecond=0)
    start_dt = end_dt - timedelta(minutes=int(os.getenv("DEFAULT_WINDOW_MINUTES", "5")))
    return start_dt.isoformat().replace("+00:00", "Z"), end_dt.isoformat().replace("+00:00", "Z")


def _log_step_start(state: GraphState, step: str) -> float:
    started = time.perf_counter()
    logger.info(
        "graph step started",
        extra={
            "step": step,
            "run_id": state.get("run_id"),
            "tenant_id": state.get("tenant_id"),
            "window_start": state.get("window_start"),
            "window_end": state.get("window_end"),
            "batch_number": state.get("batch_number"),
        },
    )
    return started


def _log_step_end(state: GraphState, step: str, started: float, **extra_fields: Any) -> None:
    logger.info(
        "graph step completed",
        extra={
            "step": step,
            "run_id": state.get("run_id"),
            "tenant_id": state.get("tenant_id"),
            "window_start": state.get("window_start"),
            "window_end": state.get("window_end"),
            "batch_number": state.get("batch_number"),
            "duration_ms": int((time.perf_counter() - started) * 1000),
            **extra_fields,
        },
    )


def load_networks(state: GraphState, db: DynamoDBAdapter) -> GraphState:
    started = _log_step_start(state, "load_networks")
    networks = db.load_networks_for_tenant(state["tenant_id"])
    _log_step_end(state, "load_networks", started, network_count=len(networks))
    return {"networks": networks}


def process_networks(state: GraphState, db: DynamoDBAdapter, ts) -> GraphState:
    started = _log_step_start(state, "process_networks")
    tenant_id = state["tenant_id"]
    timestamp = state["timestamp"]
    batch_number = state["batch_number"]
    window_start = state["window_start"]
    window_end = state["window_end"]
    documents: List[Dict[str, Any]] = []

    for obj in state.get("networks", []):
        location_id = obj["location_id"]
        network_id = obj["network_id"]

        failed_logs = ts.query_failed_connections(tenant_id, network_id, window_start, window_end)
        serial_stats = ts.query_connection_stats(tenant_id, network_id, window_start, window_end)

        document = build_document_base(
            tenant_id,
            location_id,
            network_id,
            timestamp,
            batch_number,
            window_start,
            window_end,
        )
        document = aggregate_failed_connection_logs(document, failed_logs)
        document = aggregate_connection_stats(document, serial_stats)
        document = apply_error_rules_and_attach_config(document, db.load_ssid_config)
        documents.append(document)

    _log_step_end(
        state,
        "process_networks",
        started,
        network_count=len(state.get("networks", [])),
        document_count=len(documents),
    )
    return {"documents": documents}


def write_documents(state: GraphState, db: DynamoDBAdapter) -> GraphState:
    started = _log_step_start(state, "write_documents")
    documents = state.get("documents", [])
    db.write_locations(documents)
    _log_step_end(state, "write_documents", started, document_count=len(documents))
    return state


def build_graph(db: DynamoDBAdapter, ts):
    graph = StateGraph(GraphState)
    graph.add_node("load_networks", lambda state: load_networks(state, db))
    graph.add_node("process_networks", lambda state: process_networks(state, db, ts))
    graph.add_node("write_documents", lambda state: write_documents(state, db))
    graph.add_edge(START, "load_networks")
    graph.add_edge("load_networks", "process_networks")
    graph.add_edge("process_networks", "write_documents")
    graph.add_edge("write_documents", END)
    return graph.compile()


def run_for_tenant(
    tenant_id: str,
    window_start: str,
    window_end: str,
    *,
    db_factory: Callable[[], DynamoDBAdapter] = DynamoDBAdapter,
    ts_factory: Callable[[], Any] = build_timeseries_adapter,
    batch_counter_factory: Callable[[], BatchCounter] = BatchCounter,
) -> Dict[str, Any]:
    run_id = str(uuid.uuid4())
    db = db_factory()
    ts = ts_factory()
    batch_counter = batch_counter_factory()

    logger.info(
        "tenant run starting",
        extra={
            "run_id": run_id,
            "tenant_id": tenant_id,
            "window_start": window_start,
            "window_end": window_end,
        },
    )

    if not db.acquire_run_lock(tenant_id, window_start):
        logger.info(
            "tenant run skipped duplicate",
            extra={
                "run_id": run_id,
                "tenant_id": tenant_id,
                "window_start": window_start,
                "window_end": window_end,
                "status": "duplicate_skipped",
            },
        )
        return {
            "run_id": run_id,
            "tenant_id": tenant_id,
            "window_start": window_start,
            "window_end": window_end,
            "status": "duplicate_skipped",
        }

    graph = build_graph(db, ts)
    initial_state: GraphState = {
        "tenant_id": tenant_id,
        "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "batch_number": batch_counter.next_batch(),
        "window_start": window_start,
        "window_end": window_end,
        "run_id": run_id,
    }

    started = time.perf_counter()
    final_state = graph.invoke(initial_state)
    result = {
        "run_id": run_id,
        "tenant_id": tenant_id,
        "batch_number": final_state.get("batch_number"),
        "window_start": window_start,
        "window_end": window_end,
        "document_count": len(final_state.get("documents", [])),
        "status": "completed",
        "duration_ms": int((time.perf_counter() - started) * 1000),
    }

    logger.info(
        "tenant run completed",
        extra=result,
    )
    return result


def lambda_handler(event, context):
    tenant_id = (event or {}).get("tenant_id") or os.getenv("DEFAULT_TENANT_ID")
    if not tenant_id:
        raise ValueError("tenant_id is required")
    window_start = (event or {}).get("window_start")
    window_end = (event or {}).get("window_end")
    if not window_start or not window_end:
        window_start, window_end = compute_default_window()
    return run_for_tenant(tenant_id, window_start, window_end)