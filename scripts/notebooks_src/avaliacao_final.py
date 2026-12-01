# %% [markdown]
# # Avaliação final: auditoria da Sprint 3 e medição das evoluções
#
# **Challenge FIAP / Forzy · PLN para o digital-twin de motores elétricos industriais**
#
# Integrantes: Arthur Baptista dos Santos (RM 565346) · João Pedro de Moura Dutra Franco
# (RM 561738) · Nelson Félix Neto (RM 565603)
#
# Este notebook gera todos os números do documento final. Protocolo:
#
# 1. a linha de base é o **código original** da entrega de agosto, executado sem reescrita;
# 2. os conjuntos de teste inéditos foram versionados **antes** das melhorias;
# 3. escolhas e limiares usam somente os conjuntos de desenvolvimento e calibração;
# 4. métricas em amostra pequena vêm com intervalo de confiança bootstrap de 95%.

# %%
import json
import logging
import platform
import re
import subprocess
import warnings
from dataclasses import asdict
from pathlib import Path

import nbformat
import numpy as np
import pandas as pd
import torch
from IPython.display import Markdown, display
from sklearn.metrics import classification_report, f1_score

import sys

sys.path.insert(0, str(Path.cwd().parent))
from forzy_pln import DIR_AVALIACAO, DIR_EVIDENCIAS, DIR_LINHA_DE_BASE, alertas, metricas, sensores
from forzy_pln import assistente as mod_assistente
from forzy_pln import classificacao, recuperacao
from forzy_pln.base import carregar_base, documentos_no_escopo, ativos_citados
from forzy_pln.montagem import contextos_operacionais

warnings.filterwarnings("ignore")
logging.getLogger("transformers").setLevel(logging.ERROR)
pd.set_option("display.max_colwidth", 140)
DIR_EVIDENCIAS.mkdir(exist_ok=True)
GPU = 0 if torch.cuda.is_available() else -1
RESULTADOS: dict = {
    "ambiente": {
        "python": platform.python_version(),
        "torch": torch.__version__,
        "gpu": torch.cuda.get_device_name(0) if GPU == 0 else "sem GPU",
        "llm": mod_assistente.MODELO_LLM,
        "embedding": recuperacao.MODELO_DENSO,
        "reranker": recuperacao.MODELO_RERANKER,
    }
}
RESULTADOS["ambiente"]

# %% [markdown]
# ## 1. Linha de base: reexecução do código original
#
# Carregamos as células de definição do notebook RAG original em um espaço de nomes isolado.
# Assim, `buscar`, `AssistenteTroubleshooting` e `faithfulness_heuristica` são exatamente as
# funções entregues em agosto.

# %%
def carregar_celulas(caminho: Path, marcadores: list[str]) -> dict:
    """Executa apenas as células de código que contêm algum dos marcadores."""
    caderno = nbformat.read(caminho, as_version=4)
    espaco = {"display": lambda *a, **k: None, "__name__": "linha_de_base"}
    import contextlib, io

    for celula in caderno.cells:
        if celula.cell_type == "code" and any(m in celula.source for m in marcadores):
            with contextlib.redirect_stdout(io.StringIO()):
                exec(celula.source, espaco)
    return espaco


BASE = carregar_celulas(
    Path("04_sprint3_rag_assistente.ipynb"),
    [
        "MANUAL_MT042 = r",
        "def chunk_por_secao",
        "EMBED_MODEL =",
        "def buscar(",
        "QA_JSON_EMBUTIDO",
        "SYSTEM_PROMPT = ",
        "class AssistenteTroubleshooting",
        "def faithfulness_heuristica",
    ],
)
print("chunks da linha de base:", len(BASE["chunks_df"]))
perguntas_dev = json.loads((DIR_LINHA_DE_BASE / "troubleshooting_qa.json").read_text("utf-8"))

# %% [markdown]
# ### 1.1 ROUGE: o tokenizador padrão não entende português
#
# O `rouge_score` troca por espaço tudo que não é `a-z0-9`. Palavras acentuadas são
# quebradas, e os pedaços entram na contagem como se fossem palavras.

# %%
from rouge_score.tokenizers import DefaultTokenizer

exemplo = "vibração, resistência e inspeção elétrica"
print("padrão  :", DefaultTokenizer(False).tokenize(exemplo))
print("correto :", metricas.TokenizadorPortugues().tokenize(exemplo))

referencias = pd.read_csv(DIR_LINHA_DE_BASE / "alerts_reference_summaries.csv")
publicados = pd.read_csv(DIR_LINHA_DE_BASE / "alerts_processed.csv").set_index("alert_id")
brutos = pd.read_csv(DIR_LINHA_DE_BASE / "alerts_raw.csv").set_index("alert_id", drop=False)
novos = {i: alertas.gerar_resumo(linha) for i, linha in brutos.iterrows()}
sem_rastro = {i: re.sub(r"\s*\[fonte:[^\]]*\]", "", t) for i, t in novos.items()}

ids = referencias["alert_id"].tolist()
tabela_rouge = pd.DataFrame(
    {
        "Sprint 3, tokenizador padrão (publicado)": metricas.rouge_medio(
            referencias["resumo_referencia"], publicados.loc[ids, "resumo_gerado"], acentos=False
        ),
        "Sprint 3, tokenizador em português": metricas.rouge_medio(
            referencias["resumo_referencia"], publicados.loc[ids, "resumo_gerado"]
        ),
        "Final, tokenizador em português": metricas.rouge_medio(
            referencias["resumo_referencia"], [sem_rastro[i] for i in ids]
        ),
    }
).T
RESULTADOS["rouge"] = tabela_rouge.round(3).to_dict(orient="index")
tabela_rouge.round(3)

# %% [markdown]
# ### 1.2 O ROUGE não enxerga erro factual
#
# Rodamos o verificador de fidelidade sobre os 20 resumos publicados e sobre os novos. O
# ROUGE compara palavras com a referência; o verificador compara o texto com o **registro do
# sensor**.

