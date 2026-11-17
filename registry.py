import json
from pathlib import Path

from web3 import Web3

ROOT = Path(__file__).resolve().parent
STAGES = ("received", "transit", "stored", "research", "result", "disposed", "accepted")


class Registry:
    def __init__(self, address_file, url="http://127.0.0.1:8545"):
        self.web3 = Web3(Web3.HTTPProvider(url, request_kwargs={"timeout": 5}))
        if not self.web3.is_connected():
            raise RuntimeError("Запустите локальную сеть командой npm run chain")
        if self.web3.eth.chain_id != 31337:
            raise RuntimeError("Ожидалась локальная сеть Anvil с chain ID 31337")

        artifact = ROOT / "contracts/build/registry.json"
        if not artifact.exists():
            raise RuntimeError("Скомпилируйте контракт командой npm run compile")
        build = json.loads(artifact.read_text(encoding="utf-8"))
        self.accounts = self.web3.eth.accounts[:3]
        if len(self.accounts) != 3:
            raise RuntimeError("Нужны три тестовых аккаунта Anvil")

        if address_file.exists():
            address = address_file.read_text().strip()
        else:
            contract = self.web3.eth.contract(abi=build["abi"], bytecode=build["bytecode"])
            receipt = self.send(contract.constructor(self.accounts), self.accounts[0])
            address = receipt.contractAddress
            address_file.parent.mkdir(parents=True, exist_ok=True)
            address_file.write_text(address)

        if self.web3.eth.get_code(address).hex() != build["runtime"]:
            raise RuntimeError("Код реестра не совпадает. Проверьте сеть и файл адреса.")
        self.contract = self.web3.eth.contract(address, abi=build["abi"])
        self.functions = self.contract.functions
        if not all(self.functions.participants(a).call() for a in self.accounts):
            raise RuntimeError("Список лабораторий не совпадает с контрактом")

    def send(self, operation, sender):
        tx = operation.transact({"from": sender})
        receipt = self.web3.eth.wait_for_transaction_receipt(tx, timeout=15)
        if receipt.status != 1:
            raise RuntimeError("Транзакция отклонена")
        return receipt

    def create(self, label, sender):
        receipt = self.send(self.functions.createSample(label), sender)
        event = self.contract.events.Registered().process_receipt(receipt)[0]
        return event["args"]["id"]

    def count(self):
        return self.functions.sampleCount().call()

    def sample(self, number):
        label, holder, recipient, stage = self.functions.getSample(number).call()
        return {
            "id": f"LAB-{number:05d}",
            "label": label,
            "holder": holder,
            "recipient": recipient if stage == 1 else None,
            "stage": STAGES[stage],
        }

    def history(self, number):
        records = self.functions.getSampleHistory(number).call()
        return [
            {
                "stage": STAGES[stage],
                "time": timestamp,
                "actor": actor,
                "recipient": recipient if stage == 1 else None,
                "hash": digest.hex() if stage == 4 else None,
            }
            for stage, timestamp, actor, recipient, digest in records
        ]
