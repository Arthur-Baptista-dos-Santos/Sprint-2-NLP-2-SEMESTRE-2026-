"use strict";
// Todo texto dinâmico entra por textContent: nada vindo do modelo é interpretado como HTML.

const seletor = document.getElementById("ativo");
const lista = document.getElementById("contexto");
const conversa = document.getElementById("conversa");
const formulario = document.getElementById("formulario");
const campo = document.getElementById("pergunta");
const botao = document.getElementById("enviar");
let contextos = {};

function criar(tag, classe, texto) {
  const no = document.createElement(tag);
  if (classe) no.className = classe;
  if (texto !== undefined) no.textContent = texto;
  return no;
}

function mostrarContexto() {
  const linhas = (contextos[seletor.value] || "").split("\n");
  lista.replaceChildren(...linhas.map((l) => criar("li", "", l.replace(/^- /, ""))));
  conversa.replaceChildren();
}

function mostrarResposta(r) {
  const bloco = criar("article", r.absteve ? "resposta recusa" : "resposta");
  const selos = criar("div", "selos");
  selos.append(
    criar("span", "selo " + r.confianca, "confiança " + r.confianca),
    criar("span", "selo", r.absteve ? "abstenção: " + r.motivo : r.modelo),
    criar("span", "selo", "score do topo " + r.score_topo.toFixed(3)),
  );
  bloco.append(criar("p", "texto", r.texto), selos);
  for (const v of r.verificacoes) bloco.append(criar("p", "faixa", "Verificação do sistema: " + v));
  for (const aviso of r.avisos) bloco.append(criar("p", "aviso", aviso));
  for (const fonte of r.fontes.filter((f) => f.citada)) {
    const detalhe = criar("details");
    detalhe.append(
      criar("summary", "", `[${fonte.ref}] ${fonte.id}`),
      criar("p", "", fonte.texto),
    );
    bloco.append(detalhe);
  }
  conversa.append(bloco);
  bloco.scrollIntoView({ block: "end" });
}

formulario.addEventListener("submit", async (evento) => {
  evento.preventDefault();
  const pergunta = campo.value.trim();
  if (!pergunta) return;
  conversa.append(criar("article", "pergunta", pergunta));
  campo.value = "";
  botao.disabled = true;
  botao.textContent = "Consultando…";
  try {
    const retorno = await fetch("/api/perguntar", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ pergunta, ativo: seletor.value }),
    });
    if (!retorno.ok) throw new Error("HTTP " + retorno.status);
    mostrarResposta(await retorno.json());
  } catch (erro) {
    conversa.append(criar("article", "resposta recusa", "Falha na consulta: " + erro.message));
  } finally {
    botao.disabled = false;
    botao.textContent = "Perguntar";
  }
});

seletor.addEventListener("change", mostrarContexto);

(async () => {
  contextos = await (await fetch("/api/ativos")).json();
  for (const ativo of Object.keys(contextos).sort()) {
    seletor.append(criar("option", "", ativo));
  }
  seletor.value = "MT-042";
  mostrarContexto();
})();
