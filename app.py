import os
import secrets

from flask import Flask, abort, request, session
from web3.exceptions import ContractLogicError, Web3RPCError
from werkzeug.exceptions import HTTPException

from registry import ROOT, Registry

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
    pins = {key: os.getenv(f"LAB_PIN_{key}", str(i) * 4) for i, key in enumerate(LABS, 1)}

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

    return app


if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=5000)
