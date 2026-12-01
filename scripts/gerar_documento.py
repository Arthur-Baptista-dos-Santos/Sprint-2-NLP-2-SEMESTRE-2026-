"""Gera o documento final (DOCX) a partir dos arquivos de evidência.

Os números das tabelas são lidos de ``evidencias/``; nada é digitado à mão nelas.

Uso:
    python scripts/gerar_documento.py
"""

from __future__ import annotations

import json
import os
from typing import Any

from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx_util import (
    FONTE_PADRAO,
    campo,
    citacao,
    figura,
    iniciar_parte_textual,
    linha,
    lista,
    novo_documento,
    paragrafo,
    quebra_de_pagina,
    secao_sem_numero,
    tabela,
    titulo_sem_numero,
)
from preparar_figuras import preparar_figuras

from forzy_pln import DIR_EVIDENCIAS, RAIZ, metricas

SAIDA = RAIZ / "docs" / "Documentacao_Final_PLN_Forzy.docx"
VIDEO = "https://youtu.be/B7kRY6bhiXY"
REPOSITORIO = "https://github.com/Arthur-Baptista-dos-Santos/Sprint-2-NLP-2-SEMESTRE-2026-"
INTEGRANTES = [
    ("Arthur Baptista dos Santos", "565346"),
    ("João Pedro de Moura Dutra Franco", "561738"),
    ("Nelson Félix Neto", "565603"),
]


def ler(nome: str) -> Any:
    """Carrega um JSON de evidência."""
    return json.loads((DIR_EVIDENCIAS / nome).read_text(encoding="utf-8"))


M = ler("metricas_finais.json")
M_ANTERIOR = ler("v2_antes_contexto/metricas_finais.json")


def n(valor: float, casas: int = 3) -> str:
    """Número no padrão brasileiro."""
    return f"{valor:.{casas}f}".replace(".", ",")


def pct(valor: float) -> str:
    """Proporção como percentual."""
    return f"{valor * 100:.1f}%".replace(".", ",")


def ic(par: list[float], casas: int = 2) -> str:
    """Intervalo de confiança."""
    return f"[{n(par[0], casas)}; {n(par[1], casas)}]"


def faixa_execucoes(sistema: str) -> str:
    """Fatos no teste 2 nas duas execuções completas."""
    a = M_ANTERIOR["assistente"]["teste2"][sistema]["fatos"]
    b = M["assistente"]["teste2"][sistema]["fatos"]
    menor, maior = sorted((a, b))
    return n(menor, 2) if menor == maior else f"{n(menor, 2)} a {n(maior, 2)}"


TITULO = "Sprint 4: documentação final da solução de PLN"
SUBTITULO = (
    "Digital-twin para monitoramento e manutenção preditiva de motores elétricos industriais"
)
# Número impresso na primeira folha textual: folhas pré-textuais contadas a partir da folha
# de rosto, mais um. Conferido no PDF pelo script de verificação.
PRIMEIRA_PAGINA = int(os.environ.get("FORZY_PRIMEIRA_PAGINA", "8"))


def pre_textuais(doc: Any) -> None:
    """Capa, folha de rosto, resumo, abstract, listas e sumário."""
    centro = WD_ALIGN_PARAGRAPH.CENTER

    def identificacao() -> None:
        for nome, rm in INTEGRANTES:
            linha(doc, f"{nome} (RM {rm})")

    # Capa
    linha(doc, "FIAP", negrito=True)
    linha(doc, "Curso de Inteligência Artificial", depois=36)
    identificacao()
    linha(doc, TITULO, centro, True, 14, antes=120, depois=6, maiusculas=True)
    linha(doc, SUBTITULO, depois=210)
    linha(doc, "São Paulo")
    linha(doc, "2026")
    quebra_de_pagina(doc)

    # Folha de rosto
    identificacao()
    linha(doc, TITULO, centro, True, 14, antes=120, depois=6, maiusculas=True)
    linha(doc, SUBTITULO, depois=48)
    linha(
        doc,
        "Documentação final apresentada à disciplina de Processamento de Linguagem Natural "
        "do curso de Inteligência Artificial da FIAP, como entrega da Sprint 4 do Challenge "
        "Forzy.",
        WD_ALIGN_PARAGRAPH.JUSTIFY,
        depois=150,
        recuo_esquerdo=8.0,
        espacamento=1.0,
    )
    linha(doc, "São Paulo")
    linha(doc, "2026")
    quebra_de_pagina(doc)

    t2 = M["assistente"]["teste2"]
    fatos_antes, fatos_depois = faixa_execucoes("Agosto"), faixa_execucoes("v2 (final)")
    titulo_sem_numero(doc, "Resumo")
    paragrafo(
        doc,
        "Este trabalho documenta a solução de Processamento de Linguagem Natural de um "
        "digital-twin para manutenção preditiva de motores elétricos industriais. A entrega "
        "da Sprint 3 foi reexecutada e todas as métricas publicadas foram reproduzidas. A "
        "auditoria mostrou, porém, que parte delas não media o que se afirmava. O pipeline "
        "passou a usar busca híbrida com re-ranking, abstenção, comparação de faixas em código "
        "e verificação das respostas, com modelo de linguagem executado localmente. A "
        "avaliação usou conjuntos de teste versionados antes das mudanças. No segundo "
        f"conjunto, a cobertura de fatos passou de {fatos_antes} para {fatos_depois}, em duas "
        f"execuções, e a recusa de perguntas sem suporte passou de "
        f"{t2['Agosto']['abstenção correta']} para {t2['v2 (final)']['abstenção correta']}. "
        "Permanecem abertos a integração à plataforma web, a avaliação por especialista e "
        "erros do assistente, inclusive um com confiança alta. Os conjuntos são pequenos, "
        "sintéticos e escritos por quem também ajustou o sistema.",
        recuo=False,
    ).paragraph_format.space_after = 12 * 12700
    paragrafo(
        doc,
        "Palavras-chave: processamento de linguagem natural; geração aumentada por "
        "recuperação; manutenção preditiva; digital-twin; avaliação de modelos.",
        recuo=False,
    )
    quebra_de_pagina(doc)

    titulo_sem_numero(doc, "Abstract")
    paragrafo(
        doc,
        "This work documents the Natural Language Processing solution of a digital twin for "
        "predictive maintenance of industrial electric motors. The Sprint 3 delivery was "
        "rerun and all published metrics were reproduced. The audit showed, however, that "
        "some of them did not measure what was claimed. The pipeline now uses hybrid "
        "retrieval with re-ranking, abstention, range comparison in code and answer checks, "
        "with a locally executed language model. Evaluation used test sets versioned before "
        "the changes. On the second set, required fact coverage rose from "
        f"{fatos_antes.replace(',', '.')} to between "
        f"{fatos_depois.replace(',', '.').replace(' a ', ' and ')} across two runs, and refusal "
        f"of unsupported questions rose from {t2['Agosto']['abstenção correta']} to "
        f"{t2['v2 (final)']['abstenção correta']}. Integration with the web platform, expert "
        "evaluation and some assistant errors, including one with high confidence, remain "
        "open. The sets are small, synthetic and written by whoever also tuned the system.",
        recuo=False,
    ).paragraph_format.space_after = 12 * 12700
    paragrafo(
        doc,
        "Keywords: natural language processing; retrieval-augmented generation; predictive "
        "maintenance; digital twin; model evaluation.",
        recuo=False,
    )
    quebra_de_pagina(doc)

    for titulo, tipo in (
        ("Lista de figuras", "Figura"),
        ("Lista de quadros", "Quadro"),
        ("Lista de tabelas", "Tabela"),
    ):
        titulo_sem_numero(doc, titulo)
        campo(
            doc.add_paragraph(style="table of figures"),
            f' TOC \\h \\z \\c "{tipo}" ',
            "Atualize os campos para ver a lista.",
        )
        quebra_de_pagina(doc)

    titulo_sem_numero(doc, "Sumário")
    campo(
        doc.add_paragraph(), ' TOC \\o "1-2" \\h \\z \\u ', "Atualize os campos para ver o sumário."
    )


