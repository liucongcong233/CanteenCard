"""Provision and load the two independent application signing keys."""
import json
import os
from pathlib import Path
import secrets
import sys
import tempfile


def load_signing_keys():
    if "JWT_SECRET" in os.environ or "SECRET_KEY" in os.environ:
        settings = os.environ
    else:
        path = os.environ.get("CANTEENCARD_SIGNING_KEYS_FILE")
        if not path:
            raise RuntimeError("Configure both signing keys or CANTEENCARD_SIGNING_KEYS_FILE.")
        with open(path, encoding="utf-8") as source:
            settings = json.load(source)
        if not isinstance(settings, dict):
            raise RuntimeError("The signing key file must contain a JSON object.")

    jwt_key = settings.get("JWT_SECRET")
    session_key = settings.get("SECRET_KEY")
    for key in (jwt_key, session_key):
        if not isinstance(key, str) or len(key.strip().encode("utf-8")) < 32:
            raise RuntimeError("JWT_SECRET and SECRET_KEY must each contain at least 32 bytes.")
    if jwt_key == session_key:
        raise RuntimeError("JWT_SECRET and SECRET_KEY must be different.")
    return jwt_key, session_key


def initialize_key_file(path):
    if path.exists():
        return
    keys = {"JWT_SECRET": secrets.token_hex(32), "SECRET_KEY": secrets.token_hex(32)}
    pending = tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False)
    try:
        with pending:
            json.dump(keys, pending)
        # Publish a complete pair once, even if two initializers start together.
        try:
            os.link(pending.name, path)
        except FileExistsError:
            pass
    finally:
        Path(pending.name).unlink()


if __name__ == "__main__":
    initialize_key_file(Path(sys.argv[1]))
