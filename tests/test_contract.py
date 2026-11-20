import hashlib
import unittest

from web3.exceptions import ContractLogicError, Web3RPCError

from registry import Registry
from tests.network import test_network


class ContractTest(unittest.TestCase):
    def setUp(self):
        folder, self.url = self.enterContext(test_network())
        self.path = folder / "address"
        self.registry = Registry(self.path, self.url)
        self.a, self.b, self.c = self.registry.accounts
        self.f = self.registry.functions
        self.send = self.registry.send
        self.id = self.registry.create("Тестовая проба", self.a)

    def rejected(self, command, actor):
        before = self.registry.history(self.id)
        with self.assertRaises((ContractLogicError, Web3RPCError)):
            self.send(command, actor)
        self.assertEqual(self.registry.history(self.id), before)

    def test_round_trip(self):
        self.send(self.f.storeSample(self.id), self.a)
        self.send(self.f.transferSample(self.id, self.b), self.a)
        self.assertEqual(self.registry.sample(self.id)["holder"], self.a)
        self.send(self.f.confirmReceipt(self.id), self.b)
        self.send(self.f.startResearch(self.id), self.b)
        digest = hashlib.sha256(b"example").digest()
        self.send(self.f.addResearchResult(self.id, digest), self.b)
        self.send(self.f.disposeSample(self.id), self.b)
        reopened = Registry(self.path, self.url)
        records = reopened.history(self.id)
        self.assertEqual([r["stage"] for r in records],
                         ["received", "stored", "transit", "accepted", "research", "result", "disposed"])
        self.assertEqual(records[2]["recipient"], self.b)
        self.assertEqual(records[3]["actor"], self.b)
        self.assertEqual(records[5]["hash"], digest.hex())
        self.rejected(self.f.startResearch(self.id), self.b)
        self.rejected(self.f.transferSample(self.id, self.a), self.b)

    def test_wrong_recipient(self):
        outsider = self.registry.web3.eth.accounts[3]
        self.rejected(self.f.createSample("test"), outsider)
        self.rejected(self.f.transferSample(self.id, outsider), self.a)
        self.rejected(self.f.transferSample(self.id, self.a), self.a)
        self.rejected(self.f.transferSample(self.id, self.c), self.b)
        self.send(self.f.transferSample(self.id, self.b), self.a)
        self.rejected(self.f.confirmReceipt(self.id), self.c)
        self.rejected(self.f.disposeSample(self.id), self.a)
        self.send(self.f.confirmReceipt(self.id), self.b)
        self.rejected(self.f.confirmReceipt(self.id), self.b)
        self.rejected(self.f.storeSample(self.id), self.a)

    def test_result_order(self):
        self.rejected(self.f.addResearchResult(self.id, b"x" * 32), self.a)
        self.send(self.f.startResearch(self.id), self.a)
        self.rejected(self.f.disposeSample(self.id), self.a)
        self.rejected(self.f.addResearchResult(self.id, bytes(32)), self.a)
        self.rejected(self.f.addResearchResult(self.id, b"x" * 32), self.b)
