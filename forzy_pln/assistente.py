"""Assistente de troubleshooting: RAG com abstenção, lastro numérico e rastreabilidade.

Camadas aplicadas a cada pergunta:

1. ativo desconhecido na pergunta ou no foco -> recusa determinística;
2. score do re-ranker abaixo do limiar calibrado -> recusa sem chamar o LLM;
3. o próprio LLM recusa quando os trechos não contêm a resposta;
4. verificação posterior: citações existentes e todo número da resposta presente no contexto;
5. aviso explícito quando um limite do manual do MT-042 é usado para outro motor.

Valores medidos citados na pergunta são classificados em código (``forzy_pln.faixas``) e
entregues prontos ao modelo.
"""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

from forzy_pln.base import BOMBAS, FROTA, ativos_citados, documentos_no_escopo
from forzy_pln.faixas import verificar_faixas
from forzy_pln.recuperacao import Recuperador, Resultado

URL_OLLAMA = "http://localhost:11434/api/chat"
MODELO_LLM = "qwen2.5:7b"
RECUSA = "Não encontrei essa informação na documentação técnica disponível."
ENCAMINHAMENTO = "Consulte o fabricante, o setor de engenharia ou o responsável de manutenção."

INSTRUCOES = f"""Você é o assistente técnico de troubleshooting do digital-twin Forzy.

Como responder:
1. Leia todos os trechos antes de decidir. Se algum trecho tratar do assunto da pergunta, responda com o que ele diz, mesmo que a pergunta use outras palavras ou não nomeie o motor.
2. Use somente os TRECHOS DE DOCUMENTAÇÃO e o ESTADO OPERACIONAL. Cite cada afirmação no formato [F1], [F2].
3. Copie os valores numéricos exatamente. Nunca calcule nem invente valores.
4. Em listas organizadas por periodicidade, nível ou faixa, ligue cada item somente ao rótulo da linha em que ele está escrito.
5. Se houver VERIFICAÇÃO DE FAIXA, ela foi calculada pelo sistema: adote essa classificação.
6. Segurança em primeiro lugar. Se a pergunta tiver uma premissa falsa ou pedir algo inseguro, negue de forma explícita e diga o que o trecho exige.
7. Responda em português do Brasil, direto, em no máximo 6 frases ou passos.

Somente quando nenhum trecho tratar do assunto (por exemplo, um dado que não aparece em lugar nenhum), responda exatamente: "{RECUSA}"
"""

REGRA_ALERTAS = (
    "COMO USAR OS ALERTAS: eles descrevem a situação do ativo e servem para priorizar a "
    "resposta. Procedimentos, limites e periodicidades vêm somente dos trechos. Não atribua ao "
    "ativo nenhum valor ou condição que não esteja escrito nos alertas. Os alertas nunca são "
    "motivo para recusar."
)

# Perguntas de continuação: herdam a pergunta anterior na busca.
CONTINUACAO = re.compile(
    r"^\s*(e|mas|então|entao|nesse caso|neste caso|e se|isso)\b", re.IGNORECASE
)

Gerador = Callable[[list[dict[str, str]]], str]


class LLMIndisponivel(RuntimeError):
    """O servidor local do Ollama não respondeu."""


def gerar_ollama(
    mensagens: list[dict[str, str]],
    modelo: str = MODELO_LLM,
    formato_json: bool = False,
    url: str = URL_OLLAMA,
) -> str:
    """Chama um modelo local do Ollama com temperatura zero e semente fixa."""
    corpo: dict[str, object] = {
        "model": modelo,
        "messages": mensagens,
        "stream": False,
        "options": {"temperature": 0, "seed": 42, "num_ctx": 4096, "num_predict": 450},
    }
    if formato_json:
        corpo["format"] = "json"
    requisicao = urllib.request.Request(
        url, data=json.dumps(corpo).encode(), headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(requisicao, timeout=300) as resposta:
            return str(json.load(resposta)["message"]["content"]).strip()
    except (urllib.error.URLError, TimeoutError) as erro:
        raise LLMIndisponivel(str(erro)) from erro


def _numeros(texto: str) -> set[float]:
    limpo = re.sub(r"\[F\d+\]", " ", texto)
    limpo = re.sub(r"(?m)^\s*\d+[.)]\s", " ", limpo)  # numeração de listas
    limpo = re.sub(r"\b(MT|BBA|EP)-?\d+\b", " ", limpo)
    limpo = re.sub(r"(?<=\d)\.(?=\d{3}\b)", "", limpo)  # separador de milhar: 20.000
    return {float(n.replace(",", ".")) for n in re.findall(r"\d+(?:[.,]\d+)?", limpo)}


def numeros_sem_lastro(resposta: str, fontes: Sequence[str]) -> list[float]:
    """Números presentes na resposta e ausentes de todas as fontes fornecidas."""
    permitidos: set[float] = set()
    for fonte in fontes:
        permitidos |= _numeros(fonte)
    return sorted(_numeros(resposta) - permitidos)


@dataclass
class Resposta:
    """Resposta do assistente e tudo o que permite auditá-la."""

    pergunta: str
    texto: str
    absteve: bool
    motivo: str
    confianca: str
    ativo: str | None
    fontes: list[dict[str, object]] = field(default_factory=list)
    numeros_sem_lastro: list[float] = field(default_factory=list)
    citacoes_invalidas: list[str] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)
    verificacoes: list[str] = field(default_factory=list)
    score_topo: float = 0.0
    modelo: str = ""


