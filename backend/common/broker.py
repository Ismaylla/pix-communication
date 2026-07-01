"""RabbitMQ helper: opens a connection and declares the topology used by the
Central Bank messaging system.

Topology
--------
Exchange  : ``pix.transactions`` (type=fanout-like via topic)
Queue     : ``pix.audit`` (bound for the Audit Logging Service)
Routing   : ``pix.transaction``

A topic exchange is used so that additional services (fraud, tax, etc.) can be
added later by binding new queues without changing producers.
"""
from __future__ import annotations

import time
from typing import Tuple

import pika
from pika.adapters.blocking_connection import BlockingChannel
from pika.exceptions import AMQPConnectionError

from .config import (
    EXCHANGE_NAME,
    QUEUE_AUDIT,
    RABBITMQ_HOST,
    RABBITMQ_PASS,
    RABBITMQ_PORT,
    RABBITMQ_USER,
    ROUTING_KEY,
)


def _connection_params() -> pika.ConnectionParameters:
    credentials = pika.PlainCredentials(RABBITMQ_USER, RABBITMQ_PASS)
    return pika.ConnectionParameters(
        host=RABBITMQ_HOST,
        port=RABBITMQ_PORT,
        credentials=credentials,
        heartbeat=30,
        blocked_connection_timeout=300,
    )


def connect(max_retries: int = 30, retry_delay: float = 2.0) -> pika.BlockingConnection:
    """Connect to RabbitMQ, retrying while the broker is starting up."""
    last_error: Exception | None = None
    for attempt in range(1, max_retries + 1):
        try:
            return pika.BlockingConnection(_connection_params())
        except AMQPConnectionError as exc:
            last_error = exc
            print(
                f"[broker] RabbitMQ not ready (attempt {attempt}/{max_retries}). "
                f"Retrying in {retry_delay:.1f}s..."
            )
            time.sleep(retry_delay)
    raise RuntimeError(
        f"Could not connect to RabbitMQ at {RABBITMQ_HOST}:{RABBITMQ_PORT}"
    ) from last_error


def declare_topology(channel: BlockingChannel) -> None:
    """Declare exchange + audit queue. Idempotent."""
    channel.exchange_declare(
        exchange=EXCHANGE_NAME,
        exchange_type="topic",
        durable=True,
    )
    channel.queue_declare(queue=QUEUE_AUDIT, durable=True)
    channel.queue_bind(
        queue=QUEUE_AUDIT,
        exchange=EXCHANGE_NAME,
        routing_key=ROUTING_KEY,
    )


def open_channel() -> Tuple[pika.BlockingConnection, BlockingChannel]:
    connection = connect()
    channel = connection.channel()
    declare_topology(channel)
    return connection, channel