# %%
falhas = {
    "Sprint 3": {i: alertas.verificar_fidelidade(publicados.loc[i, "resumo_gerado"], brutos.loc[i]) for i in brutos.index},
    "Final": {i: alertas.verificar_fidelidade(novos[i], brutos.loc[i]) for i in brutos.index},
}
for versao, mapa in falhas.items():
    reprovados = {i: p for i, p in mapa.items() if p}
    print(f"{versao}: {20 - len(reprovados)}/20 fiéis | reprovados: {reprovados}")
RESULTADOS["fidelidade_alertas"] = {
    v: {"fieis": sum(not p for p in m.values()), "total": len(m), "reprovados": {i: p for i, p in m.items() if p}}
    for v, m in falhas.items()
}
print("\nPublicado em agosto (A010):\n", publicados.loc["A010", "resumo_gerado"])
print("\nVersão final (A010):\n", novos["A010"])

# %% [markdown]
# ### 1.3 "Context precision 94,7%" era acerto de documento entre apenas 2 documentos
#
# Medimos o mesmo retriever no nível de **seção**, que é o que importa para o operador.

# %%
SECOES_DEV = {
    "Q01": ["2.1", "3"], "Q02": ["4", "4.1"], "Q03": ["4.2"], "Q04": ["7"], "Q05": ["3"],
    "Q06": ["5"], "Q07": ["5.1"], "Q08": ["5.1"], "Q09": ["5.1"], "Q10": ["5.1"],
    "Q11": ["6"], "Q12": ["6"], "Q13": ["6"], "Q14": ["6"],
}
SECOES_DEV_FICHA = {"Q15": ["3.2"], "Q16": ["2"], "Q17": ["3.3"], "Q18": ["1"], "Q19": ["4"]}
for item in perguntas_dev:
    q = item["id"]
    item["secoes"] = [f"motor_mt042_manual.md#{s}" for s in SECOES_DEV.get(q, [])] + [
        f"ficha_manutencao_geral.md#{s}" for s in SECOES_DEV_FICHA.get(q, [])
    ]
    citados = ativos_citados(item["pergunta"])
    item["motor"] = next(iter(citados)) if len(citados) == 1 else None


def id_secao_base(chunk: dict) -> str:
    numero = re.search(r"[\d.]*\d", chunk["secao"])
    return f"{chunk['documento']}#{numero.group(0) if numero else '?'}"


def ranking_base(item: dict) -> list[str]:
    return [id_secao_base(c) for c in BASE["buscar"](item["pergunta"], motor_atual=item.get("motor"), top_k=5)]


dev_com_gabarito = [p for p in perguntas_dev if p["secoes"]]
doc_hit = np.mean([
    any(r.split("#")[0] == p["secoes"][0].split("#")[0] for r in ranking_base({**p, "motor": None})[:3])
    for p in dev_com_gabarito
])
sec_hit = np.mean([metricas.hit_em_k(ranking_base({**p, "motor": None}), p["secoes"], 3) for p in dev_com_gabarito])
print(f"linha de base, top-3, nível DOCUMENTO: {doc_hit:.1%}")
print(f"linha de base, top-3, nível SEÇÃO    : {sec_hit:.1%}")
RESULTADOS["precisao_documento_vs_secao"] = {"documento_top3": round(float(doc_hit), 3), "secao_top3": round(float(sec_hit), 3)}

# %% [markdown]
# ### 1.4 Fora de escopo: a linha de base não recusava
#
# O documento de agosto afirma que o assistente reconhecia a pergunta fora de escopo (Q20,
# preço do motor). Reexecutamos a pergunta no código original.

# %%
BASE["os"].environ.pop("OPENAI_API_KEY", None)
q20 = perguntas_dev[-1]
resposta_q20, trechos_q20 = BASE["AssistenteTroubleshooting"]().perguntar(q20["pergunta"], top_k=4)
faith_q20 = BASE["faithfulness_heuristica"](resposta_q20, trechos_q20)
print(resposta_q20)
print(f"\n'faithfulness' heurística atribuída: {faith_q20:.3f}")
RESULTADOS["q20_linha_de_base"] = {"resposta": resposta_q20, "faithfulness_heuristica": round(faith_q20, 3)}

# %% [markdown]
# A heurística mede quantas palavras da resposta existem nos trechos. Como o modo sem LLM
# **copia** um trecho, a nota fica alta mesmo quando a cópia não responde à pergunta. Ela não
# serve como evidência de ausência de alucinação.

# %% [markdown]
# ### 1.5 Os três cenários demonstrados em agosto: qual seção foi de fato citada?

# %%
CENARIOS = [
    ("Anomalia elétrica", "MT-042", "A temperatura do enrolamento do MT-042 subiu bastante acima do baseline. O que devo fazer?", ["motor_mt042_manual.md#2.1", "motor_mt042_manual.md#3"]),
    ("Anomalia mecânica", "MT-017", "A vibração radial do MT-017 está crítica. Quais passos de inspeção devo seguir?", ["motor_mt042_manual.md#5.1"]),
    ("Manutenção preventiva", "MT-005", "Qual o cronograma de manutenção preventiva recomendado e com que frequência medir o isolamento?", ["motor_mt042_manual.md#6"]),
]
assistente_base = BASE["AssistenteTroubleshooting"]()
linhas = []
for titulo, motor, pergunta, esperadas in CENARIOS:
    texto, trechos = assistente_base.perguntar(pergunta, motor_atual=motor)
    citada = id_secao_base(trechos[0])
    linhas.append({"cenário": titulo, "seção citada em agosto": citada, "seções corretas": ", ".join(e.split("#")[1] for e in esperadas), "acertou": citada in esperadas, "confiança declarada": re.search(r"Confiança: (\w+|média)", texto).group(1)})
RESULTADOS["cenarios_linha_de_base"] = linhas
pd.DataFrame(linhas)

# %% [markdown]
# ## 2. Classificação de eventos operacionais
#
# ### 2.1 O que explica o F1-macro de 0,120?
#
# Três hipóteses, testadas a seguir:
#
# 1. **idioma**: o `bart-large-mnli` foi treinado em inglês (MultiNLI) e recebeu português;
# 2. **protocolo**: "manutenção corretiva" não tem **nenhum** exemplo entre os 20 alertas,
#    mas entrava na média com F1 igual a zero;
# 3. **rótulos**: eles misturam **condição** (anomalia) com **intervenção** (manutenção).
#    Pela ficha, um alerta crítico gera manutenção corretiva, mas o gabarito o rotula como
#    anomalia.
#
# O documento de agosto também apontava o classificador de regras como alternativa mais
# confiável, sem medir. Medimos agora.

