import json
import os
import sqlite3
import secrets
import threading
from flask import Flask, request, g, send_from_directory
from pathlib import Path
from retrieval import build_index, search

ROOT = Path(__file__).parent
SCHEMA = """
CREATE TABLE IF NOT EXISTS tickets(
 id INTEGER PRIMARY KEY, name TEXT, subject TEXT, body TEXT, status TEXT DEFAULT 'Open',
 owner TEXT DEFAULT 'Unassigned', version INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS articles(id INTEGER PRIMARY KEY, title TEXT UNIQUE, body TEXT);
CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY, ticket INTEGER REFERENCES tickets,
 action TEXT, note TEXT, stamp TEXT DEFAULT CURRENT_TIMESTAMP);
"""
ARTICLES = [
    (
        "Billing · Duplicate charge",
        "If you see a duplicate charge after a plan upgrade, check whether both payments have settled. If they have, share the two invoice numbers so we can review the extra payment. Please leave out card details.",
    ),
    (
        "Access · Reset password",
        "Use the reset password link on the login page. The email link expires after 30 minutes. Request a fresh link if the first one expired.",
    ),
    (
        "Workspace · Invite members",
        "To invite team members, open Workspace settings, select Members and choose Invite. Only an admin can add a new member.",
    ),
    (
        "Billing · Export invoices",
        "To export invoices as PDF files, open Billing history and select Download on each invoice. Only billing admins have access.",
    ),
    (
        "Data · CSV export",
        "Open Reports, choose your date range and select Export CSV. Large reports arrive by email within one hour.",
    ),
    (
        "Plans · Cancel subscription",
        "To cancel a subscription, open Plan settings and choose Cancel renewal. Access continues until the end of the paid period.",
    ),
]
SAMPLES = [
    (
        "Maya Chen",
        "Duplicate charge after upgrade",
        "Hi there, we upgraded our team to Pro yesterday and now I see two payments on our statement. Could you check the duplicate charge and let me know what you need from me?",
    ),
    (
        "Arjun Patel",
        "Reset password link expired",
        "The login email arrived late. Can I request a new link?",
    ),
    ("Leah Carter", "Invite team members", "Where can an admin add a member?"),
    (
        "Sam Rivera",
        "Export invoices as PDF",
        "Can I download last month’s invoice from billing history?",
    ),
    ("Noah Kim", "Enterprise procurement", "Do you support contracts in Japanese?"),
    ("Aisha Ali", "CSV export missing", "Where do large reports arrive?"),
    ("Leo Park", "Cancel subscription", "Will we lose access before renewal?"),
]