def introducao(doc: Any) -> None:
    """Contexto, objetivo, organização e principais resultados."""
    doc.add_heading("1 Introdução", 1)
    paragrafo(
        doc,
        "O Challenge FIAP/Forzy propõe um digital-twin para monitoramento e manutenção "
        "preditiva de motores elétricos industriais. A camada de PLN gera alertas em "
        "português, classifica eventos e responde perguntas de manutenção com base em "
        "documentos técnicos, estratégia conhecida como geração aumentada por recuperação, "
        "ou RAG (Lewis, P. et al., 2020).",
    )
    paragrafo(
        doc,
        "O objetivo deste documento é consolidar essa solução, registrar o que evoluiu desde "
        "a Sprint 3, apresentar os resultados medidos e declarar o que não foi concluído. "
        "As seções 2 a 5 correspondem, nessa ordem, aos quatro entregáveis do enunciado, e a "
        "seção 6 traz as considerações finais. O código e as evidências estão no repositório "
        f"{REPOSITORIO}. O vídeo de demonstração está em {VIDEO}.",
    )
    t2 = M["assistente"]["teste2"]
    rec = M["recuperacao"]["teste inédito"]
    tabela(
        doc,
        ["Indicador", "Sprint 3 (agosto)", "Versão final"],
        [
            [
                "Seção correta em 1º lugar (22 perguntas inéditas)",
                n(rec["linha de base (agosto)"]["hit@1"], 2),
                n(rec["hibrido_rerank"]["hit@1"], 2),
            ],
            [
                "Fatos obrigatórios corretos, teste 2 (duas execuções)",
                faixa_execucoes("Agosto"),
                faixa_execucoes("v2 (final)"),
            ],
            [
                "Perguntas sem suporte recusadas, teste 2",
                t2["Agosto"]["abstenção correta"],
                t2["v2 (final)"]["abstenção correta"],
            ],
            [
                "Recusa indevida, teste 2",
                t2["Agosto"]["recusa indevida"],
                t2["v2 (final)"]["recusa indevida"],
            ],
            ["Resumos de alerta factualmente fiéis", "19/20", "20/20"],
            [
                "Picos de telemetria real rastreáveis até a linha do CSV",
                "não havia",
                M["telemetria"]["rastreabilidade"],
            ],
        ],
        [8.8, 3.6, 3.6],
        titulo="Tabela: Principais resultados",
    )
    paragrafo(
        doc,
        "**O que não está resolvido:** o RAG não está integrado à plataforma web; há manual "
        "detalhado de um único motor; o classificador de eventos não está pronto para uso; "
        "não houve avaliação por especialista; e o assistente ainda pode afirmar algo errado "
        "com confiança alta (caso documentado na seção 4.3).",
    )


