"""Shared configuration for the Central Bank messaging system."""
import os
from dotenv import load_dotenv

load_dotenv()

RABBITMQ_HOST = os.getenv("RABBITMQ_HOST", "localhost")
RABBITMQ_PORT = int(os.getenv("RABBITMQ_PORT", "5672"))
RABBITMQ_USER = os.getenv("RABBITMQ_USER", "guest")
RABBITMQ_PASS = os.getenv("RABBITMQ_PASS", "guest")

EXCHANGE_NAME = os.getenv("EXCHANGE_NAME", "pix.transactions")
QUEUE_AUDIT = os.getenv("QUEUE_AUDIT", "pix.audit")
ROUTING_KEY = os.getenv("ROUTING_KEY", "pix.transaction")

AUDIT_LOG_PATH = os.getenv("AUDIT_LOG_PATH", "audit.log")

API_HOST = os.getenv("API_HOST", "0.0.0.0")
API_PORT = int(os.getenv("API_PORT", "8000"))