def connect(path):
    db = sqlite3.connect(path, check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.executescript("PRAGMA journal_mode=WAL; PRAGMA foreign_keys=ON;" + SCHEMA)
    if "priority" not in [r[1] for r in db.execute("pragma table_info(tickets)")]:
        db.execute("alter table tickets add column priority text default 'Normal'")
    db.execute("create table if not exists requests(key text primary key,payload text)")

    with db:
        if not db.execute("select count(*) from tickets").fetchone()[0]:
            db.executemany(
                "insert into tickets(name,subject,body) values(?,?,?)", SAMPLES
            )
            db.execute("update tickets set priority='High' where id in (1,5)")
            db.executemany("insert into articles(title,body) values(?,?)", ARTICLES)
    return db


def state(db):
    articles = list(map(dict, db.execute("select * from articles")))
    tickets = list(map(dict, db.execute("select * from tickets order by id desc")))
    index = build_index(articles)
    for t in tickets:
        t.update(search(t, index))
        t["events"] = list(
            map(
                dict,
                db.execute(
                    "select * from events where ticket=? order by id", (t["id"],)
                ),
            )
        )
    return dict(tickets=tickets, articles=articles)


def change(db, data):
    def field(k, limit=3000):
        v = data.get(k)
        if not isinstance(v, str) or not 0 < len(v.strip()) <= limit:
            raise ValueError("Invalid " + k)
        return v.strip()

    action = field("action")
    with db:
        if "key" in data:
            key = field("key", 64)
            payload = json.dumps(data, sort_keys=True)
            prior = db.execute(
                "select payload from requests where key=?", (key,)
            ).fetchone()
            if prior:
                if prior[0] != payload:
                    raise ValueError("Request key conflict")
                return
            db.execute("insert into requests values(?,?)", (key, payload))
        if action == "ticket":
            db.execute(
                "insert into tickets(name,subject,body) values(?,?,?)",
                (field("name", 60), field("subject", 120), field("body")),
            )
            return
        if action == "article":
            db.execute(
                "insert into articles(title,body) values(?,?)",
                (field("title", 100), field("body", 1800)),
            )
            return
        if type(data.get("id")) is not int:
            raise ValueError("Choose a ticket")
        row = db.execute("select * from tickets where id=?", (data["id"],)).fetchone()
        if not row or row["version"] != data.get("version"):
            raise ValueError("Ticket changed. Refresh before continuing.")
        status, owner = row["status"], row["owner"]
        note = ""
        if action == "Reopen" and status == "Resolved":
            status = "Open"
        elif status == "Resolved":
            raise ValueError("Reopen first")
        elif action == "Resolve":
            note, status = field("note"), "Resolved"
        elif action == "Escalate":
            note, status, owner = field("note"), "Escalated", "Specialist"
        elif action == "Note":
            note = field("note")
        elif action == "Priority":
            note = field("priority")
            if note not in ["High", "Normal", "Low"]:
                raise ValueError("Invalid priority")
            db.execute("update tickets set priority=? where id=?", (note, row["id"]))
        elif action == "Assign":
            owner = note = field("owner", 40)
        else:
            raise ValueError("Unknown action")
        db.execute(
            "update tickets set status=?,owner=?,version=version+1 where id=?",
            (status, owner, row["id"]),
        )
        db.execute(
            "insert into events(ticket,action,note) values(?,?,?)",
            (row["id"], action, note),
        )


def create_app(env=None):
    env = os.environ if env is None else env
    users = {
        role: env.get(role.upper() + "_PASSWORD") for role in ["operator", "viewer"]
    }
    if (env.get("APP_ENV") == "production" or users["viewer"]) and not users[
        "operator"
    ]:
        raise RuntimeError("Missing OPERATOR_PASSWORD")
    if any(p and len(p.encode()) < 16 for p in users.values()):
        raise RuntimeError("Passwords must be at least 16 bytes")
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 32000
    db = connect(env.get("DB", "relay.db"))
    lock = threading.Lock()
    app.extensions["database"] = db

    @app.before_request
    def authenticate():
        if request.path == "/healthz":
            return
        g.role = "demo"
        if users["operator"]:
            auth = request.authorization
            if (
                not auth
                or auth.type != "basic"
                or not users.get(auth.username)
                or not secrets.compare_digest(
                    users[auth.username].encode(), (auth.password or "").encode()
                )
            ):
                return (
                    {"error": "Sign in required"},
                    401,
                    {"WWW-Authenticate": 'Basic realm="RelayDesk"'},
                )
            g.role = auth.username
        if request.method == "POST" and g.role == "viewer":
            return {"error": "Read-only account"}, 403

    @app.after_request
    def headers(response):
        response.headers.update(
            {
                "Cache-Control": "no-store",
                "X-Content-Type-Options": "nosniff",
                "Content-Security-Policy": "default-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'; script-src-attr 'unsafe-inline'; style-src 'self' 'unsafe-inline'",
            }
        )
        return response

    @app.get("/healthz")
    def health():
        with lock:
            db.execute("select 1")
        return {"ok": True}

    @app.get("/")
    def index():
        return send_from_directory(ROOT / "static", "index.html")

    @app.route("/api", methods=["GET", "POST"])
    def api():
        with lock:
            if request.method == "POST":
                if (
                    request.headers.get("Sec-Fetch-Site") == "cross-site"
                    or request.mimetype != "application/json"
                ):
                    return {"error": "Use same-origin JSON"}, 415
                data = request.get_json(silent=True)
                if not isinstance(data, dict) or not isinstance(data.get("key"), str):
                    return {"error": "Request key required"}, 400
                try:
                    change(db, data)
                except sqlite3.IntegrityError:
                    return {"error": "Article title already exists"}, 409
                except ValueError as error:
                    return {"error": str(error)}, 409 if "changed" in str(
                        error
                    ) or "conflict" in str(error) else 400
            return dict(state(db), role=g.role)

    return app


if __name__ == "__main__":
    from waitress import serve

    serve(
        create_app(),
        host="0.0.0.0" if os.getenv("APP_ENV") == "production" else "127.0.0.1",
        port=int(os.getenv("PORT", 8101)),
        max_request_body_size=32768,
        threads=4,
    )