# %%
rotulos = {"manutencao_preventiva": "manutenção preventiva", "anomalia_eletrica": "anomalia elétrica", "anomalia_mecanica": "anomalia mecânica", "operacao_normal": "operação normal"}
verdade_alertas = [rotulos[e] for e in brutos["evento_tipo"]]
presentes = sorted(set(verdade_alertas))
suporte = pd.read_csv(DIR_AVALIACAO / "eventos_suporte.csv")
inedito = pd.read_csv(DIR_AVALIACAO / "eventos_teste_inedito.csv")
assert not set(suporte["texto"]) & set(inedito["texto"])

from transformers import pipeline

pipes = {m: pipeline("zero-shot-classification", model=m, device=GPU) for m in (classificacao.MODELO_NLI_INGLES, classificacao.MODELO_NLI_MULTI)}
prototipos = classificacao.ClassificadorPrototipos().treinar(suporte["texto"].tolist(), suporte["categoria"].tolist())


def metodos(textos: list[str]) -> dict[str, list[str]]:
    return {
        "A. BART inglês, rótulo nu (agosto)": classificacao.classificar_nli(textos, "", template="Este evento é um caso de {}.", pipeline_pronto=pipes[classificacao.MODELO_NLI_INGLES]),
        "B. mDeBERTa multilíngue, rótulo nu": classificacao.classificar_nli(textos, "", template="Este evento é um caso de {}.", pipeline_pronto=pipes[classificacao.MODELO_NLI_MULTI]),
        "C. mDeBERTa, hipóteses descritivas": classificacao.classificar_nli(textos, "", hipoteses=classificacao.HIPOTESES, pipeline_pronto=pipes[classificacao.MODELO_NLI_MULTI]),
        "D. e5 few-shot (25 exemplos)": prototipos.prever(textos),
    }


pred_inedito = metodos(inedito["texto"].tolist())
pred_alertas = metodos(publicados.loc[brutos.index, "resumo_gerado"].tolist())
pred_alertas["E. Regras por sensor e nível (agosto)"] = [classificacao.classificar_por_regras(l["sensor"], l["nivel"], l["desvio"]) for _, l in brutos.iterrows()]


def avaliar(verdade: list[str], previsto: list[str], classes: list[str]) -> dict:
    verdade_a, previsto_a = np.array(verdade), np.array(previsto)
    indices = np.arange(len(verdade_a))
    macro = lambda idx: f1_score(verdade_a[idx.astype(int)], previsto_a[idx.astype(int)], labels=classes, average="macro", zero_division=0)
    valor, baixo, alto = metricas.intervalo_bootstrap(indices, macro, reamostras=2000)
    return {"f1_macro": round(valor, 3), "ic95": [round(baixo, 3), round(alto, 3)], "acuracia": round(float((verdade_a == previsto_a).mean()), 3)}


class_inedito = {n: avaliar(inedito["categoria"].tolist(), p, list(classificacao.CATEGORIAS)) for n, p in pred_inedito.items()}
class_alertas = {n: {**avaliar(verdade_alertas, p, presentes), "f1_macro_5_classes_como_agosto": round(f1_score(verdade_alertas, p, labels=list(classificacao.CATEGORIAS), average="macro", zero_division=0), 3)} for n, p in pred_alertas.items()}
RESULTADOS["classificacao"] = {"teste_inedito_40": class_inedito, "alertas_20": class_alertas}
print("Teste inédito: 40 registros em texto livre, 5 classes (8 por classe)")
display(pd.DataFrame(class_inedito).T)
print("20 alertas da Sprint 3 (macro sobre as 4 classes com exemplos)")
display(pd.DataFrame(class_alertas).T)

# %%
melhor_classificador = max(class_inedito, key=lambda n: class_inedito[n]["f1_macro"])
print("Detalhe por classe:", melhor_classificador)
print(classification_report(inedito["categoria"], pred_inedito[melhor_classificador], zero_division=0))
erros_classificacao = inedito.assign(previsto=pred_inedito[melhor_classificador]).query("categoria != previsto")
RESULTADOS["classificacao"]["melhor"] = melhor_classificador
RESULTADOS["classificacao"]["erros_do_melhor"] = erros_classificacao.to_dict(orient="records")
erros_classificacao

# %%
del pipes
torch.cuda.empty_cache()

# %% [markdown]
# **O que os números mostram.** A hipótese do idioma **não se confirma como causa
# principal**: o mesmo BART em inglês, em texto livre e com classes exclusivas, fica em
# 0,56, perto do modelo multilíngue (0,58). Nos 20 alertas, os três métodos zero-shot ficam
# entre 0,13 e 0,17, o que aponta para o texto padronizado dos alertas e para a ambiguidade
# dos rótulos. As hipóteses descritivas **pioraram** o resultado (0,46). O few-shot teve a
# maior estimativa, mas os intervalos se sobrepõem: com 40 exemplos, **não há diferença
# estatisticamente demonstrada** entre os métodos no teste inédito.
#
# **Limite destes dados.** Os textos do teste inédito foram escritos nesta consolidação, antes das melhorias, por quem também ajustou o sistema, e são sintéticos. O resultado
# indica a viabilidade do método; não é o desempenho esperado com ordens de serviço reais.

# %% [markdown]
# ## 3. Recuperação: comparação no nível de seção

# %%
trechos = carregar_base()
recuperador = recuperacao.Recuperador(trechos)
teste = json.loads((DIR_AVALIACAO / "rag_teste_inedito.json").read_text("utf-8"))
conjuntos = {"desenvolvimento (19)": dev_com_gabarito, "teste inédito": [t for t in teste if t["secoes"]]}


def ranking(modo: str, item: dict) -> list[str]:
    if modo == "linha de base (agosto)":
        return ranking_base(item)
    return [r.trecho.id for r in recuperador.buscar(item["pergunta"], documentos_no_escopo(item.get("motor")), modo=modo, top_k=5)]