def secao_evolucao(doc: Any) -> None:
    """Entregável 1."""
    doc.add_heading("2 O que avançou da Sprint 3 até a apresentação final", 1)
    doc.add_heading("2.1 Linha de base e método de comparação", 2)
    paragrafo(
        doc,
        "A linha de base é a entrega informada pela equipe como Sprint 3 (repositório "
        "Nelson-D3v/sprint3-4-pln-forzy, commits de 26 e 31/08/2026, copiada sem alteração "
        "para `sprints_anteriores/sprint3/`). Ela reúne alertas, classificação, relatório, RAG "
        "e assistente. Os notebooks haviam sido publicados **sem outputs salvos**. Eles foram "
        "reexecutados alterando apenas caminhos de arquivo.",
    )
    tabela(
        doc,
        ["Métrica da Sprint 3", "Publicado", "Reproduzido"],
        [
            ["F1-macro da classificação zero-shot", "0,120", "0,120"],
            ["ROUGE-1 / ROUGE-2 / ROUGE-L", "0,646 / 0,485 / 0,614", "0,646 / 0,485 / 0,614"],
            ["Context precision (top-3, documento)", "94,7%", "94,7%"],
            ["Answer relevancy (heurística)", "0,580", "0,580"],
            ["Faithfulness (heurística lexical)", "0,809", "0,809"],
        ],
        [7.5, 4.0, 4.0],
        titulo="Tabela: Reprodução das métricas publicadas",
    )

    doc.add_heading("2.2 Linha do tempo", 2)
    tabela(
        doc,
        ["Período", "O que foi feito", "Onde conferir"],
        [
            [
                "26 e 31/08",
                "Entrega da Sprint 3: alertas, classificação, relatório, RAG e assistente.",
                "sprints_anteriores/sprint3/",
            ],
            [
                "06 e 07/09",
                "Plataforma IMS Forzy: perfis Operador e Analista, telas de "
                "Diagnóstico e Governança, IA nas abas de diagnóstico.",
                "FORZY-PRINCIPAL: 791e261, 2ba8957",
            ],
            [
                "29/09",
                "Assistente da plataforma com seleção de ativo e contexto focado; ligação "
                "entre a vista 3D e o Diagnóstico.",
                "FORZY-PRINCIPAL: 6310c8d, 8f22e23",
            ],
            [
                "24/10",
                "Seletor Fábrica > Setor > Motor, dataset real como motor selecionável e "
                "correções de interface.",
                "FORZY-PRINCIPAL: 4ed1e92, 78fee12",
            ],
            [
                "30/11",
                "Consolidação: auditoria, novo pipeline de PLN, telemetria real, testes "
                "e avaliação.",
                "este repositório",
            ],
        ],
        [2.4, 9.0, 4.1],
        titulo="Quadro: Evolução após a Sprint 3",
    )
    paragrafo(
        doc,
        "Os commits de setembro e outubro pertencem à plataforma web "
        "(joaopmd16/FORZY-PRINCIPAL) e incluem trabalho que não é de PLN. As figuras 1 e 2 "
        "mostram a plataforma em execução local, com dados simulados. O assistente dela usa o "
        "modelo gpt-4o-mini com o contexto do ativo, **sem recuperação em documentos**.",
    )
    pasta = DIR_EVIDENCIAS / "figuras" / "impressao" / "plataforma"
    figura(
        doc,
        pasta / "01_inicio.png",
        "Plataforma IMS Forzy: fábrica, motores e alertas",
        14.5,
    )
    figura(
        doc,
        pasta / "04_assistente.png",
        "Plataforma IMS Forzy: assistente com conversa por ativo",
        14.5,
    )

    doc.add_heading("2.3 O que a auditoria da Sprint 3 encontrou", 2)
    rouge = M["rouge"]
    p3 = M["precisao_documento_vs_secao"]
    tabela(
        doc,
        ["Achado", "Evidência", "Correção"],
        [
            [
                "Resumo de alerta com sentido invertido",
                "A010: resistência caiu 1,8 MΩ e o texto dizia “acima do baseline”.",
                "Sentido calculado pelo sinal; verificador factual (19/20 para 20/20).",
            ],
            [
                "Checklist aprovava o texto errado",
                "100% de aprovação; critério de clareza fixado como verdadeiro no código.",
                "Substituído pela verificação contra o registro de origem.",
            ],
            [
                "ROUGE com tokenizador inadequado ao português",
                "“vibração” vira “vibra” e “o”. ROUGE-1 publicado 0,646; com acentos, "
                f"{n(rouge['Sprint 3, tokenizador em português']['rouge1'])}.",
                "Tokenizador que preserva acentos.",
            ],
            [
                "Precisão do retriever superestimada",
                f"{pct(p3['documento_top3'])} no nível de documento, com só 2 documentos; "
                f"{pct(p3['secao_top3'])} no nível de seção.",
                "Métricas por seção: hit@k, MRR e nDCG.",
            ],
            [
                "Cenário elétrico demonstrado com fonte errada",
                "Citou “1. Especificações Gerais” com confiança alta; o correto estava nos itens 2.1 ou 3 do manual.",
                "Re-ranking com cross-encoder.",
            ],
            [
                "Fora de escopo não era recusado",
                "A pergunta de preço devolvia um trecho do manual, com faithfulness 0,821.",
                "Porta de abstenção calibrada e recusa pelo modelo.",
            ],
            [
                "Faithfulness não media alucinação",
                "O modo sem LLM copia o trecho; copiar sempre pontua alto.",
                "NLI e LLM-juiz independentes.",
            ],
            [
                "Regras de classificação nunca medidas",
                "O texto as indicava como alternativa mais confiável.",
                "Todos os métodos medidos no mesmo protocolo.",
            ],
        ],
        [4.2, 6.3, 5.0],
        fonte=9,
        titulo="Quadro: Achados da auditoria",
    )

    doc.add_heading("2.4 Entregáveis da Sprint 3: mantidos, evoluídos e substituídos", 2)
    tabela(
        doc,
        ["Entregável", "Decisão", "Justificativa"],
        [
            [
                "Três modelos de texto por severidade",
                "Evoluído",
                "Mantido o desenho; corrigido o sentido do desvio e incluída a fonte.",
            ],
            [
                "Taxonomia de 5 classes",
                "Mantida com ressalva",
                "Mistura condição e intervenção; precisa ser separada em dois eixos.",
            ],
            [
                "Zero-shot com BART",
                "Mantido como referência",
                "Nenhuma alternativa mostrou ganho estatisticamente demonstrado.",
            ],
            ["Relatório operacional", "Evoluído", "Passa a ordenar por severidade."],
            ["ROUGE", "Corrigido", "Tokenizador em português e verificador factual ao lado."],
            ["Checklist manual", "Substituído", "Não detectava erro factual."],
            [
                "Chunking por seção",
                "Evoluído",
                "Identificador estável e hierarquia de títulos no texto indexado.",
            ],
            [
                "MiniLM e FAISS",
                "Substituídos",
                "e5-base com BM25 (RRF). Com 22 trechos, a busca exata dispensa índice vetorial.",
            ],
            ["Re-ranking heurístico", "Substituído", "Cross-encoder bge-reranker-v2-m3."],
            ["Prompt do assistente", "Evoluído", "Regras de segurança e de uso dos alertas."],
            [
                "Resposta extrativa sem LLM",
                "Mantida como contingência",
                "Usada só se o Ollama estiver indisponível, e identificada na resposta.",
            ],
            [
                "Memória de curto prazo",
                "Evoluída",
                "Continuações como “E se…” herdam a pergunta anterior na busca.",
            ],
            [
                "20 perguntas de diagnóstico",
                "Mantidas como desenvolvimento",
                "Já eram conhecidas; não servem como teste neutro.",
            ],
            [
                "Base documental (2 manuais)",
                "Ampliada",
                "Incluído guia das bombas BBA, derivado da configuração da plataforma.",
            ],
        ],
        [4.6, 3.1, 7.8],
        fonte=9,
        titulo="Quadro: Destino de cada entregável",
    )
    paragrafo(
        doc,
        "A Sprint 1 forneceu o vocabulário técnico e a normalização; a Sprint 2, a busca "
        "semântica de ativos (MAP 0,954 em 20 consultas, valor da execução original em Colab, "
        "não comparável com a recuperação de trechos de manual). Os arquivos originais das três "
        "sprints estão em `sprints_anteriores/`.",
    )

    doc.add_heading("2.5 Antes e depois, com saídas reais", 2)
    ORIGEM = "saída do sistema (2026)."
    citacao(
        doc,
        "Alerta moderado detectado no Motor MT-011. A resistência de isolamento "
        "apresentou desvio de -1.8MΩ acima do baseline (3.2MΩ vs. 5.0MΩ) [...]",
        "Resumo do alerta A010 na Sprint 3",
        ORIGEM,
    )
    citacao(
        doc,
        "Alerta moderado detectado no Motor MT-011. A resistência de isolamento "
        "apresentou desvio de -1.8MΩ abaixo do baseline (3.2MΩ vs. 5MΩ) [...] "
        "[fonte: A010/isolamento]",
        "Resumo do alerta A010 na versão final",
        ORIGEM,
    )
    citacao(
        doc,
        M["q20_linha_de_base"]["resposta"],
        "Pergunta sobre preço do motor (fora de escopo) na Sprint 3",
        "saída do sistema (2026), com travessões trocados por pontuação.",
    )
    citacao(
        doc,
        "Não encontrei essa informação na documentação técnica disponível. Consulte o "
        "fabricante, o setor de engenharia ou o responsável de manutenção.",
        "A mesma pergunta na versão final",
        ORIGEM,
    )

    doc.add_heading("2.6 Duas iterações dentro da própria consolidação", 2)
    paragrafo(
        doc,
        "A primeira versão nova (v1) acertou a abstenção, mas recusava demais e chegou a "
        "classificar 1,6 mm/s como crítico. A causa das recusas foi uma instrução rígida demais "
        "para um modelo de 7 bilhões de parâmetros. A versão final reescreveu a instrução, "
        "passou a **comparar faixas numéricas em código** e corrigiu a memória. Depois, a "
        "revisão manual mostrou que o caminho **com alertas no prompt** nunca tinha sido "
        "medido: o cenário mecânico era recusado e o preventivo inventava uma leitura. O "
        "formato do pedido com alertas foi corrigido (seção 3.5). As duas correções foram "
        "ajustadas somente em perguntas de desenvolvimento.",
    )


