import hashlib

from registry import ROOT, Registry

registry = Registry(ROOT / "instance/address")
sender, recipient, _ = registry.accounts
contract = registry.functions

number = registry.create("Демонстрационная проба", sender)
registry.send(contract.transferSample(number, recipient), sender)
registry.send(contract.confirmReceipt(number), recipient)
registry.send(contract.startResearch(number), recipient)
digest = hashlib.sha256("Пример результата".encode()).digest()
registry.send(contract.addResearchResult(number, digest), recipient)

for record in registry.history(number):
    print(record["stage"], record["actor"], record["hash"] or "-")
