import json
import logging
import os
import signal
import threading
import time
from datetime import datetime, timedelta, timezone
from typing import Any

import boto3

from app.src.telemetry_worker.graph_app import run_for_tenant


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "@timestamp": datetime.now(timezone.utc).isoformat(),
            "log.level": record.levelname,
            "message": record.getMessage(),
            "logger": record.name,
        }
        for field in (
            "message_id",
            "receipt_handle",
            "tenant_id",
            "window_start",
            "window_end",
            "run_id",
            "status",
            "document_count",
            "duration_ms",
            "queue_url",
        ):
            value = getattr(record, field, None)
            if value is not None:
                payload[field] = value
        if record.exc_info:
            payload["error"] = self.formatException(record.exc_info)
        return json.dumps(payload)


def configure_logging() -> logging.Logger:
    logger = logging.getLogger("telemetry_worker.sqs")
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(JsonFormatter())
        logger.addHandler(handler)
        logger.setLevel(os.getenv("LOG_LEVEL", "INFO").upper())
        logger.propagate = False
    return logger


logger = configure_logging()
running = True
HEALTH_FILE = os.getenv("WORKER_HEALTH_FILE", "/tmp/worker_heartbeat")
AWS_REGION = os.getenv("AWS_REGION", "us-east-1")
QUEUE_URL = os.environ["SQS_QUEUE_URL"]
VISIBILITY_TIMEOUT = int(os.getenv("SQS_VISIBILITY_TIMEOUT", "300"))
WAIT_TIME_SECONDS = int(os.getenv("SQS_WAIT_TIME_SECONDS", "20"))
DEFAULT_WINDOW_MINUTES = int(os.getenv("DEFAULT_WINDOW_MINUTES", "5"))
VISIBILITY_HEARTBEAT_SECONDS = int(os.getenv("SQS_VISIBILITY_HEARTBEAT_SECONDS", "60"))

sqs = boto3.client("sqs", region_name=AWS_REGION)


def touch_health_file() -> None:
    with open(HEALTH_FILE, "w", encoding="utf-8") as f:
        f.write(str(int(time.time())))


def handle_sigterm(signum, frame):
    global running
    logger.info("received shutdown signal", extra={"queue_url": QUEUE_URL})
    running = False


signal.signal(signal.SIGTERM, handle_sigterm)
signal.signal(signal.SIGINT, handle_sigterm)


def default_window():
    end_dt = datetime.now(timezone.utc).replace(second=0, microsecond=0)
    start_dt = end_dt - timedelta(minutes=DEFAULT_WINDOW_MINUTES)
    return start_dt.isoformat().replace("+00:00", "Z"), end_dt.isoformat().replace("+00:00", "Z")


def parse_message_body(msg: dict[str, Any]) -> dict[str, Any]:
    body = json.loads(msg["Body"])
    tenant_id = body.get("tenant_id")
    if not tenant_id or not isinstance(tenant_id, str):
        raise ValueError("tenant_id is required and must be a string")

    window_start = body.get("window_start")
    window_end = body.get("window_end")
    if not window_start or not window_end:
        window_start, window_end = default_window()

    return {
        "tenant_id": tenant_id,
        "window_start": window_start,
        "window_end": window_end,
    }


def start_visibility_heartbeat(receipt_handle: str, stop_event: threading.Event) -> threading.Thread:
    def _heartbeat() -> None:
        while not stop_event.wait(VISIBILITY_HEARTBEAT_SECONDS):
            if not running:
                return
            try:
                sqs.change_message_visibility(
                    QueueUrl=QUEUE_URL,
                    ReceiptHandle=receipt_handle,
                    VisibilityTimeout=VISIBILITY_TIMEOUT,
                )
                logger.info(
                    "extended message visibility timeout",
                    extra={"receipt_handle": receipt_handle, "queue_url": QUEUE_URL},
                )
            except Exception:
                logger.exception(
                    "failed to extend message visibility timeout",
                    extra={"receipt_handle": receipt_handle, "queue_url": QUEUE_URL},
                )

    thread = threading.Thread(target=_heartbeat, daemon=True)
    thread.start()
    return thread


def process_message(msg: dict[str, Any]) -> None:
    started = time.perf_counter()
    receipt_handle = msg["ReceiptHandle"]
    message_id = msg.get("MessageId")

    parsed = parse_message_body(msg)
    tenant_id = parsed["tenant_id"]
    window_start = parsed["window_start"]
    window_end = parsed["window_end"]

    logger.info(
        "processing message",
        extra={
            "message_id": message_id,
            "receipt_handle": receipt_handle,
            "tenant_id": tenant_id,
            "window_start": window_start,
            "window_end": window_end,
            "queue_url": QUEUE_URL,
        },
    )

    stop_event = threading.Event()
    heartbeat_thread = start_visibility_heartbeat(receipt_handle, stop_event)

    try:
        result = run_for_tenant(tenant_id, window_start, window_end)
        sqs.delete_message(QueueUrl=QUEUE_URL, ReceiptHandle=receipt_handle)
        logger.info(
            "processed message successfully",
            extra={
                "message_id": message_id,
                "receipt_handle": receipt_handle,
                "tenant_id": tenant_id,
                "window_start": window_start,
                "window_end": window_end,
                "run_id": result.get("run_id"),
                "status": result.get("status"),
                "document_count": result.get("document_count"),
                "duration_ms": int((time.perf_counter() - started) * 1000),
                "queue_url": QUEUE_URL,
            },
        )
    finally:
        stop_event.set()
        heartbeat_thread.join(timeout=2)


def main():
    logger.info(
        "starting sqs worker",
        extra={"queue_url": QUEUE_URL},
    )

    while running:
        touch_health_file()
        resp = sqs.receive_message(
            QueueUrl=QUEUE_URL,
            MaxNumberOfMessages=1,
            WaitTimeSeconds=WAIT_TIME_SECONDS,
            VisibilityTimeout=VISIBILITY_TIMEOUT,
            AttributeNames=["All"],
            MessageAttributeNames=["All"],
        )
        messages = resp.get("Messages", [])
        if not messages:
            continue

        for msg in messages:
            if not running:
                break
            try:
                process_message(msg)
            except Exception:
                logger.exception(
                    "failed processing message",
                    extra={
                        "message_id": msg.get("MessageId"),
                        "receipt_handle": msg.get("ReceiptHandle"),
                        "queue_url": QUEUE_URL,
                    },
                )
                time.sleep(2)

    logger.info("worker stopped", extra={"queue_url": QUEUE_URL})


if __name__ == "__main__":
    main()