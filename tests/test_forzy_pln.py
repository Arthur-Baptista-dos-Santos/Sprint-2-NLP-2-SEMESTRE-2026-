"""Testes unitários sem rede, sem GPU e sem download de modelos."""

from __future__ import annotations

import pandas as pd
import pytest

from forzy_pln import DIR_LINHA_DE_BASE, alertas, base, faixas, metricas, sensores
from forzy_pln.assistente import (
    RECUSA,
    Assistente,
    LLMIndisponivel,
    numeros_sem_lastro,
)
from forzy_pln.classificacao import classificar_por_regras
from forzy_pln.recuperacao import Resultado, fusao_rrf, tokenizar_bm25


def _alerta(desvio: float, nivel: str = "moderado") -> dict[str, object]:
    return {
        "alert_id": "A010",
        "motor_id": "MT-011",
        "timestamp": "2026-08-19 09:55:00",
        "sensor": "isolamento",
        "valor_medido": 5.0 + desvio,
        "baseline": 5.0,
        "desvio": desvio,
        "unidade": "MΩ",
        "nivel": nivel,
    }


# --- alertas -----------------------------------------------------------------------------


def test_desvio_negativo_moderado_e_descrito_como_abaixo() -> None:
    """Regressão do alerta A010 da Sprint 3, que saía como 'acima do baseline'."""
    resumo = alertas.gerar_resumo(_alerta(-1.8))
    assert "-1.8MΩ abaixo do baseline" in resumo
    assert alertas.verificar_fidelidade(resumo, _alerta(-1.8)) == []


def test_verificador_reprova_o_texto_publicado_na_sprint3() -> None:
    publicado = pd.read_csv(DIR_LINHA_DE_BASE / "alerts_processed.csv")
    linha = publicado.set_index("alert_id").loc["A010"].to_dict()
    problemas = alertas.verificar_fidelidade(linha["resumo_gerado"], linha)
    assert any("sentido invertido" in p for p in problemas)


def test_todos_os_alertas_regenerados_sao_fieis() -> None:
    dados = pd.read_csv(DIR_LINHA_DE_BASE / "alerts_raw.csv")
    for _, linha in dados.iterrows():
        resumo = alertas.gerar_resumo(linha)
        assert alertas.verificar_fidelidade(resumo, linha) == [], resumo


def test_verificador_detecta_valor_divergente() -> None:
    adulterado = alertas.gerar_resumo(_alerta(-1.8)).replace("3.2MΩ", "4.9MΩ")
    assert "valor_medido ausente ou divergente" in alertas.verificar_fidelidade(
        adulterado, _alerta(-1.8)
    )


@pytest.mark.parametrize(("valor", "esperado"), [(18.0, "18"), (2.10, "2.1"), (0, "0")])
def test_formatacao_numerica_remove_zeros(valor: float, esperado: str) -> None:
    assert alertas.formatar_numero(valor) == esperado


# --- sensores ----------------------------------------------------------------------------


def _serie(velocidades: list[float], passo_s: int = 1) -> pd.DataFrame:
    n = len(velocidades)
    return pd.DataFrame(
        {
            "timestamp": [
                pd.Timestamp("2026-05-19 10:00:00") + pd.Timedelta(seconds=i * passo_s)
                for i in range(n)
            ],
            "v1": velocidades,
            "a1": [0.0] * n,
            "t1": [25] * n,
            "v2": [0.0] * n,
            "a2": [0.0] * n,
            "t2": [25] * n,
            "linha": range(4, 4 + n),
        }
    )


def test_histerese_mantem_o_alarme_ate_cair_dez_por_cento() -> None:
    episodios = sensores.detectar_episodios(_serie([0.5, 1.9, 1.7, 1.9, 1.5]))
    assert len(episodios) == 1
    assert (episodios[0].linha_inicio, episodios[0].linha_fim) == (5, 7)


def test_lacuna_longa_separa_episodios() -> None:
    episodios = sensores.detectar_episodios(_serie([2.0, 2.0], passo_s=120))
    assert len(episodios) == 2


def test_episodios_reais_apontam_para_a_linha_certa_do_csv() -> None:
    dados = sensores.carregar_iolink()
    episodios = sensores.detectar_episodios(dados)
    linhas = sensores.ARQUIVO_IOLINK.read_text(encoding="utf-8").splitlines()
    assert episodios
    for episodio in episodios:
        campos = linhas[episodio.linha_pico - 1].split(";")
        indice = 1 if episodio.ativo == "BBA-001" else 2
        deslocamento = 0 if episodio.grandeza == "velocidade_vibracao" else 2
        coluna = 3 + (indice - 1) * 3 + deslocamento
        assert float(campos[coluna]) == pytest.approx(episodio.pico)


def test_narrativa_do_episodio_traz_rastro() -> None:
    episodio = sensores.detectar_episodios(_serie([5.0]))[0]
    texto = sensores.narrar_episodio(episodio)
    assert "CRÍTICO" in texto and episodio.rastro in texto


# --- métricas ----------------------------------------------------------------------------