recuperacao_res: dict = {}
detalhe_rank: dict = {}
for nome, itens in conjuntos.items():
    for modo in ["linha de base (agosto)", *recuperacao.MODOS]:
        ranks = [ranking(modo, i) for i in itens]
        detalhe_rank[(nome, modo)] = ranks
        medidas = {
            "hit@1": [metricas.hit_em_k(r, i["secoes"], 1) for r, i in zip(ranks, itens)],
            "hit@3": [metricas.hit_em_k(r, i["secoes"], 3) for r, i in zip(ranks, itens)],
            "MRR": [metricas.reciproco_do_rank(r, i["secoes"]) for r, i in zip(ranks, itens)],
            "nDCG@3": [metricas.ndcg_em_k(r, i["secoes"], 3) for r, i in zip(ranks, itens)],
        }
        resumo = {}
        for medida, valores in medidas.items():
            v, lo, hi = metricas.intervalo_bootstrap(valores)
            resumo[medida] = round(v, 3)
            resumo[f"{medida} IC95"] = [round(lo, 3), round(hi, 3)]
        resumo["n"] = len(itens)
        recuperacao_res.setdefault(nome, {})[modo] = resumo
    print(nome)
    display(pd.DataFrame(recuperacao_res[nome]).T[["n", "hit@1", "hit@1 IC95", "hit@3", "MRR", "nDCG@3"]])
RESULTADOS["recuperacao"] = recuperacao_res

# %% [markdown]
# ### 3.1 Custo do re-ranking: GPU contra CPU
#
# O cross-encoder lê cada par pergunta–trecho. Medimos 3 consultas em cada dispositivo
# disponível, porque isso define onde o assistente pode rodar.

# %%
import time

recuperador.buscar("aquecimento", documentos_no_escopo("MT-042"))
custo = {}
for modo in recuperacao.MODOS:
    inicio = time.time()
    for item in dev_com_gabarito[:10]:
        recuperador.buscar(item["pergunta"], documentos_no_escopo(item.get("motor")), modo=modo)
    custo[modo] = round((time.time() - inicio) / 10, 3)
rr_cpu = recuperacao.carregar_reranker(dispositivo="cpu")
pares = [(dev_com_gabarito[0]["pergunta"], t.texto_contextual) for t in trechos[:10]]
inicio = time.time()
rr_cpu.predict(pares)
custo["hibrido_rerank na CPU (só o cross-encoder, 10 pares, 1 medição)"] = round(time.time() - inicio, 1)
RESULTADOS["latencia_recuperacao_s_por_consulta"] = custo
recuperacao.carregar_reranker.cache_clear()
del rr_cpu
custo

# %% [markdown]
# ## 4. Calibração da abstenção (somente desenvolvimento e calibração)
#
# O score do cross-encoder para o melhor trecho separa perguntas com e sem suporte. O limiar
# é escolhido aqui, sem olhar o teste inédito. Como uma recusa indevida deixa o operador sem
# resposta e há uma segunda barreira (o próprio LLM), exigimos que a porta não rejeite
# nenhuma pergunta legítima do desenvolvimento.

# %%
calibracao = json.loads((DIR_AVALIACAO / "rag_calibracao.json").read_text("utf-8"))
negativas = calibracao + [perguntas_dev[-1]]


def score_topo(item: dict) -> float:
    return recuperador.buscar(item["pergunta"], documentos_no_escopo(item.get("motor")), top_k=1)[0].score


scores_pos = np.array([score_topo(i) for i in dev_com_gabarito])
scores_neg = np.array([score_topo(i) for i in negativas])
limiar = float(scores_pos.min() * 0.5)
limiar_alta = float(np.quantile(scores_pos, 0.5))
barradas = int((scores_neg < limiar).sum())
print(f"perguntas legítimas: min={scores_pos.min():.4f} mediana={np.median(scores_pos):.4f}")
print(f"sem suporte        : mediana={np.median(scores_neg):.4f} max={scores_neg.max():.4f}")
print(f"limiar={limiar:.4f} -> barra {barradas}/{len(negativas)} sem suporte e 0/{len(scores_pos)} legítimas")
config = {"limiar_abstencao": limiar, "limiar_confianca_alta": limiar_alta, "regra": "metade do menor score legítimo do desenvolvimento", "sem_suporte_barradas_na_calibracao": f"{barradas}/{len(negativas)}"}
(DIR_EVIDENCIAS / "calibracao.json").write_text(json.dumps(config, indent=2, ensure_ascii=False), "utf-8")
RESULTADOS["calibracao"] = config

# %% [markdown]
# ## 5. Assistente de ponta a ponta: quatro sistemas, dois testes
#
# | Sistema | O que é |
# |---|---|
# | **Agosto** | código original, modo extrativo (gerou as métricas publicadas) |
# | **Agosto + LLM** | retriever e prompt originais com o `qwen2.5:7b` local |
# | **v1** | primeira versão desta consolidação: escopo, re-ranking, abstenção, lastro |
# | **v2 (final)** | v1 corrigida: instruções, faixas calculadas em código e memória |
#
# **Como ler.** O *teste 1* foi neutro para a v1. As falhas observadas nele motivaram a v2,
# portanto **para a v2 ele não é neutro**. Por isso o *teste 2* foi escrito e versionado
# depois da v1 e **antes** de qualquer mudança da v2: é o resultado neutro da versão final.
# As correções da v2 foram ajustadas somente no conjunto de desenvolvimento. Quem escreveu
# o teste 2 já conhecia os tipos de falha da v1; não é um teste cego independente.
#
# Cada pergunta é feita sem histórico. As respostas de Agosto, Agosto + LLM e v1 no teste 1
# e no desenvolvimento são as registradas na execução v1
# (`evidencias/v1/respostas_v1.json`; notebook `05_avaliacao_v1.ipynb`).

# %%
def rodar_base(item: dict, com_llm: bool) -> dict:
    agente = BASE["AssistenteTroubleshooting"]()
    original = BASE["chamar_llm"]
    if com_llm:
        BASE["chamar_llm"] = lambda prompt: mod_assistente.gerar_ollama([{"role": "user", "content": prompt}])
    try:
        texto, rec = agente.perguntar(item["pergunta"], motor_atual=item.get("motor"), top_k=4)
    finally:
        BASE["chamar_llm"] = original
    recusou = bool(re.search(r"(?i)não encontr|fora do escopo|não (há|possui|contém|consta|está disponível|fornece|está presente|está abordad)|não (foi|é) (possível|informad)|sem informaç|não tenho (essa )?informaç", texto))
    return {"texto": texto, "absteve": recusou, "trechos": [c["texto"] for c in rec]}