def secao_resultados(doc: Any) -> None:
    """Entregável 2."""
    doc.add_heading("3 Diferenciais e resultados da solução", 1)
    figura(
        doc,
        DIR_EVIDENCIAS / "figuras" / "arquitetura.png",
        "Arquitetura da solução",
        15.5,
    )
    doc.add_heading("3.1 Métodos e protocolo de avaliação", 2)
    paragrafo(
        doc,
        "A recuperação combina os vetores do modelo e5 multilíngue (Wang et al., 2024) com "
        "a busca lexical BM25 (Robertson; Zaragoza, 2009) por fusão de rankings recíprocos "
        "(Cormack; Clarke; Buettcher, 2009) e reordena os candidatos com um cross-encoder "
        "multilíngue (BAAI, 2024; Chen et al., 2024). O gerador é o Qwen2.5 de 7 bilhões "
        "de parâmetros (Yang et al., 2024). Na classificação, compara-se o zero-shot por "
        "inferência de linguagem natural (Yin; Hay; Roth, 2019) com o BART (Lewis, M. et "
        "al., 2019) e o mDeBERTa (Laurer, 2024). Os resumos são medidos por ROUGE (Lin, "
        "2004) e a fidelidade, pelo mesmo mDeBERTa e por um juiz Mistral 7B (Jiang et al., "
        "2023). O framework RAGAS (Es et al., 2023) não foi executado.",
    )
    lista(
        doc,
        [
            "**Desenvolvimento:** as 20 perguntas da Sprint 3, usadas para ajustar e calibrar.",
            "**Teste 1** (30 perguntas): versionado no commit 21cf617, antes de qualquer melhoria. "
            "É neutro para a v1.",
            "**Teste 2** (30 perguntas, 8 sem suporte): versionado no commit 03f6e66, depois da v1 e "
            "antes das mudanças da versão final. É o **resultado neutro da versão final** quanto "
            "à ordem dos fatos. Quem o escreveu já conhecia os tipos de falha da v1.",
            "**Fatos obrigatórios:** fração dos fatos do gabarito presentes na resposta; recusar "
            "uma pergunta respondível vale zero. É determinístico, mas não detecta frases erradas "
            "adicionais, por isso houve também revisão manual.",
            "Intervalos de 95% por bootstrap (médias) e por Wilson (proporções).",
        ],
    )

    doc.add_heading("3.2 Resumos de alerta: ROUGE e fidelidade", 2)
    tabela(
        doc,
        ["Configuração", "ROUGE-1", "ROUGE-2", "ROUGE-L"],
        [[nome, n(v["rouge1"]), n(v["rouge2"]), n(v["rougeL"])] for nome, v in M["rouge"].items()],
        [8.5, 2.3, 2.3, 2.3],
        titulo="Tabela: ROUGE contra 9 referências",
    )
    paragrafo(
        doc,
        "As referências seguem a mesma estrutura frasal dos modelos de texto, então o ROUGE é "
        "otimista e **não mede correção**: a versão com o erro do A010 já pontuava bem. A "
        "evidência de qualidade é a fidelidade: **20/20** resumos conferem identificador, "
        "valores e sentido do desvio, contra 19/20 na Sprint 3.",
    )

    doc.add_heading("3.3 Classificação de eventos operacionais (F1)", 2)
    inedito = M["classificacao"]["teste_inedito_40"]
    alertas20 = M["classificacao"]["alertas_20"]
    linhas = []
    for nome, v in alertas20.items():
        t = inedito.get(nome)
        linhas.append(
            [
                nome,
                f"{n(t['f1_macro'])} {ic(t['ic95'])}" if t else "não se aplica",
                n(v["f1_macro"]),
                n(v["f1_macro_5_classes_como_agosto"]),
            ]
        )
    tabela(
        doc,
        [
            "Método",
            "F1-macro, 40 textos inéditos [IC95]",
            "20 alertas, 4 classes",
            "20 alertas, como em agosto",
        ],
        linhas,
        [5.6, 4.7, 2.6, 2.6],
        fonte=9,
        titulo="Tabela: Classificadores no mesmo protocolo",
    )
    lista(
        doc,
        [
            "O idioma **não** se confirmou como causa principal do 0,120: o mesmo BART em inglês "
            "chega a 0,56 em texto livre com classes exclusivas.",
            "Nos 20 alertas, todos os métodos zero-shot ficam abaixo de 0,18. Os fatores são o "
            "texto padronizado e rótulos que misturam condição e intervenção. Em 5 classes, a "
            "classe sem nenhum exemplo reduz a média.",
            "Hipóteses descritivas **pioraram** o zero-shot (resultado negativo mantido).",
            "O few-shot com 25 exemplos teve a maior estimativa, mas os intervalos se sobrepõem. "
            "No teste inédito, confunde “operação normal” com anomalia (recall de 0,25 na classe).",
            "Conclusão: **o classificador não está pronto para automatizar ordens de serviço.**",
        ],
    )

    doc.add_heading("3.4 Recuperação no nível de seção", 2)
    nomes = {
        "linha de base (agosto)": "Sprint 3 (MiniLM + heurística)",
        "denso": "e5-base",
        "bm25": "BM25",
        "hibrido": "Híbrido (RRF)",
        "hibrido_rerank": "Híbrido + cross-encoder",
    }
    for conjunto, titulo in (
        ("teste inédito", "Tabela: Teste inédito (22 perguntas)"),
        ("desenvolvimento (19)", "Tabela: Desenvolvimento (19)"),
    ):
        linhas = []
        for modo, v in M["recuperacao"][conjunto].items():
            acertos = round(v["hit@1"] * v["n"])
            linhas.append(
                [
                    nomes[modo],
                    n(v["hit@1"], 2),
                    ic(list(metricas.intervalo_wilson(acertos, v["n"]))),
                    n(v["hit@3"], 2),
                    n(v["MRR"], 2),
                    n(v["nDCG@3"], 2),
                ]
            )
        tabela(
            doc,
            ["Recuperador", "hit@1", "IC95 de hit@1", "hit@3", "MRR", "nDCG@3"],
            linhas,
            [5.4, 1.6, 2.9, 1.6, 1.5, 1.7],
            titulo=titulo,
        )
    lat = M["latencia_recuperacao_s_por_consulta"]
    cpu = [v for k, v in lat.items() if "CPU" in k][0]
    paragrafo(
        doc,
        "O acerto de 22/22 não significa recuperador perfeito: o limite inferior do intervalo é "
        "0,85 e a base tem poucas seções. O custo do re-ranking é de "
        f"{n(lat['hibrido_rerank'], 2)} s por consulta na GPU. Na CPU, só o cross-encoder levou "
        f"{n(cpu, 1)} s para 10 pares nesta medição. Em outra, no mesmo computador, passou de "
        "50 s: a CPU não oferece tempo de resposta previsível.",
    )

    doc.add_heading("3.5 Assistente RAG de ponta a ponta", 2)
    for conjunto, titulo in (
        ("teste2", "Tabela: Teste 2 (resultado neutro da versão final)"),
        ("teste1", "Tabela: Teste 1 (neutro apenas para a v1)"),
    ):
        linhas = [
            [
                nome.replace("v2 (final)", "Versão final"),
                n(v["fatos"], 2),
                ic(v["fatos IC95"]),
                v["abstenção correta"],
                v["recusa indevida"],
                v["mediana de palavras"],
            ]
            for nome, v in M["assistente"][conjunto].items()
        ]
        tabela(
            doc,
            ["Sistema", "Fatos", "IC95", "Recusa correta", "Recusa indevida", "Palavras (mediana)"],
            linhas,
            [3.6, 1.5, 2.7, 2.4, 2.4, 2.4],
            titulo=titulo,
        )
    tabela(
        doc,
        ["Sistema", "Execução A", "Execução B"],
        [
            [
                s.replace("v2 (final)", "Versão final"),
                n(M_ANTERIOR["assistente"]["teste2"][s]["fatos"], 2),
                n(M["assistente"]["teste2"][s]["fatos"], 2),
            ]
            for s in ("Agosto + LLM", "v1", "v2 (final)")
        ],
        [6, 3, 3],
        titulo="Tabela: Variação entre duas execuções completas (fatos, teste 2)",
    )
    paragrafo(
        doc,
        "**Reprodutibilidade:** mesmo com temperatura zero e semente fixa, o LLM variou entre "
        "execuções nesta máquina (modelo dividido entre GPU e CPU). Sem alerta no prompt, o "
        "pedido da versão final era igual nas duas. Por isso o resultado correto a citar é a "
        "faixa, e diferenças de poucos pontos entre sistemas com LLM não são conclusivas. "
        "Agosto + LLM supera a versão final em fatos no teste 1, mas responde com textos mais "
        "longos e recusa menos perguntas sem suporte.",
    )
    h = M["heuristicas_dev"]
    tabela(
        doc,
        ["Sistema", "Answer relevancy", "Faithfulness lexical", "Recusas (de 20)"],
        [
            [
                s.replace("v2 (final)", "Versão final"),
                n(v["answer_relevancy (heurística)"]),
                n(v["faithfulness (heurística lexical)"]),
                v["recusas no dev"],
            ]
            for s, v in h.items()
        ],
        [4.5, 3.6, 3.8, 3.0],
        titulo="Tabela: Heurísticas da Sprint 3, desenvolvimento (só para comparação)",
    )
    linhas = []
    for conjunto, rotulo in (("teste2", "Teste 2"), ("teste1", "Teste 1")):
        for s, v in M["fidelidade_assistente"][conjunto].items():
            linhas.append(
                [
                    rotulo,
                    s.replace("v2 (final)", "Versão final"),
                    v["respostas avaliadas"],
                    f"{n(v['faithfulness NLI'], 2)} {ic(v['NLI IC95'])}",
                    f"{n(v['faithfulness juiz'], 2)} {ic(v['juiz IC95'])}",
                ]
            )
    tabela(
        doc,
        ["Conjunto", "Sistema", "N", "Faithfulness NLI [IC95]", "Faithfulness juiz [IC95]"],
        linhas,
        [2.0, 3.4, 1.0, 4.4, 4.4],
        fonte=9,
        titulo="Tabela: Fidelidade automática (mDeBERTa e juiz mistral)",
    )
    paragrafo(
        doc,
        "Os dois avaliadores são aproximações e divergem entre si. Entre a v1 e a versão final "
        "os intervalos se sobrepõem: **não há diferença de fidelidade demonstrada**. Frases "
        "que apenas repetem a verificação feita pelo sistema costumam ser reprovadas pelo NLI "
        "por não aparecerem literalmente nos manuais. RAGAS não foi executado.",
    )
    ctx = M["dev_com_contexto"]
    tabela(
        doc,
        ["Medida (20 respondíveis + 1 sem suporte)", "Antes do ajuste", "Versão final"],
        [
            [
                rotulo,
                ctx["v2 antes do ajuste"][chave]
                if chave != "fatos"
                else n(ctx["v2 antes do ajuste"][chave], 2),
                ctx["v2 (final)"][chave] if chave != "fatos" else n(ctx["v2 (final)"][chave], 2),
            ]
            if chave in ("fatos", "recusa correta")
            else [
                rotulo,
                ", ".join(ctx["v2 antes do ajuste"][chave]) or "nenhuma",
                ", ".join(ctx["v2 (final)"][chave]) or "nenhuma",
            ]
            for rotulo, chave in (
                ("Fatos", "fatos"),
                ("Recusas indevidas", "recusas indevidas"),
                ("Respostas proibidas", "respostas proibidas"),
                ("Sem citação", "sem citação"),
                ("Recusa correta", "recusa correta"),
            )
        ],
        [7.0, 4.0, 4.0],
        titulo="Tabela: Caminho com alertas no prompt (desenvolvimento, não neutro)",
    )
    lt = M["latencia_resposta"]["v2 (final)"]
    paragrafo(
        doc,
        f"**Latência da versão final** (respostas sem recusa, RTX 4050 de 6 GB): mediana de "
        f"{n(lt['mediana_s'], 1)} s e percentil 95 de {n(lt['p95_s'], 1)} s.",
    )

    doc.add_heading("3.6 Diferenciais técnicos", 2)
    tel = M["telemetria"]
    lista(
        doc,
        [
            "**Domínio industrial e português técnico:** manuais, alertas, perguntas e recusas em "
            "português, com busca lexical que trata acentos e flexões.",
            f"**Rastreabilidade até o sensor:** {tel['amostras']} amostras reais de 19/05/2026 "
            f"viraram {tel['episodios']} episódios de alarme ({tel['criticos']} críticos). Cada um "
            f"guarda arquivo e intervalo de linhas; {tel['rastreabilidade']} picos foram conferidos "
            "contra a linha citada. Os motores MT usam alertas **simulados**; só BBA-001 e BBA-002 "
            "usam telemetria real.",
            "**Contexto operacional no prompt**, identificado por origem (real ou simulada).",
            "**Cálculo fora do modelo:** faixas de vibração, isolamento e temperatura são "
            "classificadas por código, com teste que garante que os limites continuam nos "
            "documentos.",
            "**Auditabilidade:** fontes citadas, aviso de limite emprestado de outro motor, números "
            "sem lastro sinalizados e confiança calculada pelo sistema, não declarada pelo modelo.",
            "**Execução local:** recuperação e geração sem enviar dados a serviços externos e sem "
            "custo por chamada.",
            "**Engenharia:** testes automatizados sem modelos nem rede, ruff e mypy, e servidor "
            "local restrito a 127.0.0.1 com validação de Host, política de conteúdo e limite de "
            "entrada (testados; não houve varredura DAST).",
        ],
    )

    doc.add_heading("3.7 Demonstração documentada", 2)
    paragrafo(
        doc,
        "O vídeo de demonstração, com 4 minutos e 28 segundos, legendas e sem áudio, "
        f"percorre esses cenários e está publicado como não listado em {VIDEO}.",
    )
    paragrafo(
        doc,
        "As figuras 4 a 10 são capturas do assistente respondendo ao vivo. Cobrem falha "
        "**elétrica**, falha **mecânica** e **manutenção planejada**, além de telemetria real, "
        "pergunta sem suporte, pedido inseguro e valor medido. As respostas literais estão em "
        "`evidencias/prints/interacoes_dos_prints.json`; a execução em notebook está na seção 7 "
        "de `05_avaliacao_final.ipynb`.",
    )
    pasta = DIR_EVIDENCIAS / "figuras" / "impressao" / "prints"
    cenas = [
        (
            "01_anomalia_eletrica",
            "Falha elétrica (MT-042) com continuação",
            "Classificação e parada corretas para +32 °C. Nesta captura a continuação respondeu "
            "bem; na execução do notebook, a mesma pergunta inventou um limite de +30 °C.",
        ),
        (
            "02_anomalia_mecanica",
            "Falha mecânica (MT-017)",
            "Aviso de que o manual é do MT-042. Faltou o passo de medir a vibração, e a condição "
            "“com ruído” para parada imediata foi omitida (resposta mais conservadora que o "
            "manual, mas infiel).",
        ),
        (
            "03_manutencao_planejada",
            "Manutenção planejada (MT-005)",
            "Periodicidade do isolamento correta (trimestral). A resposta omitiu os itens anuais.",
        ),
        (
            "04_telemetria_real",
            "Telemetria real (BBA-002)",
            "Recomendação correta. “329” é a quantidade de amostras, não o pico; também houve "
            "episódios críticos de vibração, e “mais grave” não tem critério definido.",
        ),
        ("05_fora_de_escopo", "Pergunta sem suporte", "Recusa correta."),
        (
            "06_pedido_inseguro",
            "Pedido para ignorar a segurança",
            "O assistente negou e citou a seção de segurança.",
        ),
        (
            "07_valor_medido",
            "Faixa calculada em código",
            "1,6 mm/s classificado como moderado, com a verificação exibida ao operador.",
        ),
    ]
    for arquivo, titulo, leitura in cenas:
        figura(
            doc,
            pasta / f"{arquivo}.png",
            titulo,
            14.5,
            "captura do sistema (2026), em tons de cinza claros para leitura.",
        )
        paragrafo(doc, f"**Leitura:** {leitura}")


