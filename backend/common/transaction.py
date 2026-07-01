"""PIX transaction generator."""
from __future__ import annotations

import random
import string
import uuid
from dataclasses import asdict, dataclass
from datetime import datetime


@dataclass
class Transaction:
    transactionId: str
    timestamp: str
    senderBank: str
    receiverBank: str
    senderAccount: str
    receiverAccount: str
    amount: float

    def to_dict(self) -> dict:
        return asdict(self)


def _random_tx_id() -> str:
    suffix = "".join(random.choices(string.digits, k=6))
    return f"TX{suffix}{uuid.uuid4().hex[:4].upper()}"


def _random_account() -> str:
    return "".join(random.choices(string.digits, k=5))


def generate_transaction(sender_bank: str, known_banks: list[str]) -> Transaction:
    """Build a random PIX transaction originating from ``sender_bank``."""
    others = [b for b in known_banks if b != sender_bank] or known_banks
    receiver_bank = random.choice(others)
    amount = round(random.uniform(10.0, 5000.0), 2)
    return Transaction(
        transactionId=_random_tx_id(),
        timestamp=datetime.now().replace(microsecond=0).isoformat(),
        senderBank=sender_bank,
        receiverBank=receiver_bank,
        senderAccount=_random_account(),
        receiverAccount=_random_account(),
        amount=amount,
    )
