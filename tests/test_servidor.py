"""Testes de segurança do servidor local, sem modelos."""

from __future__ import annotations

import http.client
import json
import threading
from collections.abc import Iterator
from http.server import ThreadingHTTPServer

import pytest

from forzy_pln.servidor import criar_manipulador


class _AplicacaoFalsa:
    contextos = {"MT-042": "sem alertas"}

    def perguntar(self, pergunta: str, ativo: str) -> dict[str, object]:
        if ativo not in self.contextos:
            raise ValueError("ativo desconhecido")
        return {"texto": pergunta}


@pytest.fixture
def porta() -> Iterator[int]:
    servidor = ThreadingHTTPServer(("127.0.0.1", 0), object)  # type: ignore[arg-type]
    numero = servidor.server_address[1]
    servidor.RequestHandlerClass = criar_manipulador(
        _AplicacaoFalsa(),  # type: ignore[arg-type]
        numero,
    )
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    yield numero
    servidor.shutdown()
    servidor.server_close()


def _pedir(
    porta: int,
    metodo: str,
    caminho: str,
    corpo: bytes | None = None,
    cabecalhos: dict[str, str] | None = None,
) -> tuple[int, dict[str, str], bytes]:
    conexao = http.client.HTTPConnection("127.0.0.1", porta, timeout=10)
    conexao.request(metodo, caminho, body=corpo, headers=cabecalhos or {})
    resposta = conexao.getresponse()
    return resposta.status, dict(resposta.getheaders()), resposta.read()


JSON = {"Content-Type": "application/json"}


def test_pergunta_valida_responde_com_cabecalhos_de_seguranca(porta: int) -> None:
    corpo = json.dumps({"pergunta": "ola", "ativo": "MT-042"}).encode()
    status, cabecalhos, _ = _pedir(porta, "POST", "/api/perguntar", corpo, JSON)
    assert status == 200
    assert "default-src 'self'" in cabecalhos["Content-Security-Policy"]
    assert cabecalhos["X-Content-Type-Options"] == "nosniff"


def test_host_estranho_e_recusado(porta: int) -> None:
    status, _, _ = _pedir(porta, "GET", "/api/ativos", cabecalhos={"Host": "evil.test"})
    assert status == 403


@pytest.mark.parametrize("caminho", ["/../servidor.py", "/web/app.js", "/.env"])
def test_somente_arquivos_da_lista_sao_servidos(porta: int, caminho: str) -> None:
    assert _pedir(porta, "GET", caminho)[0] == 404


def test_formulario_de_outra_origem_nao_e_aceito(porta: int) -> None:
    cabecalhos = {"Content-Type": "text/plain"}
    assert _pedir(porta, "POST", "/api/perguntar", b"{}", cabecalhos)[0] == 415


@pytest.mark.parametrize(
    "corpo",
    [
        b"nao-json",
        b"[1]",
        json.dumps({"pergunta": "x" * 700, "ativo": "MT-042"}).encode(),
        json.dumps({"pergunta": "oi", "ativo": "MT-999"}).encode(),
        b"x" * 5000,
    ],
)
def test_entradas_invalidas_retornam_400(porta: int, corpo: bytes) -> None:
    try:
        status = _pedir(porta, "POST", "/api/perguntar", corpo, JSON)[0]
    except (ConnectionAbortedError, ConnectionResetError):
        return  # corpo grande demais: o servidor encerra sem lê-lo
    assert status == 400