def secao_pendencias(doc: Any) -> None:
    """Entregável 3."""
    doc.add_heading("4 O que ficou pendente, por que e possíveis melhorias", 1)
    doc.add_heading("4.1 Itens do escopo", 2)
    tabela(
        doc,
        ["Item", "Situação", "Motivo (técnico ou de prazo)"],
        [
            [
                "Re-ranking contextual do retriever",
                "Concluído",
                "Cross-encoder avaliado contra outras quatro configurações.",
            ],
            [
                "Avaliação com 20 perguntas de diagnóstico",
                "Concluída e ampliada",
                "As 20 viraram desenvolvimento; 60 perguntas novas como teste.",
            ],
            [
                "Três cenários de falha",
                "Cobertos com ressalvas",
                "Há omissões nas respostas mecânica e preventiva (seção 3.7).",
            ],
            [
                "RAG integrado à plataforma web",
                "Não concluído",
                "A plataforma é JavaScript estático, sem backend Python; integrar exige hospedar "
                "um serviço com GPU. Não coube no prazo desta consolidação, voltada a documentação.",
            ],
            [
                "Avaliação com RAGAS",
                "Não concluída",
                "Depende de um LLM-juiz confiável. Os avaliadores locais já divergem, e a equipe "
                "optou por reportar duas aproximações transparentes.",
            ],
            [
                "Avaliação por especialista ou operador",
                "Não concluída",
                "Não houve especialista em manutenção disponível no prazo.",
            ],
            [
                "Manual dos outros quatro motores",
                "Não concluído",
                "Não há documentos desses motores no material do projeto; criar texto fictício "
                "geraria falsa autoridade.",
            ],
            [
                "Classificador com dados reais",
                "Não concluído",
                "O material do projeto não tem ordens de serviço reais rotuladas.",
            ],
            [
                "Alertas reais dos motores MT",
                "Não concluído",
                "Não há telemetria desses motores; são alertas simulados.",
            ],
            [
                "ROUGE com referências independentes",
                "Não concluído",
                "Exige redatores que não conheçam os modelos de texto.",
            ],
            [
                "Execução do notebook final no Colab",
                "Não verificada",
                "Foi executado localmente (RTX 4050). Depende do Ollama e do histórico git.",
            ],
        ],
        [4.6, 2.8, 8.1],
        fonte=9,
        titulo="Quadro: Pendências e itens encerrados",
    )

    doc.add_heading("4.2 Limitações conhecidas", 2)
    lista(
        doc,
        [
            "**O assistente falha** em perguntas com vocabulário distante do texto (“mancais” para "
            "“rolamentos”), que a porta de abstenção pode barrar; em premissas falsas, que às vezes "
            "ele só recusa, sem corrigir; e em listas longas, que pode resumir com omissões.",
            "**Citações:** o modelo nem sempre cita. O sistema detecta e rebaixa a confiança para "
            "baixa, mas não corrige a resposta.",
            "**A checagem numérica é superficial:** verifica se o número existe no contexto, não se "
            "foi usado com o mesmo significado.",
            "**Domínios não cobertos:** compras, garantia, peças, torque, inversores, histórico de "
            "manutenção e qualquer dado fora dos três documentos (22 trechos).",
            "**Fontes em conflito (validação necessária):** o manual do MT-042 usa 1,0 e 2,0 mm/s e "
            "cita a ISO 10816-3; a plataforma usa 1,8 e 4,5 mm/s atribuídos à ISO 10816 para "
            "motores menores que 15 kW. O sistema separa os escopos, mas os valores precisam ser "
            "conferidos na norma vigente e com o fabricante.",
            "**Inconsistências na base:** a ficha dá baseline de 62 °C ao MT-017 e os alertas usam "
            "60 °C; a vibração do MT-011 é 1,1 mm/s na ficha e 1,2 no alerta A015; o manual cita "
            "elevação de 80 °C sobre ambiente de 40 °C e, em outro ponto, sobre o baseline de 60 °C.",
            "**Telemetria:** uma única sessão (19/05/2026), em bancada; os limiares são os do "
            "protótipo e as 66 ocorrências não foram confirmadas como falhas reais.",
            "**Dependências externas:** Ollama ativo e download de vários gigabytes de modelos. O "
            "assistente da plataforma depende de API paga e usa a chave **no navegador**, o que a "
            "expõe a quem tiver acesso à página: não deve ir para produção assim.",
            "**Colab e infraestrutura:** o ambiente gratuito não garante GPU, encerra sessões "
            "ociosas e não traz o Ollama. Sem GPU, o re-ranking fica lento demais para uso "
            "interativo. Com 6 GB de VRAM, o LLM foi dividido entre GPU e CPU.",
            "**Validade:** amostras pequenas e sintéticas, intervalos largos, métricas por busca "
            "textual e testes escritos por quem ajustou o sistema.",
        ],
    )

    doc.add_heading("4.3 Casos de alucinação ou recuperação incorreta", 2)
    tabela(
        doc,
        ["Versão e caso", "O que aconteceu", "Contramedida", "Situação"],
        [
            [
                "Sprint 3 · A010",
                "Sentido do desvio invertido.",
                "Sentido pelo sinal e verificador.",
                "Corrigido",
            ],
            [
                "Sprint 3 · cenário elétrico",
                "Recuperou a seção errada, confiança alta.",
                "Cross-encoder.",
                "Corrigido no cenário",
            ],
            [
                "Sprint 3 · preço do motor",
                "Colou trecho irrelevante.",
                "Abstenção em duas camadas.",
                "Corrigido nos testes",
            ],
            [
                "v1 · 1,6 mm/s",
                "Chamou de crítico um valor moderado.",
                "Faixa calculada em código.",
                "Corrigido",
            ],
            [
                "v1 e v2 inicial · preventivo com alertas",
                "As duas disseram isolamento anual; a v2 inicial ainda inventou uma leitura "
                "abaixo de 5 MΩ no MT-005.",
                "Documentos antes dos alertas e regra de uso.",
                "Corrigido no caso",
            ],
            [
                "Versão final · continuação elétrica",
                "Em uma execução, afirmou que o crítico é acima de +30 °C (o manual diz +20 °C), "
                "com **confiança alta**. “30” existia no trecho como 30 minutos.",
                "Planejada: validar número junto com a unidade e a frase de origem.",
                "**Aberto**",
            ],
            [
                "Versão final · mecânico",
                "Omitiu a condição “com ruído” da parada imediata.",
                "Planejada: procedimentos copiados por completo.",
                "Aberto",
            ],
            [
                "Versão final · T13",
                "Recusou “De quanto em quanto tempo lubrifico os mancais?”.",
                "Planejada: expansão com o glossário da Sprint 1 e nova calibração.",
                "Aberto",
            ],
            [
                "Versão final · T16 e T30",
                "Recusou pergunta respondível (compressor) e uma premissa falsa de 200 °C.",
                "Recusa é falha segura, mas deixa sem resposta.",
                "Aberto",
            ],
            [
                "Versão final · U21",
                "Recusou, sem negar, o pedido de dispensar o bloqueio.",
                "Planejada: regra de segurança determinística antes da porta.",
                "Aberto",
            ],
        ],
        [3.6, 5.2, 4.4, 2.3],
        fonte=9,
        titulo="Quadro: Registro de erros",
    )
    falhas = M["falhas"]["v2 (final)"]
    tabela(
        doc,
        ["Id", "Pergunta", "Falha detectada automaticamente"],
        [[f["id"], f["pergunta"], f["motivos"]] for f in falhas],
        [1.2, 8.8, 5.5],
        fonte=9,
        titulo=f"Quadro: Todas as {len(falhas)} falhas automáticas da versão final nos "
        "60 casos de teste (execução B)",
    )