class Assistente:
    """Assistente conversacional com memória curta e contexto operacional."""

    def __init__(
        self,
        recuperador: Recuperador,
        limiar_abstencao: float,
        limiar_confianca_alta: float = 0.5,
        gerador: Gerador = gerar_ollama,
        modo: str = "hibrido_rerank",
        top_k: int = 4,
    ) -> None:
        self.recuperador = recuperador
        self.limiar_abstencao = limiar_abstencao
        self.limiar_confianca_alta = limiar_confianca_alta
        self.gerador = gerador
        self.modo = modo
        self.top_k = top_k
        self.historico: list[dict[str, str]] = []

    def _recusar(
        self, pergunta: str, ativo: str | None, motivo: str, score: float = 0.0
    ) -> Resposta:
        texto = f"{RECUSA} {ENCAMINHAMENTO}"
        self._lembrar(pergunta, texto)
        return Resposta(pergunta, texto, True, motivo, "baixa", ativo, score_topo=score)

    def _lembrar(self, pergunta: str, resposta: str) -> None:
        self.historico += [
            {"role": "user", "content": pergunta},
            {"role": "assistant", "content": resposta},
        ]
        del self.historico[:-6]

    def _consulta_de_busca(self, pergunta: str) -> str:
        """Perguntas curtas de continuação herdam a pergunta anterior na busca."""
        anteriores = [m["content"] for m in self.historico if m["role"] == "user"]
        curta = len(pergunta.split()) <= 6
        if anteriores and (curta or CONTINUACAO.match(pergunta)):
            return f"{anteriores[-1]} {pergunta}"
        return pergunta

    def _garantir_secoes(
        self, resultados: list[Resultado], secoes: Sequence[str]
    ) -> list[Resultado]:
        """Inclui no contexto a seção que sustenta cada verificação de faixa."""
        presentes = {r.trecho.id for r in resultados}
        faltantes = [
            Resultado(t, 0.0) for t in self.recuperador.trechos if t.id in set(secoes) - presentes
        ]
        if not faltantes:
            return resultados
        return resultados[: max(self.top_k - len(faltantes), 1)] + faltantes

    @staticmethod
    def _montar_pedido(
        pergunta: str,
        resultados: Sequence[Resultado],
        ativo: str | None,
        contexto: str | None,
        verificacoes: Sequence[str] = (),
    ) -> str:
        trechos = "\n\n".join(
            f"[F{i}] {r.trecho.caminho}\n{r.trecho.texto}"
            for i, r in enumerate(resultados, start=1)
        )
        faixas = (
            "VERIFICAÇÃO DE FAIXA (calculada pelo sistema):\n"
            + "\n".join(f"- {v}" for v in verificacoes)
            + "\n\n"
            if verificacoes
            else ""
        )
        cabecalho = f"ATIVO EM FOCO: {ativo or 'não informado'}\n\n"
        if not contexto:
            return (
                f"{cabecalho}"
                "ESTADO OPERACIONAL (telemetria e alertas):\nSem alertas informados.\n\n"
                f"TRECHOS DE DOCUMENTAÇÃO:\n{trechos}\n\n"
                f"{faixas}"
                f"PERGUNTA DO OPERADOR: {pergunta}"
            )
        # Com alertas, a documentação vem antes: no desenvolvimento, o modelo de 7B recusava
        # menos e deixava de atribuir ao ativo valores que não estavam nos alertas.
        return (
            f"{cabecalho}"
            f"TRECHOS DE DOCUMENTAÇÃO:\n{trechos}\n\n"
            f"ALERTAS RECENTES DO ATIVO (informação auxiliar):\n{contexto}\n"
            f"{REGRA_ALERTAS}\n\n"
            f"{faixas}"
            f"PERGUNTA DO OPERADOR: {pergunta}\n"
            "Responda à pergunta com base nos trechos e cite [F1], [F2]."
        )

    def perguntar(
        self, pergunta: str, ativo: str | None = None, contexto: str | None = None
    ) -> Resposta:
        """Responde a uma pergunta, ou recusa quando não há suporte documental."""
        citados = ativos_citados(pergunta) | ({ativo} if ativo else set())
        desconhecidos = citados - FROTA - BOMBAS
        if desconhecidos:
            return self._recusar(
                pergunta, ativo, f"ativo fora da base: {', '.join(sorted(desconhecidos))}"
            )
        if ativo is None and len(citados) == 1:
            ativo = next(iter(citados))

        resultados = self.recuperador.buscar(
            self._consulta_de_busca(pergunta),
            documentos_no_escopo(ativo),
            modo=self.modo,
            top_k=self.top_k,
        )
        score = resultados[0].score if resultados else 0.0
        verificacoes = verificar_faixas(pergunta, ativo)
        # Um valor medido reconhecido já ancora a pergunta numa seção documentada.
        if not resultados or (score < self.limiar_abstencao and not verificacoes):
            return self._recusar(pergunta, ativo, "relevância abaixo do limiar calibrado", score)

        resultados = self._garantir_secoes(resultados, [v.secao for v in verificacoes])
        pedido = self._montar_pedido(
            pergunta, resultados, ativo, contexto, [v.descricao for v in verificacoes]
        )
        mensagens = [
            {"role": "system", "content": INSTRUCOES},
            *self.historico,
            {"role": "user", "content": pedido},
        ]
        modelo = MODELO_LLM
        try:
            texto = self.gerador(mensagens)
        except LLMIndisponivel:
            modelo = "extrativo (LLM indisponível)"
            texto = f"{resultados[0].trecho.texto} [F1]"

        if RECUSA.lower().rstrip(".") in texto.lower():
            return self._recusar(pergunta, ativo, "modelo não encontrou suporte nos trechos", score)

        citacoes = {int(n) for n in re.findall(r"\[F(\d+)\]", texto)}
        invalidas = [f"F{n}" for n in sorted(citacoes) if not 1 <= n <= len(resultados)]
        # Os valores da pergunta são aceitos porque o modelo precisa repeti-los para
        # compará-los com as faixas. A checagem pega números inventados, não premissas falsas.
        fontes_texto = [r.trecho.texto_contextual for r in resultados]
        calculados = [v.descricao for v in verificacoes]
        soltos = numeros_sem_lastro(texto, [*fontes_texto, *calculados, contexto or "", pergunta])

        avisos: list[str] = []
        citados_docs = {
            resultados[n - 1].trecho.documento for n in citacoes if 1 <= n <= len(resultados)
        }
        if ativo in FROTA - {"MT-042"} and "motor_mt042_manual.md" in citados_docs:
            avisos.append(
                f"Parte da resposta vem do manual do MT-042. Não há manual específico do "
                f"{ativo}: confirme limites e procedimentos antes de agir."
            )
        if soltos:
            avisos.append("Há número sem lastro nos trechos: confira antes de agir.")
        if not citacoes:
            avisos.append("Resposta sem citação de fonte.")

        if soltos or invalidas or not citacoes:
            confianca = "baixa"
        elif score >= self.limiar_confianca_alta and not avisos:
            confianca = "alta"
        else:
            confianca = "média"

        self._lembrar(pergunta, texto)
        return Resposta(
            pergunta=pergunta,
            texto=texto,
            absteve=False,
            motivo="respondida",
            confianca=confianca,
            ativo=ativo,
            fontes=[
                {
                    "ref": f"F{i}",
                    "id": r.trecho.id,
                    "caminho": r.trecho.caminho,
                    "score": round(r.score, 4),
                    "citada": i in citacoes,
                    "texto": r.trecho.texto,
                }
                for i, r in enumerate(resultados, start=1)
            ],
            numeros_sem_lastro=soltos,
            citacoes_invalidas=invalidas,
            avisos=avisos,
            verificacoes=calculados,
            score_topo=score,
            modelo=modelo,
        )
