"""Bank producer: simulates a bank publishing PIX transactions.

Usage
-----
    python -m producers.bank_producer --bank BankA
    python -m producers.bank_producer --bank BankB --min-delay 1 --max-delay 3
"""
from __future__ import annotations

import argparse
import json
import random
import signal
import sys
import time

import pika

from common.broker import open_channel
from common.config import EXCHANGE_NAME, ROUTING_KEY
from common.transaction import generate_transaction

DEFAULT_BANKS = ["BankA", "BankB", "BankC", "BankD"]


def run_producer(
    bank: str,
    known_banks: list[str],
    min_delay: float,
    max_delay: float,
    iterations: int | None,
) -> None:
    connection, channel = open_channel()
    print(f"[{bank}] Connected to broker. Publishing PIX transactions...")

    stop = {"flag": False}

    def _shutdown(signum, frame):  # noqa: ARG001
        print(f"\n[{bank}] Stopping producer...")
        stop["flag"] = True

    signal.signal(signal.SIGINT, _shutdown)
    signal.signal(signal.SIGTERM, _shutdown)

    sent = 0
    try:
        while not stop["flag"]:
            if iterations is not None and sent >= iterations:
                break

            tx = generate_transaction(bank, known_banks)
            payload = json.dumps(tx.to_dict()).encode("utf-8")

            channel.basic_publish(
                exchange=EXCHANGE_NAME,
                routing_key=ROUTING_KEY,
                body=payload,
                properties=pika.BasicProperties(
                    content_type="application/json",
                    delivery_mode=2,  # persistent
                ),
            )
            sent += 1
            print(
                f"[{bank}] -> {tx.transactionId} "
                f"{tx.senderBank}->{tx.receiverBank} R${tx.amount:.2f}"
            )

            delay = random.uniform(min_delay, max_delay)
            # Sleep in small slices so SIGINT is responsive.
            slept = 0.0
            while slept < delay and not stop["flag"]:
                time.sleep(min(0.2, delay - slept))
                slept += 0.2
    finally:
        try:
            channel.close()
            connection.close()
        except Exception:
            pass
        print(f"[{bank}] Done. Total sent: {sent}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="PIX bank producer")
    parser.add_argument("--bank", required=True, help="Bank name (e.g. BankA)")
    parser.add_argument(
        "--banks",
        nargs="+",
        default=DEFAULT_BANKS,
        help="Universe of bank names that may appear as receivers",
    )
    parser.add_argument("--min-delay", type=float, default=1.0)
    parser.add_argument("--max-delay", type=float, default=5.0)
    parser.add_argument(
        "--iterations",
        type=int,
        default=None,
        help="If set, stop after this many messages (otherwise infinite)",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.min_delay <= 0 or args.max_delay < args.min_delay:
        print("Invalid delay range", file=sys.stderr)
        sys.exit(2)
    run_producer(
        bank=args.bank,
        known_banks=args.banks,
        min_delay=args.min_delay,
        max_delay=args.max_delay,
        iterations=args.iterations,
    )


if __name__ == "__main__":
    main()