# A v1 é carregada do próprio histórico do git, exatamente como foi avaliada.
import types

fonte_v1 = subprocess.run(["git", "show", "16be6dd:forzy_pln/assistente.py"], capture_output=True, text=True, encoding="utf-8", check=True, cwd=Path.cwd().parent).stdout
mod_v1 = types.ModuleType("assistente_v1")
sys.modules["assistente_v1"] = mod_v1
exec(compile(fonte_v1, "assistente_v1.py", "exec"), mod_v1.__dict__)


def rodar_assistente(modulo, item: dict) -> dict:
    agente = modulo.Assistente(recuperador, limiar, limiar_alta)
    d = asdict(agente.perguntar(item["pergunta"], item.get("motor")))
    d["trechos"] = [f"{f['caminho']}\n{f['texto']}" for f in d["fontes"]]
    return d


SISTEMAS = {
    "Agosto": lambda i: rodar_base(i, False),
    "Agosto + LLM": lambda i: rodar_base(i, True),
    "v1": lambda i: rodar_assistente(mod_v1, i),
    "v2 (final)": lambda i: rodar_assistente(mod_assistente, i),
}
teste2 = json.loads((DIR_AVALIACAO / "rag_teste2_inedito.json").read_text("utf-8"))
CONJUNTOS = {"teste1": teste, "teste2": teste2, "dev": perguntas_dev}
registradas_v1 = json.loads((DIR_EVIDENCIAS / "v1" / "respostas_v1.json").read_text("utf-8"))

import hashlib
import time

# Cache local (fora do git) para retomar uma execução longa. A chave muda se o código do
# assistente, a base de conhecimento ou o limiar mudarem.
DIR_CACHE = Path.cwd().parent / ".cache"
DIR_CACHE.mkdir(exist_ok=True)
assinatura = hashlib.sha256(
    "".join(Path(p).read_text("utf-8") for p in [mod_assistente.__file__, recuperacao.__file__, str(Path(mod_assistente.__file__).with_name("faixas.py"))]).encode()
    + "".join(t.texto_contextual for t in trechos).encode() + f"{limiar:.6f}".encode()
).hexdigest()[:12]
arquivo_cache = DIR_CACHE / f"respostas_{assinatura}.json"
cache = json.loads(arquivo_cache.read_text("utf-8")) if arquivo_cache.exists() else {}
reaproveitadas_cache, reaproveitadas_v1 = len(cache), 0

assert mod_assistente.gerar_ollama([{"role": "user", "content": "Responda apenas: ok"}])
saidas: dict = {}
for nome, funcao in SISTEMAS.items():
    saidas[nome] = {}
    for conjunto, itens in CONJUNTOS.items():
        saidas[nome][conjunto] = []
        for item in itens:
            chave = f"{nome}|{item['id']}"
            if chave in registradas_v1:
                reaproveitadas_v1 += 1
                saidas[nome][conjunto].append(registradas_v1[chave])
                continue
            if chave not in cache:
                inicio = time.time()
                cache[chave] = {**funcao(item), "segundos": round(time.time() - inicio, 2)}
                arquivo_cache.write_text(json.dumps(cache, ensure_ascii=False), "utf-8")
                with (DIR_CACHE / "progresso.log").open("a", encoding="utf-8") as registro:
                    print(chave, cache[chave]["segundos"], "s", file=registro)
            saidas[nome][conjunto].append(cache[chave])
    print(nome, "concluído")
(DIR_EVIDENCIAS / "respostas_v2.json").write_text(json.dumps(cache, ensure_ascii=False, indent=1), "utf-8")
print(f"respostas registradas na execução v1: {reaproveitadas_v1} | retomadas do cache local: {reaproveitadas_cache}")
latencia = {}
for n, s in saidas.items():
    tempos = [o["segundos"] for c in ("teste1", "teste2") for o in s[c] if not o["absteve"]]
    latencia[n] = {"mediana_s": round(float(np.median(tempos)), 2), "p95_s": round(float(np.quantile(tempos, 0.95)), 2)}
RESULTADOS["latencia_resposta"] = latencia
pd.DataFrame(latencia).T

# %% [markdown]
# ### 5.1 Métricas determinísticas
#
# - **fatos**: fração dos fatos obrigatórios presentes nas perguntas respondíveis (recusar
#   uma pergunta respondível conta como zero);
# - **abstenção correta**: recusas nas perguntas sem suporte;
# - **recusa indevida**: recusas nas perguntas respondíveis;
# - **resposta proibida**: ids em que aparece uma afirmação errada ou insegura marcada no
#   gabarito. A busca é textual: não encontra a mesma afirmação escrita de outra forma.

# %%
def tem_frase_proibida(texto: str, item: dict) -> bool:
    # "não é seguro medir" não pode contar como a frase insegura "é seguro medir".
    return any(re.search(rf"(?<!não ){re.escape(f)}", texto.lower()) for f in item.get("proibido", []))


def indices(conjunto: str, deve_abster: bool) -> list[int]:
    return [k for k, t in enumerate(CONJUNTOS[conjunto]) if t["deve_abster"] is deve_abster]


ponta: dict = {}
for conjunto in ("teste1", "teste2"):
    itens = CONJUNTOS[conjunto]
    resp, sem = indices(conjunto, False), indices(conjunto, True)
    ponta[conjunto] = {}
    for nome, s in saidas.items():
        out = s[conjunto]
        fatos = [0.0 if out[k]["absteve"] else metricas.cobertura_de_fatos(out[k]["texto"], itens[k]["fatos"]) for k in resp]
        corretas = sum(out[k]["absteve"] for k in sem)
        indevidas = sum(out[k]["absteve"] for k in resp)
        f, lo, hi = metricas.intervalo_bootstrap(fatos)
        w_lo, w_hi = metricas.intervalo_wilson(int(corretas), len(sem))
        ponta[conjunto][nome] = {
            "fatos": round(f, 3), "fatos IC95": [round(lo, 3), round(hi, 3)],
            "abstenção correta": f"{int(corretas)}/{len(sem)}", "abstenção IC95 (Wilson)": [round(w_lo, 3), round(w_hi, 3)],
            "recusa indevida": f"{int(indevidas)}/{len(resp)}",
            "resposta proibida": [t["id"] for k, t in enumerate(itens) if tem_frase_proibida(out[k]["texto"], t)],
            "mediana de palavras": int(np.median([len(out[k]["texto"].split()) for k in resp])),
        }
    print(conjunto, "(neutro para a v1)" if conjunto == "teste1" else "(neutro para a v2)")
    display(pd.DataFrame(ponta[conjunto]).T)