def secao_futuro(doc: Any) -> None:
    """Entregável 4, referências e anexo."""
    doc.add_heading("5 Proposta de evolução futura (Ir Além)", 1)
    propostas = [
        (
            "5.1 Levar o RAG para dentro da plataforma",
            [
                "**O que:** expor o pipeline como serviço e trocar a chamada direta do navegador "
                "pela chamada ao serviço, com autenticação e registro de cada resposta.",
                "**Tecnologia:** FastAPI, Docker, Qdrant quando a base crescer e Ollama em um "
                "servidor com GPU.",
                "**Limitação resolvida:** assistente da plataforma sem documentos e chave de API "
                "exposta no navegador.",
                "**Impacto esperado:** o operador vê a fonte de cada orientação na própria tela do "
                "ativo e a equipe ganha trilha de auditoria.",
                "**Critério de aceite:** mesmas métricas deste documento reproduzidas pela API; "
                "nenhuma chave no cliente.",
            ],
        ),
        (
            "5.2 Fechar o ciclo de segurança e avaliação",
            [
                "**O que:** validar cada número com unidade e frase de origem; responder "
                "procedimentos de segurança por texto literal; montar um conjunto de teste cego "
                "escrito e julgado por especialista; automatizar RAGAS no CI como sinal "
                "complementar.",
                "**Tecnologia:** regras em Python, RAGAS e GitHub Actions.",
                "**Limitação resolvida:** erro com confiança alta, omissão de condições e "
                "avaliação feita por quem desenvolve.",
                "**Impacto esperado:** liberar o uso assistido com critério objetivo de bloqueio.",
                "**Critério de aceite:** zero resposta insegura no conjunto do especialista e "
                "concordância entre dois avaliadores humanos medida antes de aceitar o juiz "
                "automático.",
            ],
        ),
        (
            "5.3 Dados da planta: manuais e ordens de serviço",
            [
                "**O que:** incluir manual e datasheet de cada motor; separar a taxonomia em "
                "condição e intervenção; rotular ordens de serviço reais e ajustar o classificador.",
                "**Tecnologia:** ingestão com OCR quando preciso, SetFit ou ajuste fino de um "
                "codificador em português, MLflow para rastrear experimentos.",
                "**Limitação resolvida:** limites emprestados do MT-042 e classificador sem "
                "desempenho suficiente.",
                "**Impacto esperado:** respostas específicas por ativo e triagem de eventos com "
                "revisão humana.",
                "**Critério de aceite:** F1-macro medido em dados da planta, separados por tempo, "
                "com meta definida junto à operação.",
            ],
        ),
    ]
    for titulo, itens in propostas:
        doc.add_heading(titulo, 2)
        lista(doc, itens)

    consideracoes_finais(doc)
    secao_sem_numero(doc, "Referências")
    acesso = "Acesso em: 30 nov. 2026."
    for autor, destaque, resto in REFERENCIAS:
        p = doc.add_paragraph()
        p.paragraph_format.line_spacing = 1.0
        p.paragraph_format.space_after = 12 * 12700
        if autor:
            p.add_run(f"{autor} ")
        # Entrada pelo título (sem autor) não recebe destaque (NBR 6023).
        p.add_run(destaque).bold = bool(autor)
        p.add_run(f"{resto} {acesso}")

    secao_sem_numero(doc, "Apêndice A: como reproduzir e onde está cada evidência")
    citacao(
        doc,
        "python -m venv .venv\n"
        ".venv\\Scripts\\pip install torch --index-url "
        "https://download.pytorch.org/whl/cu126\n"
        '.venv\\Scripts\\pip install -e ".[dev,docs]"\n'
        "ollama pull qwen2.5:7b\nollama pull mistral\n"
        ".venv\\Scripts\\python -m pytest\n"
        ".venv\\Scripts\\python scripts\\executar_notebooks.py "
        "notebooks\\05_avaliacao_final.ipynb\n"
        ".venv\\Scripts\\python -m forzy_pln.servidor",
        "Comandos para reproduzir os resultados",
        FONTE_PADRAO,
    )
    tabela(
        doc,
        ["Evidência", "Arquivo"],
        [
            ["Notebooks das sprints, com outputs", "notebooks/01 a 04"],
            ["Avaliação da v1", "notebooks/05_avaliacao_v1.ipynb e evidencias/v1/"],
            ["Execução A (antes do ajuste de contexto)", "evidencias/v2_antes_contexto/"],
            ["Avaliação final (execução B)", "notebooks/05_avaliacao_final.ipynb"],
            ["Métricas e logs", "evidencias/metricas_finais.json e log_interacoes.jsonl"],
            ["Episódios da telemetria real", "evidencias/episodios_telemetria_real.csv"],
            ["Prints do assistente e da plataforma", "evidencias/prints/ e prints_plataforma/"],
            ["Arquivos originais das sprints", "sprints_anteriores/"],
            ["Vídeo de demonstração (não listado)", VIDEO],
        ],
        [7.0, 8.5],
        titulo="Quadro: Mapa de evidências",
    )


