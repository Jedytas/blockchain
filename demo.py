from registry import ROOT, Registry
from reports import Reports


def populate(registry, reports):
    if registry.count():
        raise SystemExit("Примеры можно добавить только в пустой реестр.")

    a, b, c = registry.accounts
    f = registry.functions
    send = registry.send
    first = registry.create("Вода из скважины № 7", a)
    send(f.transferSample(first, b), a)
    send(f.confirmReceipt(first), b)
    send(f.startResearch(first), b)
    reports.save(registry, first, "Проверка завершена. Отчёт № 214.", b)

    second = registry.create("Грунт с участка 12", c)
    send(f.disposeSample(second), c)
    third = registry.create("Контрольная проба воды", b)
    send(f.storeSample(third), b)
    fourth = registry.create("Фильтрат, серия 03", a)
    send(f.startResearch(fourth), a)
    fifth = registry.create("Образец стекла № 18", a)
    send(f.transferSample(fifth, b), a)
    registry.create("Питьевая вода, партия 25", a)


if __name__ == "__main__":
    folder = ROOT / "instance"
    populate(Registry(folder / "address"), Reports(folder / "reports.sqlite"))
    print("В реестр добавлено шесть примеров.")
