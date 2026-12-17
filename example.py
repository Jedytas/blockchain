import hashlib

from registry import Registry
from tests.network import test_network

# Отдельная сеть позволяет повторять пример без записей в основном журнале.
with test_network() as (folder, url):
    registry = Registry(folder / "address", url)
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