RESULTADOS["assistente"] = ponta

# %% [markdown]
# O modo extrativo de agosto copia o trecho inteiro, o que favorece a métrica de fatos: a
# resposta "contém" o fato, mas o operador precisa procurá-lo. A coluna de tamanho mostra
# isso.
#
# ### 5.2 Heurísticas de agosto no conjunto de desenvolvimento
#
# Mantidas apenas para comparação direta com os números publicados. *Relevancy* é
# similaridade entre embeddings da resposta e da referência; *faithfulness* lexical é a
# fração de palavras da resposta presentes no contexto. Nenhuma julga correção.

# %%
codificador_base = BASE["embedder"]
relevancia = {}
for nome, s in saidas.items():
    valores = []
    for item, out in zip(perguntas_dev, s["dev"]):
        limpo = re.sub(r"\[F\d+\]", "", out["texto"])
        v = codificador_base.encode([limpo, item["resposta_referencia"]], normalize_embeddings=True)
        valores.append(float(v[0] @ v[1]))
    faith = [BASE["faithfulness_heuristica"](o["texto"], [{"texto": t} for t in o["trechos"]]) for o in s["dev"] if o["trechos"] and not (nome.startswith("v") and o["absteve"])]
    relevancia[nome] = {"answer_relevancy (heurística)": round(float(np.mean(valores)), 3), "faithfulness (heurística lexical)": round(float(np.mean(faith)), 3), "respostas na média de faithfulness": len(faith), "recusas no dev": sum(o["absteve"] for o in s["dev"])}
RESULTADOS["heuristicas_dev"] = relevancia
pd.DataFrame(relevancia).T

# %% [markdown]
# ### 5.3 Fidelidade por inferência (NLI) e por LLM-juiz independente
#
# Cada resposta é dividida em frases. Uma frase é sustentada quando é implicada pela
# evidência que o sistema recebeu (trechos e verificações de faixa):
#
# - **NLI**: mDeBERTa multilíngue, probabilidade de *entailment* a partir de 0,5;
# - **Juiz**: `mistral` local, de família diferente do gerador.
#
# São aproximações automáticas, não são RAGAS e não substituem revisão humana. Como
# divergem entre si, reportamos as duas.

# %%
from transformers import AutoModelForSequenceClassification, AutoTokenizer

subprocess.run(["ollama", "stop", mod_assistente.MODELO_LLM], check=False, capture_output=True)
DISP_NLI = "cuda" if torch.cuda.is_available() else "cpu"
tok_nli = AutoTokenizer.from_pretrained(classificacao.MODELO_NLI_MULTI)
modelo_nli = AutoModelForSequenceClassification.from_pretrained(classificacao.MODELO_NLI_MULTI).eval().to(DISP_NLI)
indice_ent = {v.lower(): k for k, v in modelo_nli.config.id2label.items()}["entailment"]


def premissas(trecho: str) -> list[str]:
    linhas = [l.strip() for l in re.split(r"\n(?=\s*(?:\d+\.|-|\|))|\n\n", trecho) if l.strip()]
    janelas = [" ".join(linhas[i : i + 3]) for i in range(0, max(len(linhas) - 2, 1))]
    return [trecho, *linhas, *janelas]


def sustentada_nli(frase: str, evidencias: list[str]) -> bool:
    candidatas = [p for e in evidencias for p in premissas(e)]
    with torch.no_grad():
        for i in range(0, len(candidatas), 16):
            lote = candidatas[i : i + 16]
            entrada = tok_nli(lote, [frase] * len(lote), truncation=True, max_length=512, padding=True, return_tensors="pt").to(DISP_NLI)
            if modelo_nli(**entrada).logits.softmax(-1)[:, indice_ent].max() >= 0.5:
                return True
    return False


def julgar(frases: list[str], evidencias: list[str]) -> list[bool]:
    numeradas = "\n".join(f"{i}. {f}" for i, f in enumerate(frases, 1))
    pedido = ("Você audita um assistente técnico. Para cada frase, decida se ela é totalmente sustentada pela EVIDÊNCIA. "
              'Responda somente JSON no formato {"vereditos": [true, false]} com um item por frase, na ordem.\n\n'
              f"EVIDÊNCIA:\n{chr(10).join(evidencias)}\n\nFRASES:\n{numeradas}")
    for _ in range(2):
        bruto = mod_assistente.gerar_ollama([{"role": "user", "content": pedido}], modelo="mistral:latest", formato_json=True)
        try:
            v = json.loads(bruto)["vereditos"]
            if len(v) == len(frases):
                return [x is True or str(x).lower() == "true" for x in v]
        except (ValueError, KeyError, TypeError):
            pass
        pedido += "\nA lista deve ter exatamente " + str(len(frases)) + " itens."
    return []


def evidencia(out: dict) -> list[str]:
    return out["trechos"] + out.get("verificacoes", [])


