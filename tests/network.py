import socket
import subprocess
import sys
import time
from contextlib import contextmanager
from tempfile import TemporaryDirectory
from pathlib import Path

from registry import ROOT


@contextmanager
def test_network():
    binary = "anvil.exe" if sys.platform == "win32" else "anvil"
    anvil = next((ROOT / "node_modules/@foundry-rs").glob("anvil-*/bin/" + binary))
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]

    with TemporaryDirectory(dir=ROOT) as folder:
        process = subprocess.Popen([str(anvil), "--port", str(port), "--quiet", "--no-cors"])
        try:
            for _ in range(60):
                try:
                    with socket.create_connection(("127.0.0.1", port), timeout=0.1):
                        break
                except OSError:
                    time.sleep(0.05)
            else:
                raise RuntimeError("Не запустилась тестовая сеть")
            yield Path(folder), f"http://127.0.0.1:{port}"
        finally:
            process.terminate()
            process.wait(timeout=5)
