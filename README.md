[![Documentação](https://img.shields.io/badge/Documenta%C3%A7%C3%A3o-PDF%20ABNT-1F4E79)](docs/Documentacao_Final_PLN_Forzy.pdf)
[![Entregáveis](https://img.shields.io/badge/Entreg%C3%A1veis-onde%20est%C3%A3o-555555)](#entregáveis-da-sprint-4)
[![Quick Start](https://img.shields.io/badge/Quick%20Start-rodar%20local-555555)](#quick-start)
[![Evidências](https://img.shields.io/badge/Evid%C3%AAncias-capturas%20de%20tela-555555)](evidencias/prints)
[![Notebooks](https://img.shields.io/badge/Notebooks-executados-555555)](#notebooks)

# `IMS Forzy PLN: Alertas, Classificação de Eventos e Assistente RAG`

> Camada de Processamento de Linguagem Natural de um digital-twin para manutenção preditiva de motores elétricos industriais. Gera alertas em português a partir de dados de sensor, classifica eventos e responde perguntas técnicas com base em documentos, citando a fonte e recusando quando não há suporte. O modelo de linguagem roda localmente. Sprint 4 de Processamento de Linguagem Natural, desafio Forzy (empresa Promon), FIAP 2026.

---

## `Integrantes`

| Nome | RM |
|---|---|
| Arthur Baptista dos Santos | 565346 |
| João Pedro de Moura Dutra Franco | 561738 |
| Nelson Félix Neto | 565603 |

Inteligência Artificial · FIAP

---

## `Tecnologias`

![Python](https://img.shields.io/badge/Python-3.10+-blue?logo=python&logoColor=white)
![PyTorch](https://img.shields.io/badge/PyTorch-CUDA-EE4C2C?logo=pytorch&logoColor=white)
![Transformers](https://img.shields.io/badge/Transformers-NLI%20e%20zero--shot-FFD21E?logo=huggingface&logoColor=black)
![Embeddings](https://img.shields.io/badge/Embeddings-multilingual--e5--base-4B5563)
![Reranker](https://img.shields.io/badge/Re--ranker-bge--reranker--v2--m3-4B5563)
![BM25](https://img.shields.io/badge/Busca-BM25%20%2B%20RRF-4B5563)
![Ollama](https://img.shields.io/badge/Ollama-qwen2.5%3A7b-000000)
![scikit-learn](https://img.shields.io/badge/scikit--learn-avalia%C3%A7%C3%A3o-F7931E?logo=scikitlearn&logoColor=white)
![pandas](https://img.shields.io/badge/pandas-dados-150458?logo=pandas&logoColor=white)
![Pytest](https://img.shields.io/badge/pytest-60%20testes-0A9EDC?logo=pytest&logoColor=white)

---

## `O que faz`

- **Alertas em linguagem natural**: modelos de texto por severidade, com verificação de que o texto confere com o registro do sensor
- **Telemetria real**: 7.183 amostras da Forzy viram 66 episódios de alarme, cada um com arquivo e linhas de origem
- **Classificação de eventos**: zero-shot e few-shot comparados sob o mesmo protocolo
- **Assistente com RAG**: busca híbrida com re-ranking, escopo por ativo, citação de fonte e abstenção
- **Salvaguardas em código**: ativo inexistente, faixas numéricas, número sem lastro e limite emprestado de outro motor são tratados fora do modelo de linguagem

> **Atenção:** não é um sistema de segurança e não substitui um profissional habilitado. O assistente **ainda pode errar com confiança alta**. Confira a fonte antes de qualquer intervenção. Os alertas dos motores MT são **simulados**.

### Resultados

| Avaliação | Sprint 3 (agosto) | Versão final |
|---|---|---|
| Seção correta em 1º lugar, 22 perguntas inéditas do teste 1 | 0,55 | 1,00 (IC95 de 0,85 a 1,00) |
| Fatos obrigatórios corretos no teste 2, em duas execuções | 0,52 | 0,91 a 0,95 |
| Perguntas sem suporte recusadas no teste 2 | 0 de 8 | 8 de 8 |
| Recusa indevida no teste 2 | 0 de 22 | 1 de 22 |
| Resumos de alerta fiéis ao dado | 19 de 20 | 20 de 20 |
| Picos de telemetria rastreáveis ao CSV | não havia | 66 de 66 |

O [teste 2](data/avaliacao/rag_teste2_inedito.json) foi versionado antes das mudanças da versão final. Os conjuntos são pequenos, sintéticos e foram escritos por quem também ajustou o sistema. **Não houve avaliação por especialista ou operador.**

---

## `Entregáveis da Sprint 4`

A página indicada é o número impresso no [PDF](docs/Documentacao_Final_PLN_Forzy.pdf) (também em [DOCX](docs/Documentacao_Final_PLN_Forzy.docx)).

| # | Item pedido | No PDF | No repositório |
|---|---|---|---|
| 1 | O que avançou da Sprint 3 até a apresentação final | Seção 2, p. 9 | [`sprints_anteriores/sprint3/`](sprints_anteriores/sprint3) · [notebook de alertas](notebooks/03_sprint3_alertas.ipynb) · [notebook do RAG](notebooks/04_sprint3_rag_assistente.ipynb) |
| 2 | Diferenciais e resultados da solução | Seção 3, p. 15 | [avaliação final](notebooks/05_avaliacao_final.ipynb) · [métricas](evidencias/metricas_finais.json) · [log de interações](evidencias/log_interacoes.jsonl) |
| 2 | Demonstração com cenários de falha | Seção 3.7, p. 20 | [capturas](evidencias/prints) · [respostas literais](evidencias/prints/interacoes_dos_prints.json) |
| 3 | Pendências, limitações e motivos | Seção 4, p. 25 | [Limitações](#limitações) |
| 3 | Casos de alucinação ou recuperação incorreta | Seção 4.3, p. 27 | [avaliação da v1](notebooks/05_avaliacao_v1.ipynb) · [antes do ajuste de contexto](evidencias/v2_antes_contexto) |
| 4 | Proposta de evolução futura | Seção 5, p. 29 | no PDF |
| Extra | Como reproduzir e mapa de evidências | Apêndice A, p. 34 | [Quick Start](#quick-start) |

---

## `Arquitetura`

```mermaid
flowchart LR
    T["Telemetria real IO-Link"] --> E["Episódios de alarme com rastro"]
    A["Alertas simulados da Sprint 3"] --> C["Contexto por ativo"]
    E --> C
    Q["Pergunta e ativo"] --> H["Busca híbrida: e5 e BM25"]
    K["Manuais e guia da plataforma"] --> H
    H --> R{"Re-ranking e abstenção"}
    R -- "sem suporte" --> S["Recusa e encaminhamento"]
    R -- "com suporte" --> F["Faixas calculadas em código"]
    F --> L["LLM local (Ollama)"]
    C --> L
    L --> V["Verificação de citações e números"]
    V --> O["Resposta com fontes, avisos e confiança"]
```

A versão em figura, como aparece no PDF, está em [`evidencias/figuras/arquitetura.png`](evidencias/figuras/arquitetura.png).

---

## `Notebooks`

| Notebook | Sprint | Sobre os outputs |
|---|---|---|
| [`01_sprint1_corpus`](notebooks/01_sprint1_corpus.ipynb) | 1 | Execução original no Colab (depende do Google Drive) |
| [`02_sprint2_busca_semantica`](notebooks/02_sprint2_busca_semantica.ipynb) | 2 | Execução original no Colab |
| [`03_sprint3_alertas`](notebooks/03_sprint3_alertas.ipynb) | 3 | **Reexecutado**, com comentários |
| [`04_sprint3_rag_assistente`](notebooks/04_sprint3_rag_assistente.ipynb) | 3 | **Reexecutado**, com comentários |
| [`05_avaliacao_v1`](notebooks/05_avaliacao_v1.ipynb) | 4 | Registro da primeira versão avaliada |
| [`05_avaliacao_final`](notebooks/05_avaliacao_final.ipynb) | 4 | Gera os números do documento |

Os avisos de bibliotecas (stderr) foram removidos dos outputs.

---

## `Estrutura`

| Caminho | Conteúdo |
|---|---|
| [`forzy_pln/`](forzy_pln) | Pacote Python: [alertas](forzy_pln/alertas.py), [sensores](forzy_pln/sensores.py), [classificação](forzy_pln/classificacao.py), [recuperação](forzy_pln/recuperacao.py), [faixas](forzy_pln/faixas.py), [assistente](forzy_pln/assistente.py) e [servidor](forzy_pln/servidor.py) |
| [`data/base_conhecimento/`](data/base_conhecimento) | Documentos do RAG |
| [`data/avaliacao/`](data/avaliacao) | Perguntas de calibração, desenvolvimento e teste |
| [`data/sensores/`](data/sensores) | Telemetria real da Forzy |
| [`notebooks/`](notebooks) | Notebooks das quatro etapas |
| [`evidencias/`](evidencias) | [Métricas](evidencias/metricas_finais.json), [capturas](evidencias/prints), [telas da plataforma](evidencias/prints_plataforma) e [episódios](evidencias/episodios_telemetria_real.csv) |
| [`sprints_anteriores/`](sprints_anteriores) | Arquivos originais das Sprints [1](sprints_anteriores/sprint1), [2](sprints_anteriores/sprint2) e [3](sprints_anteriores/sprint3) |
| [`scripts/`](scripts) | Execução de notebooks, capturas, figuras e geração do documento |
| [`tests/`](tests) | Testes automatizados |
| [`docs/`](docs) | Documento final em PDF e DOCX |

---

## `Quick Start`

Pré-requisitos: [Git](https://git-scm.com), [Python 3.10+](https://www.python.org/downloads/) (testado em 3.13), [Ollama](https://ollama.com) e, na prática, uma GPU NVIDIA (testado em RTX 4050 de 6 GB, no Windows).

```powershell
git clone https://github.com/Arthur-Baptista-dos-Santos/Sprint-2-NLP-2-SEMESTRE-2026-.git forzy-pln
cd forzy-pln

python -m venv .venv
.venv\Scripts\activate

pip install torch --index-url https://download.pytorch.org/whl/cu126
pip install -e ".[dev]"
ollama pull qwen2.5:7b

python -m forzy_pln.servidor
```

Abrir <http://127.0.0.1:8765>. Nenhuma chave de API é necessária. Na primeira execução, os modelos de busca são baixados do Hugging Face. Sem o Ollama, o assistente funciona em modo extrativo e identifica isso na resposta.

---

## `Testes e reprodução`

```powershell
python -m pytest
python -m ruff check .
python -m mypy forzy_pln
```

| Comando | Reproduz | Precisa de |
|---|---|---|
| `python -m pytest` | 60 testes, sem modelos e sem rede externa | dependências de desenvolvimento |
| `python scripts/executar_notebooks.py notebooks/05_avaliacao_final.ipynb` | todas as métricas (cerca de 40 min) | GPU, Ollama com `qwen2.5:7b` e `mistral`, histórico do git |
| `python scripts/capturar_demo.py` | capturas do assistente | Microsoft Edge, Playwright e Ollama |
| `python scripts/gerar_figura.py` | figura de arquitetura | Pillow |
| `python scripts/gerar_documento.py` | o documento no formato ABNT | `pip install -e ".[docs]"` |
| `scripts/exportar_pdf.ps1` | o PDF | Microsoft Word |

O modelo de linguagem não é totalmente reprodutível, mesmo com temperatura zero: espere variações de alguns pontos.

---

## `Limitações`

- O RAG **não** está integrado à plataforma web; o assistente dela não consulta documentos
- Há manual detalhado de um único motor, e a base tem 22 trechos
- O classificador de eventos (F1-macro 0,64 no teste inédito) não está pronto para uso
- Em uma execução, o assistente afirmou um limite errado (+30 °C em vez de +20 °C) com confiança alta
- Respostas sobre procedimentos podem omitir passos ou condições
- A telemetria real vem de uma única sessão, sem rótulos de falha
- Sem GPU, o re-ranking fica lento demais para uso interativo; a execução no Colab não foi verificada
- Não houve avaliação com RAGAS nem varredura de segurança dinâmica (DAST)

Lista completa, com o motivo de cada pendência, na seção 4 do [PDF](docs/Documentacao_Final_PLN_Forzy.pdf).

---

## `Repositórios relacionados`

| Repositório | Relação com este projeto |
|---|---|
| [`sprint1-nlp-forzy`](https://github.com/Arthur-Baptista-dos-Santos/sprint1-nlp-forzy) | Sprint 1: corpus de ativos e glossário técnico |
| [`sprint2-nlp-forzy`](https://github.com/Arthur-Baptista-dos-Santos/sprint2-nlp-forzy) | Sprint 2: busca semântica de ativos com FAISS |
| [`sprint3-4-pln-forzy`](https://github.com/Nelson-D3v/sprint3-4-pln-forzy) | Sprint 3: alertas, RAG e assistente, usados como linha de base |
| [`FORZY-PRINCIPAL`](https://github.com/joaopmd16/FORZY-PRINCIPAL) | Plataforma IMS Forzy e origem da telemetria |
| [`Sprint-2-GEN-AI-2-SEMESTRE-2026-`](https://github.com/Arthur-Baptista-dos-Santos/Sprint-2-GEN-AI-2-SEMESTRE-2026-) | Entrega de IA generativa do mesmo desafio |

---

## `Conceitos aplicados`

- **`RAG`**: busca por significado e por palavras, combinadas por RRF e reordenadas por um cross-encoder
- **`Abstenção`**: o assistente declara a falta de informação em vez de completar a lacuna
- **`Cálculo fora do modelo`**: comparação de valores com faixas é feita em código testado
- **`Rastreabilidade`**: cada alerta de telemetria aponta o arquivo e as linhas de origem
- **`Avaliação versionada`**: testes congelados em commit antes das mudanças que avaliam
- **`Ablação`**: o código de agosto roda com e sem o mesmo LLM, para separar a origem do ganho

---

## `Uso`

Projeto acadêmico, para uso educacional.

---

## `Autor do repositório`

**Arthur Baptista dos Santos**
RM 565346 · Inteligência Artificial · FIAP

[![LinkedIn](https://img.shields.io/badge/LinkedIn-Arthur%20Baptista-0077B5?logo=linkedin)](https://linkedin.com/in/arthur-baptista-dos-santos)
[![GitHub](https://img.shields.io/badge/GitHub-Arthur--Baptista--dos--Santos-181717?logo=github)](https://github.com/Arthur-Baptista-dos-Santos)