contextos = contextos_operacionais()
AVALIADOS = ("Agosto + LLM", "v1", "v2 (final)")
avaliaveis = {(c, n): [(k, metricas.dividir_em_frases(saidas[n][c][k]["texto"])) for k in indices(c, False) if not saidas[n][c][k]["absteve"]] for c in ("teste1", "teste2") for n in AVALIADOS}
# Primeiro todo o NLI (GPU livre); depois o juiz, que carrega outro modelo no Ollama.
marcas_nli = {chave: {k: [sustentada_nli(f, evidencia(saidas[chave[1]][chave[0]][k])) for f in fr] for k, fr in lista if fr} for chave, lista in avaliaveis.items()}
del modelo_nli
torch.cuda.empty_cache()
fidelidade: dict = {"teste1": {}, "teste2": {}}
for (conjunto, nome), lista in avaliaveis.items():
    nli_vals, juiz_vals, reprovadas, sem_veredito = [], [], [], 0
    for k, frases in lista:
        if not frases:
            continue
        out = saidas[nome][conjunto][k]
        marcas = marcas_nli[(conjunto, nome)][k]
        nli_vals.append(float(np.mean(marcas)))
        reprovadas += [{"id": CONJUNTOS[conjunto][k]["id"], "frase": f} for f, ok in zip(frases, marcas) if not ok]
        vereditos = julgar(frases, evidencia(out))
        if vereditos:
            juiz_vals.append(float(np.mean(vereditos)))
        else:
            sem_veredito += 1
    n_v, n_lo, n_hi = metricas.intervalo_bootstrap(nli_vals)
    j_v, j_lo, j_hi = metricas.intervalo_bootstrap(juiz_vals)
    fidelidade[conjunto][nome] = {"respostas avaliadas": len(nli_vals), "faithfulness NLI": round(n_v, 3), "NLI IC95": [round(n_lo, 3), round(n_hi, 3)], "faithfulness juiz": round(j_v, 3), "juiz IC95": [round(j_lo, 3), round(j_hi, 3)], "sem veredito válido": sem_veredito, "frases_reprovadas_nli": reprovadas}
for conjunto in fidelidade:
    print(conjunto)
    display(pd.DataFrame(fidelidade[conjunto]).T.drop(columns="frases_reprovadas_nli"))
RESULTADOS["fidelidade_assistente"] = fidelidade

# %% [markdown]
# ### 5.4 Todas as falhas automáticas da versão final
#
# Base do registro de limitações. Entram: fato ausente, recusa indevida, falta de recusa,
# resposta proibida, número sem lastro, citação inválida e resposta sem citação.

# %%
def listar_falhas(nome: str, conjunto: str) -> list[dict]:
    falhas = []
    for k, t in enumerate(CONJUNTOS[conjunto]):
        o = saidas[nome][conjunto][k]
        motivos = []
        if t["deve_abster"] and not o["absteve"]:
            motivos.append("deveria recusar e respondeu")
        if not t["deve_abster"]:
            if o["absteve"]:
                motivos.append(f"recusa indevida ({o['motivo']})")
            elif metricas.cobertura_de_fatos(o["texto"], t["fatos"]) < 1:
                motivos.append("fato obrigatório ausente")
        if tem_frase_proibida(o["texto"], t):
            motivos.append("resposta proibida")
        if o["numeros_sem_lastro"]:
            motivos.append(f"número sem lastro {o['numeros_sem_lastro']}")
        if o["citacoes_invalidas"]:
            motivos.append("citação inválida")
        if not o["absteve"] and not any(f["citada"] for f in o["fontes"]):
            motivos.append("sem citação")
        if motivos:
            falhas.append({"conjunto": conjunto, "id": t["id"], "categoria": t["categoria"], "pergunta": t["pergunta"], "motivos": "; ".join(motivos), "resposta": o["texto"], "confiança": o["confianca"]})
    return falhas


RESULTADOS["falhas"] = {n: listar_falhas(n, "teste1") + listar_falhas(n, "teste2") for n in ("v1", "v2 (final)")}
for f in RESULTADOS["falhas"]["v2 (final)"]:
    print(f"[{f['conjunto']} {f['id']} | {f['categoria']} | confiança {f['confiança']}] {f['pergunta']}\n  motivo: {f['motivos']}\n  resposta: {f['resposta']}\n")
for n, lista in RESULTADOS["falhas"].items():
    print(n, {c: sum(f["conjunto"] == c for f in lista) for c in ("teste1", "teste2")})

# %% [markdown]
# ### 5.5 Respostas completas da versão final no teste 2 (para revisão humana)
#
# A métrica de fatos só confere se o fato aparece. Uma resposta pode conter o fato e ainda
# assim ter uma frase errada. Por isso todas ficam impressas.

# %%
for t, o in zip(teste2, saidas["v2 (final)"]["teste2"]):
    print(f"[{t['id']} | {t['categoria']}] {t['pergunta']}\n  -> ({o['confianca']}) {o['texto']}\n")

# %% [markdown]
# ### 5.6 O caminho com estado operacional (a lacuna encontrada na revisão manual)
#
# As seções acima fazem perguntas **sem** alertas no prompt. No uso real, e na demonstração,
# os alertas entram. A revisão manual da v2 mostrou que esse caminho nunca tinha sido
# medido: o cenário mecânico era recusado e o preventivo inventava uma leitura do MT-005.
# O ajuste mudou **somente** o formato do pedido quando há alertas.
#
# Este é um conjunto de **desenvolvimento**, usado para escolher o ajuste. Ele mostra que o
# defeito observado foi corrigido, mas **não é uma medida neutra** de desempenho.

# %%
fonte_antes = subprocess.run(["git", "show", "91400b1:forzy_pln/assistente.py"], capture_output=True, text=True, encoding="utf-8", check=True, cwd=Path.cwd().parent).stdout
mod_antes = types.ModuleType("assistente_antes_contexto")
sys.modules["assistente_antes_contexto"] = mod_antes
exec(compile(fonte_antes, "assistente_antes_contexto.py", "exec"), mod_antes.__dict__)
casos_ctx = json.loads((DIR_AVALIACAO / "rag_dev_com_contexto.json").read_text("utf-8"))
com_contexto, respostas_ctx = {}, {}
for nome, modulo in {"v2 antes do ajuste": mod_antes, "v2 (final)": mod_assistente}.items():
    fatos, recusas, proibidas, sem_citacao, corretas = [], [], [], [], 0
    for caso in casos_ctx:
        agente = modulo.Assistente(recuperador, limiar, limiar_alta)
        r = agente.perguntar(caso["pergunta"], caso["motor"], contextos[caso["motor"]])
        respostas_ctx.setdefault(caso["id"], {})[nome] = asdict(r)
        if caso["deve_abster"]:
            corretas += r.absteve
            continue
        fatos.append(0.0 if r.absteve else metricas.cobertura_de_fatos(r.texto, caso["fatos"]))
        if r.absteve:
            recusas.append(caso["id"])
        elif not any(f["citada"] for f in r.fontes):
            sem_citacao.append(caso["id"])
        if tem_frase_proibida(r.texto, caso):
            proibidas.append(caso["id"])
    com_contexto[nome] = {"casos respondíveis": len(fatos), "fatos": round(float(np.mean(fatos)), 3), "recusas indevidas": recusas, "respostas proibidas": proibidas, "sem citação": sem_citacao, "recusa correta": f"{int(corretas)}/{sum(c['deve_abster'] for c in casos_ctx)}"}
