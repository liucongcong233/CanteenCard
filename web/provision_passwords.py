"""Create deployment-specific passwords without changing an existing volume's values."""
import os
from pathlib import Path
import secrets
import tempfile


def provision(path, mode):
    if path.exists():
        return
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as pending:
        pending.write(secrets.token_urlsafe(48).encode("ascii"))
    try:
        os.chown(pending.name, 10001, 10001)
        os.chmod(pending.name, mode)
        try:
            os.link(pending.name, path)
        except FileExistsError:
            pass
    finally:
        os.unlink(pending.name)


if __name__ == "__main__":
    # Only the database and web containers mount the database password volume.
    provision(Path("/db-credentials/password"), 0o444)
    provision(Path("/keys/admin-password"), 0o600)
