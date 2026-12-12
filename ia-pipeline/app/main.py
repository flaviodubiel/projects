"""API intermediária: ChatGPT gera um rascunho e o Claude revisa e melhora."""

import logging
import os

import anthropic
import openai
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

load_dotenv()
logging.basicConfig(level=logging.INFO)
log = logging.getLogger("ia-pipeline")

OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-5")
ANTHROPIC_MODEL = os.getenv("ANTHROPIC_MODEL", "claude-opus-5-5")

INSTRUCOES_REVISOR = (
    "Você é um revisor sênior. Recebe o pedido original de um usuário e um rascunho "
    "escrito por outro modelo. Corrija erros, melhore clareza, estrutura e qualidade, "
    "e devolva apenas a versão final melhorada, no mesmo idioma do pedido."
)

app = FastAPI(title="IA Pipeline: ChatGPT -> Claude")


class PedidoEntrada(BaseModel):
    prompt: str = Field(..., min_length=1, max_length=50_000)


class RespostaSaida(BaseModel):
    rascunho_chatgpt: str
    versao_final_claude: str
    modelos: dict[str, str]


def _exigir_chave(nome: str) -> None:
    if not os.getenv(nome):
        raise HTTPException(status_code=500, detail=f"Variável de ambiente {nome} não definida.")


async def gerar_rascunho(prompt: str) -> str:
    """Etapa 1: OpenAI gera o rascunho."""
    _exigir_chave("OPENAI_API_KEY")
    client = openai.AsyncOpenAI()
    try:
        resp = await client.responses.create(model=OPENAI_MODEL, input=prompt)
    except openai.AuthenticationError:
        raise HTTPException(502, "OpenAI: chave de API inválida (OPENAI_API_KEY).")
    except openai.RateLimitError:
        raise HTTPException(429, "OpenAI: limite de uso ou créditos esgotados.")
    except openai.APIConnectionError:
        raise HTTPException(503, "OpenAI: falha de conexão.")
    except openai.APIStatusError as e:
        raise HTTPException(502, f"OpenAI retornou erro {e.status_code}: {e.message}")
    texto = resp.output_text
    if not texto:
        raise HTTPException(502, "OpenAI devolveu uma resposta vazia.")
    return texto


async def revisar_com_claude(prompt: str, rascunho: str) -> str:
    """Etapa 2: Claude revisa e melhora o rascunho."""
    _exigir_chave("ANTHROPIC_API_KEY")
    client = anthropic.AsyncAnthropic()
    conteudo = (
        f"<pedido_original>\n{prompt}\n</pedido_original>\n\n"
        f"<rascunho>\n{rascunho}\n</rascunho>"
    )
    try:
        resp = await client.beta.messages.create(
            model=ANTHROPIC_MODEL,
            max_tokens=16000,
            system=INSTRUCOES_REVISOR,
            output_config={"effort": "medium"},
            # Se o modelo recusar por política, a API tenta outro modelo na mesma chamada.
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            messages=[{"role": "user", "content": conteudo}],
        )
    except anthropic.AuthenticationError:
        raise HTTPException(502, "Anthropic: chave de API inválida (ANTHROPIC_API_KEY).")
    except anthropic.RateLimitError:
        raise HTTPException(429, "Anthropic: limite de uso atingido.")
    except anthropic.APIConnectionError:
        raise HTTPException(503, "Anthropic: falha de conexão.")
    except anthropic.APIStatusError as e:
        raise HTTPException(502, f"Anthropic retornou erro {e.status_code}: {e.message}")

    if resp.stop_reason == "refusal":
        raise HTTPException(422, "Claude recusou revisar este conteúdo.")
    texto = "".join(b.text for b in resp.content if b.type == "text")
    if not texto:
        raise HTTPException(502, "Anthropic devolveu uma resposta vazia.")
    return texto


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@app.post("/processar", response_model=RespostaSaida)
async def processar(pedido: PedidoEntrada) -> RespostaSaida:
    log.info("Etapa 1: gerando rascunho com %s", OPENAI_MODEL)
    rascunho = await gerar_rascunho(pedido.prompt)
    log.info("Etapa 2: revisando com %s", ANTHROPIC_MODEL)
    final = await revisar_com_claude(pedido.prompt, rascunho)
    return RespostaSaida(
        rascunho_chatgpt=rascunho,
        versao_final_claude=final,
        modelos={"rascunho": OPENAI_MODEL, "revisao": ANTHROPIC_MODEL},
    )
