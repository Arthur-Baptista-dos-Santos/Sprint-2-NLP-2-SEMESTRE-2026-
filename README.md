# Forzy · PLN para o digital-twin de motores elétricos industriais

**Sprint 4: Documentação Final da Solução PLN** · Challenge FIAP / Forzy · 2026

| Integrante | RM |
|---|---|
| Arthur Baptista dos Santos | 565346 |
| João Pedro de Moura Dutra Franco | 561738 |
| Nelson Félix Neto | 565603 |

## Comece por aqui

| Entrega pedida | Onde está |
|---|---|
| **Documento final** (os quatro entregáveis) | [PDF](docs/Documentacao_Final_PLN_Forzy.pdf) · [DOCX](docs/Documentacao_Final_PLN_Forzy.docx) |
| **Notebooks das sprints**, com outputs | [`notebooks/`](notebooks/) |
| **Evidências**: métricas, logs e prints | [`evidencias/`](evidencias/) |
| **Demonstração** em sequência de prints | [`evidencias/prints/`](evidencias/prints/) |
| Arquivos originais das Sprints 1, 2 e 3 | [`sprints_anteriores/`](sprints_anteriores/) |

## Propósito

Gerar alertas em português a partir de dados de sensor, classificar eventos operacionais e
responder perguntas de manutenção **com base em documentos**, citando a fonte e recusando
quando não há suporte.

## Resultados

Teste 2: 30 perguntas versionadas antes das mudanças da versão final.

| Indicador | Sprint 3 (agosto) | Versão final |
|---|---|---|
| Seção correta em 1º lugar (22 perguntas inéditas do teste 1) | 0,55 | 1,00 (IC95 de 0,85 a 1,00) |
| Fatos obrigatórios corretos (duas execuções) | 0,52 | 0,91 a 0,95 |
| Perguntas sem suporte recusadas | 0/8 | 8/8 |
| Recusa indevida | 0/22 | 1/22 |
| Resumos de alerta factualmente fiéis | 19/20 | 20/20 |
| Picos de telemetria real rastreáveis ao CSV | não havia | 66/66 |

Os conjuntos são pequenos, sintéticos e foram escritos por quem também ajustou o sistema.
**Não é uma avaliação com especialista ou com operadores.**

### O que não está resolvido

- O RAG **não** está integrado à plataforma web (o assistente dela não consulta documentos).
- Só um motor tem manual detalhado; os alertas dos motores MT são simulados.
- O classificador de eventos (F1-macro 0,64 no teste inédito) não está pronto para uso.
- O assistente ainda pode errar **com confiança alta** e omitir condições de um procedimento.
  Confira a fonte antes de qualquer intervenção. Os casos estão na seção 3.3 do documento.

## Início rápido

Pré-requisitos: Windows ou Linux, Python 3.10+, [Ollama](https://ollama.com) e, na prática,
uma GPU NVIDIA (testado em RTX 4050 de 6 GB com Python 3.13).

```powershell
python -m venv .venv
.venv\Scripts\pip install torch --index-url https://download.pytorch.org/whl/cu126
.venv\Scripts\pip install -e ".[dev]"
ollama pull qwen2.5:7b
```

```powershell
.venv\Scripts\python -m pytest
```

```powershell
.venv\Scripts\python -m forzy_pln.servidor
```

Depois do último comando, abra `http://127.0.0.1:8765`. Na primeira execução, os modelos de
busca são baixados do Hugging Face.

Para refazer a avaliação completa (cerca de 40 minutos; requer também `ollama pull mistral`
e o histórico do git):

```powershell
.venv\Scripts\python scripts\executar_notebooks.py notebooks\05_avaliacao_final.ipynb
```

O LLM não é totalmente reprodutível mesmo com temperatura zero: espere variações de alguns
pontos.

## Arquitetura

![Arquitetura](evidencias/figuras/arquitetura.png)

| Caminho | Conteúdo |
|---|---|
| `forzy_pln/alertas.py` | Resumos de alerta e verificador de fidelidade |
| `forzy_pln/sensores.py` | Telemetria real, episódios de alarme e rastro até a linha do CSV |
| `forzy_pln/classificacao.py` | Classificadores comparados |
| `forzy_pln/base.py`, `recuperacao.py` | Chunking, escopo por ativo, e5 + BM25 + cross-encoder |
| `forzy_pln/faixas.py` | Comparação de valores com os limites documentados |
| `forzy_pln/assistente.py` | Abstenção, prompt, memória e verificações |
| `forzy_pln/servidor.py`, `web/` | Interface local de demonstração |
| `data/avaliacao/` | Conjuntos de desenvolvimento, calibração e teste |
| `tests/` | Testes sem modelos e sem rede externa |

## Notebooks

| Notebook | Sobre os outputs |
|---|---|
| `01_sprint1_corpus` | Execução original no Colab (depende do Google Drive) |
| `02_sprint2_busca_semantica` | Execução original no Colab |
| `03_sprint3_alertas` | **Reexecutado** nesta consolidação, com comentários |
| `04_sprint3_rag_assistente` | **Reexecutado** nesta consolidação, com comentários |
| `05_avaliacao_v1` | Registro da primeira versão avaliada |
| `05_avaliacao_final` | Gera os números do documento final |

Nos notebooks, os avisos de bibliotecas (stderr) foram removidos dos outputs.

## Origem do material

- Entrega da Sprint 3: [Nelson-D3v/sprint3-4-pln-forzy](https://github.com/Nelson-D3v/sprint3-4-pln-forzy).
- Plataforma IMS Forzy e telemetria: [joaopmd16/FORZY-PRINCIPAL](https://github.com/joaopmd16/FORZY-PRINCIPAL).
  As capturas em `evidencias/prints_plataforma/` mostram a plataforma com dados simulados.

Projeto acadêmico, para uso educacional.
