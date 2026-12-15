"""CanteenCard - the campus canteen card.

Practice app for the EPITA Computer Security course.
Do not deploy this anywhere real.
"""
import os
import json
import hmac
import time
import base64
import hashlib
import re
import secrets
import stat
import subprocess
from pathlib import Path
from functools import lru_cache
from datetime import datetime
from decimal import Decimal, InvalidOperation

import psycopg2
import psycopg2.extras
from flask import (
    Flask, request, session, redirect, url_for,
    render_template, jsonify, flash, abort,
)
from werkzeug.security import check_password_hash, generate_password_hash

from signing_keys import load_signing_keys

# --- Configuration ------------------------------------------------------------
DB_HOST = os.environ.get("DB_HOST", "db")
DB_NAME = os.environ.get("DB_NAME", "canteencard")
DB_USER = os.environ.get("DB_USER", "canteencard")
password_file = os.environ.get("POSTGRES_PASSWORD_FILE")
DB_PASSWORD = (Path(password_file).read_text(encoding="ascii").strip()
               if password_file else os.environ.get("POSTGRES_PASSWORD", ""))
JWT_SECRET, SECRET_KEY = load_signing_keys()

LOG_FILE = os.environ.get("CANTEENCARD_LOG", "/var/log/canteencard/app.log")
EXPORT_DIR = "/app/exports/"

app = Flask(__name__)
app.secret_key = SECRET_KEY


def log(msg):
    try:
        with open(LOG_FILE, "a") as fh:
            fh.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}\n")
    except OSError:
        pass


# --- Database -----------------------------------------------------------------
def get_db():
    conn = psycopg2.connect(
        host=DB_HOST, dbname=DB_NAME, user=DB_USER, password=DB_PASSWORD,
        cursor_factory=psycopg2.extras.RealDictCursor,
    )
    conn.autocommit = True
    return conn


def query(sql, params=None):
    """Run one statement and return all rows (an empty list for writes)."""
    conn = get_db()
    try:
        cur = conn.cursor()
        cur.execute(sql, params)
        return cur.fetchall() if cur.description else []
    finally:
        conn.close()


# --- Passwords ----------------------------------------------------------------
def hash_password(password):
    return generate_password_hash(password, method="scrypt:32768:8:3")


def password_matches(user, password):
    stored = user["password"]
    if re.fullmatch(r"[0-9a-f]{32}", stored):
        # Verify legacy records once, then replace them with a salted scrypt hash.
        legacy = hashlib.md5(password.encode("utf-8"), usedforsecurity=False).hexdigest()
        if not hmac.compare_digest(stored, legacy):
            return False

        updated = query(
            "UPDATE users SET password = %s WHERE id = %s AND password = %s RETURNING id",
            (hash_password(password), user["id"], stored),
        )
        if updated:
            return True

        # Respect password changes and deletions that occurred during migration.
        current = query("SELECT password FROM users WHERE id = %s", (user["id"],))
        if not current:
            return False
        stored = current[0]["password"]

    if not stored.startswith("scrypt:"):
        return False
    try:
        return check_password_hash(stored, password)
    except ValueError:
        return False


def provision_seed_admin():
    """Rotate the original administrator credential once per managed password."""
    path = os.environ.get("CANTEENCARD_ADMIN_PASSWORD_FILE")
    if not path:
        return
    password = Path(path).read_text(encoding="ascii").strip()
    if len(password) < 32:
        raise RuntimeError("The generated admin password file is incomplete.")
    fingerprint = hashlib.sha256(password.encode()).hexdigest()
    conn = get_db()
    try:
        conn.autocommit = False
        with conn, conn.cursor() as cur:
            cur.execute("SELECT pg_advisory_xact_lock(48193, 2)")
            cur.execute("CREATE TABLE IF NOT EXISTS managed_admin_password "
                        "(id integer PRIMARY KEY CHECK (id = 1), fingerprint text NOT NULL)")
            cur.execute("SELECT fingerprint FROM managed_admin_password WHERE id = 1")
            record = cur.fetchone()
            if record and record["fingerprint"] == fingerprint:
                return
            cur.execute("UPDATE users SET password = %s "
                        "WHERE id = 1 AND username = 'admin' AND role = 'admin'",
                        (hash_password(password),))
            cur.execute("INSERT INTO managed_admin_password VALUES (1, %s) "
                        "ON CONFLICT (id) DO UPDATE SET fingerprint = EXCLUDED.fingerprint",
                        (fingerprint,))
    finally:
        conn.close()


