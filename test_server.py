import unittest
from server import connect, change, state
from retrieval import suggest


class SupportTests(unittest.TestCase):
    def setUp(self):
        self.db = connect(":memory:")
        self.addCleanup(self.db.close)

    def act(self, action, version=0, **fields):
        change(self.db, dict(action=action, id=1, version=version, **fields))

    def first(self):
        return state(self.db)["tickets"][-1]

    def test_grounding(self):
        ticket = self.first()
        self.assertIn(ticket["sources"][0]["body"], ticket["draft"])
        self.assertIn("duplicate", ticket["sources"][0]["hits"])

    def test_conflicting_sources(self):
        article = dict(title="duplicate charge", body="check payments")
        self.assertFalse(suggest(self.first(), [article, article])["draft"])

    def test_abstain(self):
        self.assertFalse(state(self.db)["tickets"][2]["draft"])

    def test_stale_update(self):
        self.act("Assign", owner="Sales")
        with self.assertRaises(ValueError):
            self.act("Resolve", note="Approved")
        self.assertEqual(len(self.first()["events"]), 1)

    def test_resolution(self):
        self.act("Resolve", note="Approved")
        with self.assertRaises(ValueError):
            self.act("Note", 1, note="closed")
        self.act("Reopen", 1)
        self.assertEqual(self.first()["status"], "Open")

    def test_escalation(self):
        self.act("Escalate", note="Check statement")
        self.assertEqual(self.first()["owner"], "Specialist")

    def test_empty_reply(self):
        with self.assertRaises(ValueError):
            self.act("Resolve", note=" ")
        self.assertEqual(self.first()["version"], 0)


class ApiTests(unittest.TestCase):
    def setUp(self):
        from server import create_app

        self.env = dict(
            APP_ENV="production",
            OPERATOR_PASSWORD="long operator test value",
            VIEWER_PASSWORD="long viewer test value",
            DB=":memory:",
        )
        app = create_app(self.env)
        self.addCleanup(app.extensions["database"].close)
        self.client = app.test_client()
        self.auth = ("operator", self.env["OPERATOR_PASSWORD"])

    def test_production_requires_password(self):
        from server import create_app

        with self.assertRaises(RuntimeError):
            create_app(dict(APP_ENV="production"))

    def test_accounts(self):
        self.assertEqual(self.client.get("/api").status_code, 401)
        viewer = ("viewer", self.env["VIEWER_PASSWORD"])
        self.assertEqual(self.client.get("/api", auth=viewer).json["role"], "viewer")
        self.assertEqual(
            self.client.post("/api", auth=viewer, json={}).status_code, 403
        )

    def test_priority_retry(self):
        body = dict(
            key="priority-test-001", action="Priority", priority="Low", id=1, version=0
        )
        for _ in range(2):
            r = self.client.post("/api", json=body, auth=self.auth)
            self.assertEqual(r.status_code, 200)
            self.assertEqual(r.json["tickets"][-1]["priority"], "Low")
            self.assertEqual(len(r.json["tickets"][-1]["events"]), 1)
        body["priority"] = "High"
        self.assertEqual(
            self.client.post("/api", json=body, auth=self.auth).status_code, 409
        )

    def test_cross_site(self):
        response = self.client.post(
            "/api", auth=self.auth, json={}, headers={"Sec-Fetch-Site": "cross-site"}
        )
        self.assertEqual(response.status_code, 415)
