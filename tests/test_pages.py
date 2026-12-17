import unittest

from app import create_app
from tests.network import test_network


class PagesTest(unittest.TestCase):
    def setUp(self):
        folder, url = self.enterContext(test_network())
        self.client = create_app(folder, url).test_client()
        self.login("A", "1111")
        self.client.post("/api/samples", json={"label": "<test>"})
        self.path = "/samples/LAB-00001"

    def login(self, lab, pin):
        self.client.post("/api/login", json={"lab": lab, "pin": pin})

    def page(self):
        response = self.client.get(self.path)
        self.assertEqual(response.status_code, 200)
        return response.get_data(as_text=True)

    def test_receipt_form_for_recipient_only(self):
        self.assertIn("&lt;test&gt;", self.page())
        self.client.post("/api" + self.path + "/transfer", json={"recipient": "B"})
        self.assertNotIn("Подтвердить получение", self.page())
        self.login("B", "2222")
        self.assertIn("Подтвердить получение", self.page())
        self.client.post("/api" + self.path + "/confirm", json={})
        self.assertIn("Начать исследование", self.page())
        self.assertNotIn("Подтвердить получение", self.page())

    def test_result_and_public_page(self):
        self.client.post("/api" + self.path + "/research", json={})
        self.assertIn("Сохранить результат", self.page())
        self.client.post("/api" + self.path + "/result", json={"text": "Закрытый отчёт"})
        self.assertIn("Закрытый отчёт", self.page())
        self.client.post("/api/logout", json={})
        self.assertNotIn("Закрытый отчёт", self.page())
        self.assertIn("Печать этикетки", self.page())
