"""
MCP server in-process 'doc' -- tools de extracao para o Extrator.

- ler_documento   : ingestao DETERMINISTICA (pdfplumber/OCR). Nao interpreta.
- validar_canonico: validacao Pydantic do JSON canonico (guardrail de fronteira).

A interpretacao do texto bruto -> JSON canonico e feita pelo proprio subagente
Extrator (LLM). Estas tools sao as duas pontas deterministicas: entrada (texto)
e saida (schema). Nome qualificado: mcp__doc__<tool>.
"""
from __future__ import annotations

import json

from claude_agent_sdk import create_sdk_mcp_server, tool

from extracao import documentos, esquema


def _resp(payload: dict, is_error: bool = False) -> dict:
    out = {"content": [{"type": "text", "text": json.dumps(payload, ensure_ascii=False)}]}
    if is_error:
        out["is_error"] = True
    return out


@tool(
    "ler_documento",
    "Le um documento (PDF, imagem ou texto) e devolve o TEXTO BRUTO + metodo de "
    "extracao (pdf_nativo/ocr/texto/misto/vazio) e alertas. Deterministico: nao "
    "interpreta o conteudo. Use 'metodo' e 'alertas' para calibrar a confianca dos "
    "campos que voce extrair desse documento.",
    {"caminho": str},
)
async def ler_documento(args):
    try:
        return _resp(documentos.extrair_texto(str(args["caminho"])))
    except Exception as e:  # noqa: BLE001
        return _resp({"erro": str(e)}, is_error=True)


@tool(
    "validar_canonico",
    "Valida um JSON canonico do caso contra o esquema (Pydantic). Retorna "
    "{status: 'valido', normalizado: {...}} ou {status: 'invalido', erros: [...]}. "
    "Chame SEMPRE antes de devolver o canonico; se invalido, corrija e revalide.",
    {"canonico_json": str},
)
async def validar_canonico(args):
    return _resp(esquema.validar(str(args["canonico_json"])))


TOOLS = [ler_documento, validar_canonico]

servidor_doc = create_sdk_mcp_server(name="doc", version="1.0.0", tools=TOOLS)

NOMES_QUALIFICADOS = [
    "mcp__doc__ler_documento",
    "mcp__doc__validar_canonico",
]