# --- API tokens (JWT, HS256) --------------------------------------------------
def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _b64url_decode(s: str) -> bytes:
    s += "=" * (-len(s) % 4)
    return base64.urlsafe_b64decode(s)


def _sign(signing_input: str) -> str:
    digest = hmac.new(JWT_SECRET.encode(), signing_input.encode(), hashlib.sha256).digest()
    return _b64url(digest)


def make_jwt(payload: dict) -> str:
    header = _b64url(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
    body = _b64url(json.dumps(payload).encode())
    return f"{header}.{body}.{_sign(header + '.' + body)}"


def verify_jwt(token: str):
    """Return the payload of a valid token, or None."""
    try:
        header_b64, body_b64, signature = token.split(".")
        header = json.loads(_b64url_decode(header_b64))
        payload = json.loads(_b64url_decode(body_b64))
    except Exception:
        return None
    if header.get("alg") != "HS256":
        return None
    if not hmac.compare_digest(_sign(header_b64 + "." + body_b64), signature):
        return None
    return payload


def bearer_token():
    auth = request.headers.get("Authorization", "")
    if auth.startswith("Bearer "):
        return auth[7:].strip()
    return None


def current_identity():
    """The caller: from a Bearer token if there is one, else from the session."""
    token = bearer_token()
    if token is not None:
        return verify_jwt(token)
    if "user_id" in session:
        return {"user_id": session["user_id"], "username": session.get("username"),
                "role": session.get("role")}
    return None


def login_required(role=None):
    if "user_id" not in session:
        return False
    if role and session.get("role") != role:
        return False
    return True


@app.template_global()
def csrf_token():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_urlsafe(32)
    return session["csrf_token"]


@app.before_request
def protect_session_writes():
    if request.endpoint is None or request.method in {"GET", "HEAD", "OPTIONS"}:
        return
    if request.endpoint == "api_topup" and bearer_token() is not None:
        # This endpoint verifies the explicit token and never falls back to a cookie.
        return
    if request.endpoint != "login" and "user_id" not in session:
        # Protected routes handle anonymous requests using their usual responses.
        return

    expected = session.get("csrf_token")
    supplied = request.headers.get("X-CSRF-Token") or request.form.get("csrf_token", "")
    if not expected or not hmac.compare_digest(expected.encode(), supplied.encode()):
        if request.endpoint == "api_topup":
            return jsonify({"error": "invalid CSRF token"}), 403
        abort(403, description="The form token is missing or expired. Reload the form and try again.")


MAX_AMOUNT = Decimal("999999.99")


def parse_amount(text):
    """Read a positive amount representable by the database's NUMERIC(8,2)."""
    if not isinstance(text, str):
        return None
    text = text.strip()
    if not re.fullmatch(r"\d{1,6}(?:\.\d{1,2})?", text):
        return None
    try:
        amount = Decimal(text)
    except InvalidOperation:
        return None
    if amount <= 0 or amount > MAX_AMOUNT:
        return None
    return amount.quantize(Decimal("0.01"))


def transfer_funds(sender_id, receiver_id, amount, message):
    conn = get_db()
    conn.autocommit = False
    try:
        cur = conn.cursor()
        cur.execute(
            "SELECT id, balance FROM users WHERE id IN (%s, %s) "
            "ORDER BY id FOR UPDATE",
            (sender_id, receiver_id),
        )
        accounts = {row["id"]: row for row in cur.fetchall()}
        if sender_id not in accounts or receiver_id not in accounts:
            conn.rollback()
            return False
        if accounts[sender_id]["balance"] < amount:
            conn.rollback()
            return False
        if accounts[receiver_id]["balance"] + amount > MAX_AMOUNT:
            conn.rollback()
            return False

        cur.execute(
            "UPDATE users SET balance = balance - %s WHERE id = %s",
            (amount, sender_id),
        )
        cur.execute(
            "UPDATE users SET balance = balance + %s WHERE id = %s",
            (amount, receiver_id),
        )
        cur.execute(
            "INSERT INTO transactions (kind, from_id, to_id, amount, message) "
            "VALUES ('transfer', %s, %s, %s, %s)",
            (sender_id, receiver_id, amount, message),
        )
        conn.commit()
        return True
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


@lru_cache(maxsize=1)
def initialize_login_limits():
    # Serialize first use across workers, including upgrades with an existing volume.
    conn = get_db()
    try:
        conn.autocommit = False
        with conn, conn.cursor() as cur:
            cur.execute("SELECT pg_advisory_xact_lock(48193, 1)")
            cur.execute(
                "CREATE TABLE IF NOT EXISTS login_attempts ("
                "id bigserial PRIMARY KEY, account text NOT NULL, peer text NOT NULL, "
                "attempted_at timestamptz NOT NULL DEFAULT clock_timestamp())"
            )
            for field in ("account", "peer", "attempted_at"):
                cur.execute(f"CREATE INDEX IF NOT EXISTS login_attempts_{field}_idx "
                            f"ON login_attempts ({field})")
    finally:
        conn.close()


def reserve_login_attempt(username, address):
    """Count in-flight and failed logins in the last ten minutes."""
    initialize_login_limits()
    account = hashlib.sha256(username.encode()).hexdigest()
    conn = get_db()
    try:
        conn.autocommit = False
        with conn, conn.cursor() as cur:
            # Separate lock namespaces and a fixed acquisition order prevent deadlocks.
            cur.execute("SELECT pg_advisory_xact_lock(48194, hashtext(%s))", (account,))
            cur.execute("SELECT pg_advisory_xact_lock(48195, hashtext(%s))", (address,))
            cur.execute("DELETE FROM login_attempts WHERE attempted_at <= "
                        "clock_timestamp() - interval '10 minutes'")
            cur.execute(
                "SELECT (SELECT count(*) FROM login_attempts WHERE account = %s) AS account_count, "
                "(SELECT count(*) FROM login_attempts WHERE peer = %s) AS peer_count",
                (account, address),
            )
            counts = cur.fetchone()
            if counts["account_count"] >= 5 or counts["peer_count"] >= 20:
                return None
            cur.execute("INSERT INTO login_attempts (account, peer) VALUES (%s, %s) RETURNING id",
                        (account, address))
            return cur.fetchone()["id"]
    finally:
        conn.close()


# --- Login --------------------------------------------------------------------
@app.route("/")
def index():
    role = session.get("role")
    if role == "student":
        return redirect(url_for("wallet"))
    if role == "cashier":
        return redirect(url_for("cashier"))
    if role == "admin":
        return redirect(url_for("admin"))
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    error = None
    if request.method == "POST":
        username = request.form.get("username", "")
        password = request.form.get("password", "")
        attempt_id = reserve_login_attempt(username, request.remote_addr or "unknown")
        if attempt_id is None:
            return render_template("login.html", error="Too many login attempts. Try again later."), 429
        rows = query(
            "SELECT id, username, role, password FROM users WHERE username = %s",
            (username,),
        )
        if rows and password_matches(rows[0], password):
            user = rows[0]
            query("DELETE FROM login_attempts WHERE id = %s", (attempt_id,))
            session.clear()
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            session["role"] = user["role"]
            session["token"] = make_jwt({
                "user_id": user["id"], "username": user["username"], "role": user["role"],
            })
            log(f"login success user={user['username']} role={user['role']}")
            return redirect(url_for("index"))
        error = "Wrong username or password."
        log(f"login failure username={username!r}")
    return render_template("login.html", error=error)


@app.route("/logout", methods=["GET", "POST"])
def logout():
    if not login_required():
        return redirect(url_for("login"))
    if request.method != "POST":
        return render_template("logout.html")
    session.clear()
    return redirect(url_for("login"))


# --- Student: wallet, transfers, search ---------------------------------------
@app.route("/wallet")
def wallet():
    if not login_required("student"):
        return redirect(url_for("login"))
    me = session["user_id"]
    balance = query("SELECT balance FROM users WHERE id = %s", (me,))[0]["balance"]
    history = query(
        "SELECT t.id, t.kind, t.amount, t.message, t.created_at, "
        "f.username AS sender, d.username AS receiver "
        "FROM transactions t JOIN users f ON f.id = t.from_id "
        "JOIN users d ON d.id = t.to_id "
        "WHERE t.from_id = %s OR t.to_id = %s ORDER BY t.id DESC",
        (me, me),
    )
    return render_template("wallet.html", balance=balance, history=history,
                           token=session.get("token"))


@app.route("/transfer", methods=["POST"])
def transfer():
    if not login_required("student"):
        return redirect(url_for("login"))
    me = session["user_id"]
    amount = parse_amount(request.form.get("amount"))
    message = request.form.get("message", "")
    friend = query(
        "SELECT id FROM users WHERE username = %s AND role = 'student'",
        (request.form.get("to", "").strip(),),
    )
    if amount is None or not friend or friend[0]["id"] == me:
        flash("Transfer refused: check the name and the amount.")
        return redirect(url_for("wallet"))
    if not transfer_funds(me, friend[0]["id"], amount, message):
        flash("Transfer refused: check the name and that the card has enough balance.")
        return redirect(url_for("wallet"))
    log(f"transfer from={session['username']} to_id={friend[0]['id']} amount={amount}")
    flash("Money sent.")
    return redirect(url_for("wallet"))


@app.route("/search")
def search():
    if not login_required():
        return redirect(url_for("login"))
    q = request.args.get("q", "")
    results, error = [], None
    if q:
        results = query(
            "SELECT id, username FROM users "
            "WHERE role = 'student' AND username ILIKE %s ORDER BY username",
            (f"%{q}%",),
        )
    return render_template("search.html", q=q, results=results, error=error)


@app.route("/api/receipt/<int:receipt_id>")
def api_receipt(receipt_id):
    ident = current_identity()
    if not ident:
        return jsonify({"error": "unauthorized"}), 401
    rows = query(
        "SELECT t.id, t.kind, t.amount, t.message, t.created_at, "
        "f.username AS sender, d.username AS receiver "
        "FROM transactions t JOIN users f ON f.id = t.from_id "
        "JOIN users d ON d.id = t.to_id "
        "WHERE t.id = %s AND (t.from_id = %s OR t.to_id = %s)",
        (receipt_id, ident.get("user_id"), ident.get("user_id")),
    )
    if not rows:
        return jsonify({"error": "not found"}), 404
    receipt = rows[0]
    receipt["amount"] = str(receipt["amount"])
    receipt["created_at"] = receipt["created_at"].isoformat(sep=" ", timespec="seconds")
    return jsonify(receipt)


# --- Cashier: top-ups ---------------------------------------------------------
def has_staff_role(identity, role):
    """Check that the staff account still exists with the required role."""
    if not identity or identity.get("role") != role:
        return False
    return bool(query("SELECT 1 FROM users WHERE id = %s AND role = %s",
                      (identity.get("user_id"), role)))


def credit_card(cashier_id, username, amount):
    """Credit a student and record the receipt together. Return any refusal reason."""
    conn = get_db()
    try:
        conn.autocommit = False
        with conn, conn.cursor() as cur:
            cur.execute(
                "SELECT id, balance FROM users WHERE username = %s "
                "AND role = 'student' FOR UPDATE", (username,),
            )
            card = cur.fetchone()
            if card is None:
                return "no such card"
            if card["balance"] + amount > MAX_AMOUNT:
                return "card balance limit exceeded"
            cur.execute("UPDATE users SET balance = balance + %s WHERE id = %s",
                        (amount, card["id"]))
            cur.execute(
                "INSERT INTO transactions (kind, from_id, to_id, amount, message) "
                "VALUES ('topup', %s, %s, %s, 'Top-up at the desk')",
                (cashier_id, card["id"], amount),
            )
    finally:
        conn.close()
    log(f"topup by_id={cashier_id} card={username} amount={amount}")
    return None


@app.route("/cashier")
def cashier():
    if not has_staff_role(session, "cashier"):
        return redirect(url_for("login"))
    topups = query(
        "SELECT t.id, t.amount, t.created_at, f.username AS cashier, d.username AS card "
        "FROM transactions t JOIN users f ON f.id = t.from_id "
        "JOIN users d ON d.id = t.to_id WHERE t.kind = 'topup' "
        "ORDER BY t.id DESC LIMIT 10"
    )
    return render_template("cashier.html", topups=topups)


@app.route("/topup", methods=["POST"])
def topup():
    if not has_staff_role(session, "cashier"):
        return redirect(url_for("login"))
    amount = parse_amount(request.form.get("amount"))
    username = request.form.get("username", "").strip()
    if amount is None:
        flash("Top-up refused: enter a positive amount with at most two decimal places.")
    else:
        error = credit_card(session["user_id"], username, amount)
        flash(f"Top-up refused: {error}." if error else f"Added {amount} to the card of {username}.")
    return redirect(url_for("index"))


@app.route("/api/topup", methods=["POST"])
def api_topup():
    ident = current_identity()
    if not has_staff_role(ident, "cashier"):
        return jsonify({"error": "unauthorized"}), 401
    if not request.is_json:
        return jsonify({"error": "expected JSON"}), 400
    try:
        data = json.loads(request.get_data(), parse_float=Decimal)
    except (ValueError, RecursionError):
        return jsonify({"error": "invalid JSON"}), 400
    if not isinstance(data, dict) or not isinstance(data.get("username"), str):
        return jsonify({"error": "expected a card username"}), 400
    username = data["username"].strip()
    amount = parse_amount(str(data.get("amount")))
    if amount is None:
        return jsonify({"error": "bad amount"}), 400
    error = credit_card(ident["user_id"], username, amount)
    if error:
        return jsonify({"error": error}), 404 if error == "no such card" else 400
    return jsonify({"ok": True, "card": username, "added": str(amount)})


# --- Admin: users and server tools --------------------------------------------
def render_admin(tool_output=None):
    users = query("SELECT id, username, role, balance FROM users ORDER BY id")
    return render_template("admin.html", users=users, tool_output=tool_output)


@app.route("/admin")
def admin():
    if not has_staff_role(session, "admin"):
        return redirect(url_for("login"))
    return render_admin()


@app.route("/admin/users", methods=["POST"])
def admin_users():
    if not has_staff_role(session, "admin"):
        return redirect(url_for("login"))
    action = request.form.get("action")
    if action == "create":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        role = request.form.get("role", "student")
        if not username or not password or role not in {"student", "cashier", "admin"}:
            abort(400, description="Enter a username, password and valid role.")
        created = query(
            "INSERT INTO users (username, password, role) VALUES (%s, %s, %s) "
            "ON CONFLICT (username) DO NOTHING RETURNING id",
            (username, hash_password(password), role),
        )
        if not created:
            flash("That username already exists.")
    elif action == "delete":
        user_id = request.form.get("user_id", "")
        if not re.fullmatch(r"[0-9]{1,10}", user_id) or not 1 <= int(user_id) <= 2147483647:
            abort(400, description="Invalid user ID.")
        query("DELETE FROM users WHERE id = %s", (int(user_id),))
    else:
        abort(400, description="Unknown user action.")
    return redirect(url_for("admin"))


@app.route("/admin/export-info", methods=["POST"])
def admin_export_info():
    """Show the size and date of a monthly export file."""
    if not has_staff_role(session, "admin"):
        return redirect(url_for("login"))
    name = request.form.get("name", "")
    if not re.fullmatch(r"transactions-[0-9]{4}-(?:0[1-9]|1[0-2])\.csv", name):
        return render_admin("Enter a monthly export name such as transactions-2026-11.csv.")
    try:
        info = os.stat(os.path.join(EXPORT_DIR, name), follow_symlinks=False)
        if not stat.S_ISREG(info.st_mode):
            return render_admin("Export unavailable.")
    except OSError:
        return render_admin("Export unavailable.")
    modified = datetime.fromtimestamp(info.st_mtime).isoformat(sep=" ", timespec="seconds")
    log(f"admin export-info name={name!r}")
    return render_admin(f"{name} | {info.st_size} bytes | {modified}")


@app.route("/admin/log-count", methods=["POST"])
def admin_log_count():
    """Count the log lines that contain a word."""
    if not has_staff_role(session, "admin"):
        return redirect(url_for("login"))
    word = request.form.get("word", "")
    result = subprocess.run(
        ["grep", "-c", "--", word, LOG_FILE],
        capture_output=True, text=True, timeout=10,
    )
    return render_admin(f"{result.stdout.strip() or 0} line(s) contain {word!r}")


@app.route("/healthz")
def healthz():
    try:
        get_db().close()
        return "ok", 200
    except Exception as e:
        return f"db error: {e}", 500


if __name__ == "__main__":
    provision_seed_admin()
    app.run(host="0.0.0.0", port=5000)
