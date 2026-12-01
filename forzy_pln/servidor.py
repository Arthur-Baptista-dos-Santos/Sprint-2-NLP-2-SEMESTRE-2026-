"""Interface web local do assistente, para demonstração.

Uso:
    python -m forzy_pln.servidor            # http://127.0.0.1:8765

Escuta apenas em 127.0.0.1, valida o cabeçalho Host (contra DNS rebinding), exige JSON,
limita o tamanho da requisição e envia política de segurança de conteúdo restritiva.
"""

from __future__ import annotations

import json
import threading
from dataclasses import asdict
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from forzy_pln.assistente import Assistente
from forzy_pln.montagem import contextos_operacionais, montar_assistente

PORTA = 8765
LIMITE_CORPO = 4096
LIMITE_PERGUNTA = 600
DIR_WEB = Path(__file__).resolve().parent / "web"
ARQUIVOS = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/estilo.css": ("estilo.css", "text/css; charset=utf-8"),
}


class Aplicacao:
    """Estado compartilhado: um assistente (memória) por ativo, acesso serializado."""

    def __init__(self) -> None:
        self.contextos = contextos_operacionais()
        self.modelo = montar_assistente()
        self.sessoes: dict[str, Assistente] = {}
        self.trava = threading.Lock()

    def perguntar(self, pergunta: str, ativo: str) -> dict[str, object]:
        """Encaminha a pergunta ao assistente da sessão do ativo.

        Raises:
            ValueError: Se o ativo não existir.
        """
        if ativo not in self.contextos:
            raise ValueError("ativo desconhecido")
        with self.trava:
            sessao = self.sessoes.setdefault(
                ativo,
                Assistente(
                    self.modelo.recuperador,
                    self.modelo.limiar_abstencao,
                    self.modelo.limiar_confianca_alta,
                ),
            )
            resposta = sessao.perguntar(pergunta, ativo, self.contextos[ativo])
        return asdict(resposta)


def criar_manipulador(aplicacao: Aplicacao, porta: int) -> type[BaseHTTPRequestHandler]:
    """Cria o manipulador HTTP ligado à aplicação."""
    hosts = {f"127.0.0.1:{porta}", f"localhost:{porta}"}

    class Manipulador(BaseHTTPRequestHandler):
        server_version = "ForzyPLN"
        sys_version = ""

        def log_message(self, format: str, *args: object) -> None:
            return None

        def _enviar(self, status: int, corpo: bytes, tipo: str) -> None:
            self.send_response(status)
            self.send_header("Content-Type", tipo)
            self.send_header("Content-Length", str(len(corpo)))
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'",
            )
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(corpo)

        def _json(self, status: int, dados: object) -> None:
            corpo = json.dumps(dados, ensure_ascii=False).encode()
            self._enviar(status, corpo, "application/json; charset=utf-8")

        def _host_valido(self) -> bool:
            return self.headers.get("Host") in hosts

        def do_GET(self) -> None:
            if not self._host_valido():
                self._json(HTTPStatus.FORBIDDEN, {"erro": "host não permitido"})
            elif self.path == "/api/ativos":
                self._json(HTTPStatus.OK, aplicacao.contextos)
            elif self.path in ARQUIVOS:
                nome, tipo = ARQUIVOS[self.path]
                self._enviar(HTTPStatus.OK, (DIR_WEB / nome).read_bytes(), tipo)
            else:
                self._json(HTTPStatus.NOT_FOUND, {"erro": "não encontrado"})

        def _ler_corpo(self) -> bytes | None:
            """Lê o corpo dentro do limite; responder sem lê-lo derruba a conexão."""
            try:
                tamanho = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                return None
            if not 0 < tamanho <= LIMITE_CORPO:
                return None
            return self.rfile.read(tamanho)

        def do_POST(self) -> None:
            corpo = self._ler_corpo()
            if not self._host_valido():
                self._json(HTTPStatus.FORBIDDEN, {"erro": "host não permitido"})
                return
            if self.path != "/api/perguntar":
                self._json(HTTPStatus.NOT_FOUND, {"erro": "não encontrado"})
                return
            if self.headers.get_content_type() != "application/json":
                self._json(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, {"erro": "envie JSON"})
                return
            try:
                if corpo is None:
                    raise ValueError("tamanho inválido")
                dados = json.loads(corpo)
                pergunta = str(dados["pergunta"]).strip()
                if not 0 < len(pergunta) <= LIMITE_PERGUNTA:
                    raise ValueError("pergunta vazia ou longa demais")
                resposta = aplicacao.perguntar(pergunta, str(dados["ativo"]))
            except (ValueError, KeyError, TypeError, RecursionError):
                self._json(HTTPStatus.BAD_REQUEST, {"erro": "requisição inválida"})
                return
            self._json(HTTPStatus.OK, resposta)

    return Manipulador


def principal(porta: int = PORTA) -> None:
    """Inicia o servidor local."""
    servidor = ThreadingHTTPServer(("127.0.0.1", porta), criar_manipulador(Aplicacao(), porta))
    print(f"Assistente Forzy em http://127.0.0.1:{porta}", flush=True)
    servidor.serve_forever()


if __name__ == "__main__":
    principal()