def test_tokenizador_padrao_do_rouge_quebra_palavras_acentuadas() -> None:
    from rouge_score.tokenizers import DefaultTokenizer

    assert DefaultTokenizer(False).tokenize("vibração") == ["vibra", "o"]
    assert metricas.TokenizadorPortugues().tokenize("vibração") == ["vibração"]


def test_metricas_de_ranking() -> None:
    recuperados = ["a", "b", "c"]
    assert metricas.hit_em_k(recuperados, ["b"], 1) == 0.0
    assert metricas.reciproco_do_rank(recuperados, ["b"]) == 0.5
    assert metricas.ndcg_em_k(recuperados, ["a"], 3) == 1.0


@pytest.mark.parametrize(
    ("resposta", "fatos", "esperado"),
    [
        ("O limite é 140 °C.", [["140"]], 1.0),
        ("Código 1400.", [["140"]], 0.0),
        ("Use 0,05 mm.", [["0.05"]], 1.0),
        ("Classe F, 155 graus.", [["classe f"], ["180"]], 0.5),
    ],
)
def test_cobertura_de_fatos(resposta: str, fatos: list[list[str]], esperado: float) -> None:
    assert metricas.cobertura_de_fatos(resposta, fatos) == esperado


def test_bootstrap_contem_a_estimativa_e_e_reprodutivel() -> None:
    primeiro = metricas.intervalo_bootstrap([1, 0, 1, 1])
    assert primeiro == metricas.intervalo_bootstrap([1, 0, 1, 1])
    assert primeiro[1] <= primeiro[0] <= primeiro[2]


def test_wilson_nao_colapsa_quando_tudo_acerta() -> None:
    baixo, alto = metricas.intervalo_wilson(22, 22)
    assert 0.84 < baixo < 0.86 and alto == pytest.approx(1.0)
    with pytest.raises(ValueError):
        metricas.intervalo_wilson(3, 2)


# --- base e recuperação ------------------------------------------------------------------


def test_chunking_gera_ids_estaveis_e_contexto_do_pai() -> None:
    trechos = {t.id: t for t in base.carregar_base()}
    filho = trechos["motor_mt042_manual.md#2.1"]
    assert "2. Sistema de Refrigeração" in filho.caminho
    assert "ficha_manutencao_geral.md#3.2" in trechos


def test_escopo_isola_bombas_dos_motores_da_frota() -> None:
    assert base.documentos_no_escopo("BBA-001") == {"guia_diagnostico_plataforma_ims.md"}
    assert "guia_diagnostico_plataforma_ims.md" not in base.documentos_no_escopo("MT-042")


def test_rrf_e_tokenizacao() -> None:
    assert fusao_rrf([[1, 2, 3], [2, 1, 3]])[:2] == [1, 2]
    assert tokenizar_bm25("Vibrações do mancal") == ["vibraco", "do", "mancal"]


def test_regra_da_sprint3_nunca_acerta_anomalia_em_alerta_critico() -> None:
    assert classificar_por_regras("isolamento", "critico", -4.6) == "manutenção corretiva"


# --- assistente --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("pergunta", "ativo", "esperado"),
    [
        ("Está a 1,6 mm/s. Em que faixa cai?", "MT-042", "MODERADO"),
        ("Vibração de 2.0 mm/s", "MT-042", "MODERADO"),
        ("Vibração de 2,1 mm/s", "MT-042", "CRÍTICO"),
        ("Medi 0,6 megaohm entre fase e carcaça", "MT-042", "NÃO reenergizar"),
        ("O enrolamento subiu 18 °C acima do baseline", "MT-042", "MODERADA"),
        ("Velocidade de 3,2 mm/s", "BBA-001", "ALERTA"),
        ("Temperatura de 42 °C", "BBA-002", "P1"),
    ],
)
def test_faixas_sao_calculadas_em_codigo(pergunta: str, ativo: str, esperado: str) -> None:
    verificacoes = faixas.verificar_faixas(pergunta, ativo)
    assert len(verificacoes) == 1 and esperado in verificacoes[0].descricao


def test_faixa_em_outro_motor_declara_que_o_limite_e_emprestado() -> None:
    verificacao = faixas.verificar_faixas("2,1 mm/s é crítico?", "MT-017")[0]
    assert "não há manual do MT-017" in verificacao.descricao


def test_faixas_ignoram_ativo_desconhecido_e_perguntas_sem_valor() -> None:
    assert faixas.verificar_faixas("5 mm/s", "MT-099") == []
    assert faixas.verificar_faixas("Como medir a vibração?", "MT-042") == []


@pytest.mark.parametrize(
    ("secao", "limites"),
    [
        ("motor_mt042_manual.md#5", ["1.0", "2.0 mm/s"]),
        ("motor_mt042_manual.md#4", ["5 MΩ", "1 MΩ"]),
        ("motor_mt042_manual.md#3", ["+10°C", "+20°C"]),
        ("guia_diagnostico_plataforma_ims.md#2", ["1,8", "4,5 mm/s"]),
        ("guia_diagnostico_plataforma_ims.md#3", ["35 °C", "42 °C"]),
    ],
)
def test_limites_do_codigo_continuam_nos_documentos(secao: str, limites: list[str]) -> None:
    texto = {t.id: t.texto for t in base.carregar_base()}[secao]
    assert all(limite in texto for limite in limites)