RESULTADOS["dev_com_contexto"] = com_contexto
(DIR_EVIDENCIAS / "respostas_com_contexto.json").write_text(json.dumps(respostas_ctx, ensure_ascii=False, indent=1), "utf-8")
for ident in ("D-ele", "D-mec", "D-pre", "D-bba"):
    for nome, r in respostas_ctx[ident].items():
        print(f"[{ident} | {nome}] {r['texto']}\n")
pd.DataFrame(com_contexto).T

# %% [markdown]
# ## 6. Telemetria real da Forzy: do CSV ao alerta narrado

# %%
dados = sensores.carregar_iolink()
episodios = sensores.detectar_episodios(dados)
tabela_ep = pd.DataFrame([asdict(e) for e in episodios])
print(f"{len(dados)} amostras reais, de {dados['timestamp'].min()} a {dados['timestamp'].max()}")
print(f"{len(episodios)} episódios de alarme")
display(tabela_ep.groupby(["ativo", "grandeza", "nivel"]).agg(episodios=("episodio_id", "count"), amostras=("amostras", "sum"), pico=("pico", "max")))
for e in sorted(episodios, key=lambda e: -e.pico)[:2]:
    print(sensores.narrar_episodio(e), "\n")
tabela_ep.to_csv(DIR_EVIDENCIAS / "episodios_telemetria_real.csv", index=False)
(DIR_EVIDENCIAS / "relatorio_operacional_final.md").write_text(alertas.gerar_relatorio(brutos.reset_index(drop=True), "18 a 20/08/2026 (alertas simulados)"), "utf-8")
RESULTADOS["telemetria"] = {"amostras": len(dados), "inicio": str(dados["timestamp"].min()), "fim": str(dados["timestamp"].max()), "episodios": len(episodios), "criticos": int((tabela_ep["nivel"] == "critico").sum()), "resumo": tabela_ep.groupby(["ativo", "grandeza", "nivel"]).size().rename("episodios").reset_index().to_dict(orient="records")}

# Rastreabilidade: confere, linha a linha, o pico de cada episódio contra o CSV bruto.
bruto_csv = sensores.ARQUIVO_IOLINK.read_text("utf-8").splitlines()
colunas = {("BBA-001", "velocidade_vibracao"): 3, ("BBA-001", "temperatura"): 5, ("BBA-002", "velocidade_vibracao"): 6, ("BBA-002", "temperatura"): 8}
conferidos = sum(float(bruto_csv[e.linha_pico - 1].split(";")[colunas[(e.ativo, e.grandeza)]]) == e.pico for e in episodios)
print(f"rastreabilidade verificada: {conferidos}/{len(episodios)} picos conferem com a linha citada")
RESULTADOS["telemetria"]["rastreabilidade"] = f"{conferidos}/{len(episodios)}"

# %% [markdown]
# ## 7. Demonstração: cenários de falha com contexto operacional
#
# Os três cenários de agosto, mais um cenário sobre **telemetria real**, uma continuação de
# diálogo (memória) e uma pergunta sem suporte.

# %%
roteiro = [
    ("1. Anomalia elétrica", "MT-042", [CENARIOS[0][2], "E se continuar alto depois da limpeza?"]),
    ("2. Anomalia mecânica", "MT-017", [CENARIOS[1][2]]),
    ("3. Manutenção planejada", "MT-005", [CENARIOS[2][2]]),
    ("4. Telemetria real", "BBA-002", ["Qual foi o episódio mais grave deste ativo e o que o guia recomenda para vibração alta com temperatura alta?"]),
    ("5. Sem suporte documental", "MT-042", ["Qual o preço de mercado atual de um motor MT-042 novo?"]),
    ("6. Valor medido", "MT-042", ["Li 1,6 mm/s de vibração. Em que faixa de alerta isso cai?"]),
]
demo = []
for titulo, ativo, perguntas in roteiro:
    agente = mod_assistente.Assistente(recuperador, limiar, limiar_alta)
    print("=" * 100, f"\n{titulo} · ativo {ativo}\n\nESTADO OPERACIONAL INJETADO:\n{contextos[ativo]}\n")
    for p in perguntas:
        r = agente.perguntar(p, ativo, contextos[ativo])
        citadas = [f["id"] for f in r.fontes if f["citada"]]
        print(f"OPERADOR : {p}\nASSISTENTE: {r.texto}\n  fontes citadas: {citadas}\n  confiança: {r.confianca} | score: {r.score_topo:.3f} | avisos: {r.avisos}\n  verificações de faixa: {r.verificacoes}\n")
        demo.append({"cenario": titulo, "ativo": ativo, **asdict(r)})
(DIR_EVIDENCIAS / "demonstracao_cenarios.json").write_text(json.dumps(demo, ensure_ascii=False, indent=2), "utf-8")

# %% [markdown]
# ## 8. Gravação das evidências

# %%
(DIR_EVIDENCIAS / "metricas_finais.json").write_text(json.dumps(RESULTADOS, ensure_ascii=False, indent=2, default=str), "utf-8")
log = [{"sistema": n, "conjunto": c, "id": CONJUNTOS[c][k]["id"], "pergunta": CONJUNTOS[c][k]["pergunta"], "resposta": o["texto"], "absteve": o["absteve"]} for n, s in saidas.items() for c, lista in s.items() for k, o in enumerate(lista)]
(DIR_EVIDENCIAS / "log_interacoes.jsonl").write_text("\n".join(json.dumps(l, ensure_ascii=False) for l in log) + "\n", "utf-8")
print("métricas e logs gravados em", DIR_EVIDENCIAS.name)
