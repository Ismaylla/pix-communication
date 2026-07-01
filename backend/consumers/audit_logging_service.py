"""Audit Logging Service.

Consumes PIX transaction messages from the broker and appends one line per
transaction to ``audit.log`` in the following format:

    [YYYY-MM-DD HH:MM:SS] TX123456 | BankA | BankB | 1500.50
"""
from __future__ import annotations

import json
import signal
import sys
from datetime import datetime
from pathlib import Path

from common.broker import open_channel
from common.config import AUDIT_LOG_PATH, QUEUE_AUDIT


def _format_log_entry(tx: dict) -> str:
    """Format a transaction dict as a single audit-log line."""
    raw_ts = tx.get("timestamp", "")
    try:
        ts = datetime.fromisoformat(raw_ts).strftime("%Y-%m-%d %H:%M:%S")
    except (TypeError, ValueError):
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    tx_id = tx.get("transactionId", "UNKNOWN")
    sender = tx.get("senderBank", "?")
    receiver = tx.get("receiverBank", "?")
    amount = tx.get("amount", 0.0)
    try:
        amount_str = f"{float(amount):.2f}"
    except (TypeError, ValueError):
        amount_str = "0.00"

    return f"[{ts}] {tx_id} | {sender} | {receiver} | {amount_str}"


def main() -> None:
    log_path = Path(AUDIT_LOG_PATH).resolve()
    log_path.parent.mkdir(parents=True, exist_ok=True)
    # Ensure file exists so other processes (e.g. the API) can tail it.
    log_path.touch(exist_ok=True)

    connection, channel = open_channel()
    # Process one message at a time for predictable on-disk ordering.
    channel.basic_qos(prefetch_count=1)

    print(f"[audit] Listening on queue '{QUEUE_AUDIT}'. Writing to {log_path}")

    def on_message(ch, method, properties, body):  # noqa: ANN001
        try:
            tx = json.loads(body.decode("utf-8"))
        except json.JSONDecodeError as exc:
            print(f"[audit] Malformed message dropped: {exc}", file=sys.stderr)
            ch.basic_ack(delivery_tag=method.delivery_tag)
            return

        entry = _format_log_entry(tx)
        with log_path.open("a", encoding="utf-8") as fh:
            fh.write(entry + "\n")
        print(f"[audit] {entry}")

        ch.basic_ack(delivery_tag=method.delivery_tag)

    channel.basic_consume(queue=QUEUE_AUDIT, on_message_callback=on_message)

    def _shutdown(signum, frame):  # noqa: ARG001
        print("\n[audit] Stopping consumer...")
        try:
            channel.stop_consuming()
        except Exception:
            pass

    signal.signal(signal.SIGINT, _shutdown)
    signal.signal(signal.SIGTERM, _shutdown)

    try:
        channel.start_consuming()
    finally:
        try:
            channel.close()
            connection.close()
        except Exception:
            pass


if __name__ == "__main__":
    main()