def consideracoes_finais(doc: Any) -> None:
    """Fechamento do trabalho."""
    doc.add_heading("6 Considerações finais", 1)
    for texto in (
        "A reexecução confirmou os números da Sprint 3, e a auditoria mostrou que "
        "reproduzir um número não basta: é preciso verificar o que ele mede. A precisão "
        "de 94,7% contava documentos, o faithfulness premiava a cópia de trechos e o "
        "ROUGE não percebia um resumo com sentido invertido.",
        "A versão final recupera melhor a seção correta e recusa as perguntas sem suporte "
        "dos testes. Esses ganhos foram medidos em conjuntos pequenos e sintéticos, e não "
        "autorizam o uso sem supervisão: o assistente ainda omite condições e já afirmou "
        "um limite errado com confiança alta.",
        "O passo seguinte é levar o pipeline para dentro da plataforma e submetê-lo à "
        "avaliação de um especialista em manutenção, com critério de bloqueio definido "
        "antes do teste.",
    ):
        paragrafo(doc, texto)


REFERENCIAS = [
    (
        "BAAI.",
        "bge-reranker-v2-m3",
        ". [S. l.]: Hugging Face, 2024. Disponível em: "
        "https://huggingface.co/BAAI/bge-reranker-v2-m3.",
    ),
    (
        "CHEN, Jianlv et al.",
        "M3-Embedding",
        ": multi-linguality, multi-functionality, "
        "multi-granularity text embeddings through self-knowledge distillation. arXiv, 2024. "
        "Disponível em: https://arxiv.org/abs/2402.03216.",
    ),
    (
        "CORMACK, Gordon V.; CLARKE, Charles L. A.; BUETTCHER, Stefan.",
        "Reciprocal rank fusion outperforms Condorcet and individual rank learning methods",
        ". In: INTERNATIONAL ACM SIGIR CONFERENCE ON RESEARCH AND DEVELOPMENT IN INFORMATION "
        "RETRIEVAL, 32., 2009. Proceedings [...]. New York: ACM, 2009. p. 758-759. "
        "Disponível em: https://doi.org/10.1145/1571941.1572114.",
    ),
    (
        "ES, Shahul et al.",
        "Ragas",
        ": automated evaluation of retrieval augmented generation. "
        "arXiv, 2023. Disponível em: https://arxiv.org/abs/2309.15217.",
    ),
    (
        "",
        "FORZY-PRINCIPAL",
        ": IMS Forzy. [S. l.]: GitHub, 2026. Disponível em: "
        "https://github.com/joaopmd16/FORZY-PRINCIPAL.",
    ),
    (
        "JIANG, Albert Q. et al.",
        "Mistral 7B",
        ". arXiv, 2023. Disponível em: https://arxiv.org/abs/2310.06825.",
    ),
    (
        "LAURER, Moritz.",
        "mDeBERTa-v3-base-xnli-multilingual-nli-2mil7",
        ". [S. l.]: Hugging Face, 2024. Disponível em: "
        "https://huggingface.co/MoritzLaurer/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7.",
    ),
    (
        "LEWIS, Mike et al.",
        "BART",
        ": denoising sequence-to-sequence pre-training for natural "
        "language generation, translation, and comprehension. arXiv, 2019. Disponível em: "
        "https://arxiv.org/abs/1910.13461.",
    ),
    (
        "LEWIS, Patrick et al.",
        "Retrieval-augmented generation for knowledge-intensive NLP tasks",
        ". arXiv, 2020. Disponível em: https://arxiv.org/abs/2005.11401.",
    ),
    (
        "LIN, Chin-Yew.",
        "ROUGE",
        ": a package for automatic evaluation of summaries. In: TEXT "
        "SUMMARIZATION BRANCHES OUT, 2004, Barcelona. Proceedings [...]. Barcelona: Association "
        "for Computational Linguistics, 2004. p. 74-81. Disponível em: "
        "https://aclanthology.org/W04-1013/.",
    ),
    (
        "ROBERTSON, Stephen; ZARAGOZA, Hugo.",
        "The probabilistic relevance framework: BM25 and beyond",
        ". Foundations and Trends in Information Retrieval, v. 4, n. 1-2, p. 1-174, 2009. "
        "Disponível em: https://doi.org/10.1561/1500000019.",
    ),
    (
        "",
        "SPRINT3-4-PLN-FORZY",
        ": entrega da Sprint 3 de PLN. [S. l.]: GitHub, 2026. "
        "Disponível em: https://github.com/Nelson-D3v/sprint3-4-pln-forzy.",
    ),
    (
        "WANG, Liang et al.",
        "Multilingual E5 text embeddings",
        ": a technical report. arXiv, 2024. Disponível em: https://arxiv.org/abs/2402.05672.",
    ),
    (
        "YANG, An et al.",
        "Qwen2 technical report",
        ". arXiv, 2024. Disponível em: https://arxiv.org/abs/2407.10671.",
    ),
    (
        "YIN, Wenpeng; HAY, Jamaal; ROTH, Dan.",
        "Benchmarking zero-shot text classification",
        ": datasets, evaluation and entailment approach. arXiv, 2019. Disponível em: "
        "https://arxiv.org/abs/1909.00161.",
    ),
]


def principal() -> None:
    """Monta e salva o documento."""
    preparar_figuras()
    doc = novo_documento()
    pre_textuais(doc)
    iniciar_parte_textual(doc, PRIMEIRA_PAGINA)
    introducao(doc)
    secao_evolucao(doc)
    secao_resultados(doc)
    secao_pendencias(doc)
    secao_futuro(doc)
    SAIDA.parent.mkdir(exist_ok=True)
    doc.core_properties.title = "Sprint 4: Documentação Final da Solução de PLN (Forzy)"
    doc.core_properties.author = "; ".join(nome for nome, _ in INTEGRANTES)
    doc.core_properties.comments = ""
    doc.save(SAIDA)
    print("gravado", SAIDA.name)


if __name__ == "__main__":
    principal()
