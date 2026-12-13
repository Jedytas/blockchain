import os
import re
import secrets
from datetime import datetime, timezone
from threading import Lock

import qrcode
from qrcode.image.svg import SvgPathImage
from requests.exceptions import RequestException

from flask import Flask, Response, abort, render_template, request, session
from web3.exceptions import ContractLogicError, Web3RPCError
from werkzeug.exceptions import HTTPException

from registry import ROOT, Registry
from reports import Reports

LABS = ("A", "B", "C")


def create_app(folder=ROOT / "instance", url="http://127.0.0.1:8545"):
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=secrets.token_hex(32),
        SESSION_COOKIE_SAMESITE="Strict",
        MAX_CONTENT_LENGTH=16_384,
    )
    registry = Registry(folder / "address", url)
    labs = dict(zip(LABS, registry.accounts))
    reports = Reports(folder / "reports.sqlite")
    writes = Lock()
    pins = {key: os.getenv(f"LAB_PIN_{key}", str(i) * 4) for i, key in enumerate(LABS, 1)}

    @app.errorhandler(RequestException)
    def unavailable(error):
        return {"error": "Нет связи с Anvil. Проверьте локальную сеть."}, 503

    @app.errorhandler(HTTPException)
    def http_error(error):
        return {"error": error.description}, error.code

    @app.errorhandler(Web3RPCError)
    @app.errorhandler(ContractLogicError)
    def contract_error(error):
        return {"error": "Контракт отклонил действие. Обновите карточку образца."}, 409

    @app.before_request
    def check_request():
        if request.method != "POST":
            return
        if not request.is_json or not isinstance(request.json, dict):
            abort(400, "Ожидается объект JSON")
        if request.endpoint != "login" and "lab" not in session:
            abort(401, "Войдите от имени лаборатории")

    @app.get("/api/session")
    def current_user():
        return {"lab": session.get("lab"), "accounts": labs}

    @app.post("/api/login")
    def login():
        lab = request.json.get("lab")
        pin = request.json.get("pin")
        if not isinstance(lab, str) or lab not in labs or not isinstance(pin, str):
            abort(400, "Укажите лабораторию и PIN")
        if not secrets.compare_digest(pin.encode(), pins[lab].encode()):
            abort(401, "Неверный PIN")
        session.clear()
        session["lab"] = lab
        return current_user()

    @app.post("/api/logout")
    def logout():
        session.clear()
        return current_user()

    def sample_number(sample_id):
        if not re.fullmatch(r"LAB-[0-9]{5,12}", sample_id):
            abort(404, "Образец не найден")
        number = int(sample_id[4:])
        if not 1 <= number <= registry.count() or sample_id != f"LAB-{number:05d}":
            abort(404, "Образец не найден")
        return number

    def text_field(key, limit):
        value = request.json.get(key)
        if not isinstance(value, str) or not value.strip() or len(value.strip()) > limit:
            abort(400, f"Заполните поле, не более {limit} символов")
        return value.strip()

    @app.get("/api/samples")
    def samples():
        return {"samples": [registry.sample(i) for i in range(registry.count(), 0, -1)]}

    @app.post("/api/samples")
    def register():
        label = text_field("label", 40)
        with writes:
            number = registry.create(label, labs[session["lab"]])
        return registry.sample(number), 201

    @app.get("/api/samples/<sample_id>")
    def details(sample_id):
        number = sample_number(sample_id)
        with writes:
            sample = registry.sample(number)
            sample["history"] = registry.history(number)
            reports.verify(number, sample["history"], "lab" in session)
        return sample

    @app.get("/api/samples/<sample_id>/qr.svg")
    def qr_code(sample_id):
        sample_number(sample_id)
        base = os.getenv("PUBLIC_BASE_URL", request.url_root).rstrip("/")
        image = qrcode.make(f"{base}/samples/{sample_id}", image_factory=SvgPathImage)
        return Response(image.to_string(), mimetype="image/svg+xml")

    @app.post("/api/samples/<sample_id>/result")
    def add_result(sample_id):
        number = sample_number(sample_id)
        text = text_field("text", 2000)
        with writes:
            reports.save(registry, number, text, labs[session["lab"]])
        return details(sample_id)

    @app.post("/api/samples/<sample_id>/<action>")
    def change_stage(sample_id, action):
        number = sample_number(sample_id)
        actor = labs[session["lab"]]
        contract = registry.functions
        commands = {
            "store": contract.storeSample,
            "confirm": contract.confirmReceipt,
            "research": contract.startResearch,
            "dispose": contract.disposeSample,
        }
        if action == "transfer":
            recipient = request.json.get("recipient")
            if not isinstance(recipient, str) or recipient not in labs:
                abort(400, "Выберите получателя")
            operation = contract.transferSample(number, labs[recipient])
        elif action in commands:
            operation = commands[action](number)
        else:
            abort(404, "Нет такого действия")
        with writes:
            registry.send(operation, actor)
        return details(sample_id)

    @app.context_processor
    def page_data():
        return {
            "lab": session.get("lab"),
            "labs": LABS,
            "account": labs.get(session.get("lab")),
            "names": {address: f"Лаборатория {key}" for key, address in labs.items()},
            "stages": {
                "received": "Получен", "transit": "В пути", "accepted": "Принят",
                "stored": "На хранении", "research": "На исследовании",
                "result": "Есть результат", "disposed": "Утилизирован",
            },
        }

    @app.get("/")
    def index():
        return render_template("index.html", samples=samples()["samples"])

    @app.template_filter("event_time")
    def event_time(timestamp):
        return datetime.fromtimestamp(timestamp, timezone.utc).strftime("%d.%m.%Y · %H:%M:%S")

    @app.get("/samples/<sample_id>")
    def card(sample_id):
        sample = details(sample_id)
        problems = any(event.get("check") in ("missing", "changed") for event in sample["history"])
        return render_template("sample.html", sample=sample, problems=problems)

    return app


if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=5000)