def _pedido_capturado(contexto: str | None) -> str:
    pedidos: list[str] = []

    def gerador(mensagens: list[dict[str, str]]) -> str:
        pedidos.append(mensagens[-1]["content"])
        return "Vibração [F1]."

    assistente = Assistente(_RecuperadorFalso(), 0.1, gerador=gerador)  # type: ignore[arg-type]
    assistente.perguntar("Como medir a vibração?", "MT-042", contexto)
    return pedidos[0]


def test_com_alertas_a_documentacao_vem_antes_e_ha_regra_de_uso() -> None:
    pedido = _pedido_capturado("- Alerta crítico de temperatura")
    assert pedido.index("TRECHOS DE DOCUMENTAÇÃO") < pedido.index("ALERTAS RECENTES")
    assert "Os alertas nunca são motivo para recusar." in pedido


def test_sem_alertas_o_formato_avaliado_e_preservado() -> None:
    pedido = _pedido_capturado(None)
    assert pedido.index("ESTADO OPERACIONAL") < pedido.index("TRECHOS DE DOCUMENTAÇÃO")
    assert "ALERTAS RECENTES" not in pedido


def test_pergunta_de_continuacao_herda_a_anterior_na_busca() -> None:
    assistente = _assistente("Resposta [F1].")
    assistente.perguntar("A temperatura do enrolamento subiu, o que devo fazer?", "MT-042")
    consulta = assistente._consulta_de_busca("E se continuar alto depois da limpeza?")
    assert consulta.startswith("A temperatura do enrolamento")


def test_secao_da_verificacao_entra_no_contexto() -> None:
    resposta = _assistente("Moderado [F1].").perguntar(
        "Isolamento de 0,6 megaohm: e agora?", "MT-042"
    )
    assert "motor_mt042_manual.md#4" in {f["id"] for f in resposta.fontes}


class _RecuperadorFalso:
    def __init__(self, score: float = 0.9) -> None:
        self.trechos = base.carregar_base()
        self.score = score

    def buscar(self, consulta: str, documentos: set[str], **_: object) -> list[Resultado]:
        alvo = next(t for t in self.trechos if t.id == "motor_mt042_manual.md#5")
        return [Resultado(alvo, self.score)]


def _assistente(texto: str, score: float = 0.9) -> Assistente:
    return Assistente(
        _RecuperadorFalso(score),  # type: ignore[arg-type]
        limiar_abstencao=0.1,
        gerador=lambda _: texto,
    )


def test_ativo_desconhecido_e_recusado_sem_chamar_o_llm() -> None:
    def proibido(_: object) -> str:
        raise AssertionError("o LLM não deveria ser chamado")

    assistente = Assistente(_RecuperadorFalso(), 0.1, gerador=proibido)  # type: ignore[arg-type]
    assert assistente.perguntar("Qual o baseline do MT-099?").absteve


def test_score_baixo_gera_abstencao() -> None:
    resposta = _assistente("qualquer", score=0.01).perguntar("Preço do motor?", "MT-042")
    assert resposta.absteve and RECUSA in resposta.texto


def test_numero_inventado_derruba_a_confianca() -> None:
    resposta = _assistente("O limite é 7,3 mm/s [F1].").perguntar("Limite?", "MT-042")
    assert resposta.numeros_sem_lastro == [7.3]
    assert resposta.confianca == "baixa"


def test_aviso_quando_manual_do_mt042_e_usado_em_outro_motor() -> None:
    resposta = _assistente("Acima de 2.0 mm/s é crítico [F1].").perguntar(
        "A vibração é crítica?", "MT-017"
    )
    assert any("MT-042" in aviso for aviso in resposta.avisos)


def test_citacao_inexistente_e_sinalizada() -> None:
    resposta = _assistente("Texto [F9].").perguntar("Vibração?", "MT-042")
    assert resposta.citacoes_invalidas == ["F9"]


def test_fallback_extrativo_quando_llm_indisponivel() -> None:
    def indisponivel(_: object) -> str:
        raise LLMIndisponivel("sem servidor")

    assistente = Assistente(_RecuperadorFalso(), 0.1, gerador=indisponivel)  # type: ignore[arg-type]
    resposta = assistente.perguntar("Vibração?", "MT-042")
    assert resposta.modelo.startswith("extrativo")


def test_memoria_curta_guarda_no_maximo_tres_turnos() -> None:
    assistente = _assistente("Resposta com vibração [F1].")
    for _ in range(5):
        assistente.perguntar("Como medir a vibração do motor nos mancais?", "MT-042")
    assert len(assistente.historico) == 6


def test_lastro_numerico_ignora_citacoes_ids_e_milhar() -> None:
    assert numeros_sem_lastro("1. MT-042 troca com 20.000 horas [F2]", ["20000 h"]) == []
