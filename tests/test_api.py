import sqlite3
import unittest

from app import create_app
from tests.network import test_network


class ApiTest(unittest.TestCase):
    def setUp(self):
        self.folder, self.url = self.enterContext(test_network())
        self.app = create_app(self.folder, self.url)
        self.app.testing = True
        self.client = self.app.test_client()
        self.login("A", "1111")
        response = self.client.post("/api/samples", json={"label": "Проба № 1"})
        self.assertEqual(response.status_code, 201)
        self.path = "/api/samples/" + response.json["id"]

    def login(self, lab, pin):
        response = self.client.post("/api/login", json={"lab": lab, "pin": pin})
        self.assertEqual(response.status_code, 200)

    def act(self, action, **data):
        return self.client.post(f"{self.path}/{action}", json=data)

    def test_receipt(self):
        self.assertEqual(self.act("transfer", recipient="B").status_code, 200)
        self.assertEqual(self.act("confirm").status_code, 409)
        self.login("B", "2222")
        self.assertEqual(self.act("confirm").json["stage"], "accepted")
        self.assertEqual(self.act("store").json["stage"], "stored")
        self.assertEqual(self.act("dispose").json["stage"], "disposed")
        self.assertEqual(self.act("store").status_code, 409)
        self.assertEqual(len(self.client.get(self.path).json["history"]), 5)

    def test_report_integrity(self):
        self.assertEqual(self.act("result", text="Ошибка").status_code, 409)
        with sqlite3.connect(self.folder / "reports.sqlite") as db:
            self.addCleanup(db.close)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM reports").fetchone()[0], 0)
            self.act("research")
            last = self.act("result", text="Исходный текст").json["history"][-1]
            self.assertEqual(last["check"], "ok")
            self.assertEqual(last["text"], "Исходный текст")
            self.client.post("/api/logout", json={})
            self.assertNotIn("text", self.client.get(self.path).json["history"][-1])
            db.execute("UPDATE reports SET body = 'Подмена'")
            db.commit()
            self.assertEqual(self.client.get(self.path).json["history"][-1]["check"], "changed")
            db.execute("DELETE FROM reports")
            db.commit()
            self.assertEqual(self.client.get(self.path).json["history"][-1]["check"], "missing")

    def test_invalid_input(self):
        self.assertEqual(self.client.post("/api/samples", json={"label": "  "}).status_code, 400)
        self.assertEqual(self.client.post("/api/samples", json={"label": "я"*41}).status_code, 400)
        self.assertEqual(self.client.get("/api/samples/LAB-99999").status_code, 404)
        self.assertEqual(self.act("transfer", recipient="Z").status_code, 400)
        self.assertEqual(self.act("transfer", recipient="A").status_code, 409)
        self.assertEqual(self.act("result", text=" ").status_code, 400)
        self.assertEqual(self.client.post("/api/login", json={"lab":"A","pin":"-"}).status_code, 401)
        self.client.post("/api/logout", json={})
        self.assertEqual(self.act("dispose").status_code, 401)
        self.assertEqual(self.client.post("/api/samples", data="abc").status_code, 400)

    def test_qr_and_ids(self):
        other = self.client.post("/api/samples", json={"label": "Проба № 1"}).json
        self.assertEqual(other["id"], "LAB-00002")
        svg = self.client.get(self.path + "/qr.svg")
        self.assertEqual(svg.mimetype, "image/svg+xml")
        self.assertIn(b"<svg", svg.data)
        self.assertEqual(len(self.client.get("/api/samples").json["samples"]), 2)
