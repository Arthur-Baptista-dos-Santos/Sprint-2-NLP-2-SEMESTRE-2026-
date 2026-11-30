"""Prints das telas da plataforma IMS Forzy onde a camada de PLN se integra.

Serve uma cópia local do repositório FORZY-PRINCIPAL em 127.0.0.1 e usa o usuário de
demonstração definido no próprio código do protótipo (lido em tempo de execução; a senha
não é copiada para este repositório).

Uso:
    python scripts/capturar_plataforma.py <pasta_FORZY-PRINCIPAL>
"""

from __future__ import annotations

import functools
import re
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright

from forzy_pln import DIR_EVIDENCIAS

PORTA = 8760
DESTINO = DIR_EVIDENCIAS / "prints_plataforma"
TELAS = ["inicio", "dashboard", "diagnostico", "assistente", "governanca"]


class _Silencioso(SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        return None


def principal(pasta: Path) -> None:
    """Abre cada tela e salva um print."""
    DESTINO.mkdir(parents=True, exist_ok=True)
    senha = re.search(r"SENHA_INICIAL\s*=\s*'([^']+)'", (pasta / "auth.js").read_text("utf-8"))
    if senha is None:
        raise SystemExit("usuário de demonstração não encontrado no auth.js")
    manipulador = functools.partial(_Silencioso, directory=str(pasta))
    servidor = ThreadingHTTPServer(("127.0.0.1", PORTA), manipulador)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as playwright:
            navegador = playwright.chromium.launch(channel="msedge")
            pagina = navegador.new_page(viewport={"width": 1440, "height": 900})
            pagina.goto(f"http://127.0.0.1:{PORTA}/vision.html")
            pagina.wait_for_timeout(2500)
            pagina.fill("#login-user", "joao.franco")
            pagina.fill("#login-password", senha.group(1))
            pagina.press("#login-password", "Enter")
            pagina.wait_for_timeout(2500)
            for numero, tela in enumerate(TELAS, start=1):
                pagina.evaluate("t => window.showScreen(t)", tela)
                pagina.wait_for_timeout(2000)
                # Fecha avisos flutuantes que cobrem a tela antes do print.
                pagina.keyboard.press("Escape")
                pagina.screenshot(path=DESTINO / f"{numero:02d}_{tela}.png")
                print("capturado", tela, flush=True)
            navegador.close()
    finally:
        servidor.shutdown()


if __name__ == "__main__":
    principal(Path(sys.argv[1]).resolve())
