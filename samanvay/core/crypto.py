"""Hash-chained decision log and Ed25519 signatures (Spec 5.3.6, 6.7.3, 11.4).

Each record stores the hash of the one before it, so changing any past record breaks
every link after it. Signing the last hash at the end of the mission then vouches for the
whole chain with one signature.
"""

import hashlib
import json
import os
from pathlib import Path
from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey

from samanvay.core.models import DecisionRecord

GENESIS_HASH = "0" * 64


def canonical_json(obj: Any) -> str:
    """One text form per value: sorted keys, no spaces."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def sha256_hex(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def compute_decision_hash(record: DecisionRecord) -> str:
    """``SHA-256(prev_hash + canonical record)`` over every field except the hash itself."""
    body = record.model_dump(mode="json", exclude={"hash", "prev_hash"})
    return sha256_hex(record.prev_hash + canonical_json(body))


class DecisionLogger:
    """Append-only decision log. Records are frozen models; there is no edit or delete."""

    def __init__(self) -> None:
        self._records: list[DecisionRecord] = []

    @property
    def records(self) -> list[DecisionRecord]:
        return list(self._records)

    @property
    def last_hash(self) -> str:
        return self._records[-1].hash if self._records else GENESIS_HASH

    def append(self, **fields: Any) -> DecisionRecord:
        """Add a decision. ``id``, ``prev_hash`` and ``hash`` are set here."""
        draft = DecisionRecord(id=len(self._records) + 1, prev_hash=self.last_hash, hash="", **fields)
        record = draft.model_copy(update={"hash": compute_decision_hash(draft)})
        self._records.append(record)
        return record


def verify_chain(records: list[DecisionRecord]) -> tuple[bool, str]:
    """Check every link. Returns whether the chain holds, and what broke if not."""
    previous = GENESIS_HASH
    for index, record in enumerate(records, start=1):
        if record.id != index:
            return False, f"Record {index} is missing or out of order (found id {record.id})"
        if record.prev_hash != previous:
            return False, f"Record {record.id} does not follow the record before it"
        if compute_decision_hash(record) != record.hash:
            return False, f"Record {record.id} was changed after it was written"
        previous = record.hash
    return True, f"{len(records)} records, every link intact"


# ---------------------------------------------------------------------------- keys


def generate_private_key() -> Ed25519PrivateKey:
    return Ed25519PrivateKey.generate()


def public_hex(key: Ed25519PrivateKey | Ed25519PublicKey) -> str:
    public = key.public_key() if isinstance(key, Ed25519PrivateKey) else key
    return public.public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw).hex()


def save_private_key(key: Ed25519PrivateKey, path: Path) -> None:
    """Write a new key file. Never replaces an existing one."""
    path.parent.mkdir(parents=True, exist_ok=True)
    pem = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "wb") as handle:
        handle.write(pem)
    path.with_suffix(".pub").write_text(public_hex(key) + "\n", encoding="ascii")


def load_private_key(path: Path) -> Ed25519PrivateKey:
    key = serialization.load_pem_private_key(path.read_bytes(), password=None)
    if not isinstance(key, Ed25519PrivateKey):
        raise ValueError(f"{path} does not hold an Ed25519 key")
    return key


def load_or_create_key(path: Path) -> Ed25519PrivateKey:
    if not path.exists():
        save_private_key(generate_private_key(), path)
    return load_private_key(path)


def sign_text(key: Ed25519PrivateKey, text: str) -> str:
    return key.sign(text.encode("utf-8")).hex()


def verify_text(public_key_hex: str, text: str, signature_hex: str) -> bool:
    try:
        key = Ed25519PublicKey.from_public_bytes(bytes.fromhex(public_key_hex))
        key.verify(bytes.fromhex(signature_hex), text.encode("utf-8"))
    except (InvalidSignature, ValueError):
        return False
    return True
