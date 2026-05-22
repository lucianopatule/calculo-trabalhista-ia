"""
Gates de human-in-the-loop como tools dedicadas (MCP in-process 'gate').

Por que tools, e nao so um callback can_use_tool: promover o gate a uma tool
explicita permite (a) renderizar os dados para o humano, (b) BLOQUEAR o fluxo
do orquestrador ate a resposta, e (c) deixar a decisao registrada/auditavel.

- confirmar_extracao -> GATE 1 (obrigatorio): conferencia dos dados ANTES de calcular.
- decidir_tese       -> GATE 2 (condicional): escolha de tese controvertida.

A interacao humana esta isolada em _perguntar_humano(): no scaffold e o terminal;
em producao, troque por uma chamada a sua UI / fila de aprovacao. input() roda em
executor para nao travar o event loop.
"""
from __future__ import annotations

import asyncio
import json
import os

from claude_agent_sdk import create_sdk_mcp_server, tool


def auto_aprovar() -> bool:
    """Modo de teste NAO-interativo (CI / run desacompanhado): GATE_AUTO_APROVAR=1.

    Default desligado. Quando ligado, os gates auto-aprovam (Gate 1) e escolhem a
    1a opcao (Gate 2), para permitir um run end-to-end sem terminal interativo.
    NUNCA use em producao -- e o oposto do proposito do gate.
    """
    return os.environ.get("GATE_AUTO_APROVAR") == "1"


async def _perguntar_humano(prompt: str) -> str:
    """Ponto unico de I/O humano -- substitua por sua UI em producao."""
    loop = asyncio.get_event_loop()
    resposta = await loop.run_in_executor(None, input, prompt)
    return resposta.strip()


def _pretty(dados) -> str:
    try:
        obj = dados if isinstance(dados, (dict, list)) else json.loads(dados)
        return json.dumps(obj, indent=2, ensure_ascii=False)
    except (json.JSONDecodeError, TypeError):
        return str(dados)


def _resp(payload: dict) -> dict:
    return {"content": [{"type": "text", "text": json.dumps(payload, ensure_ascii=False)}]}


@tool(
    "confirmar_extracao",
    "GATE 1 (OBRIGATORIO). Apresenta os dados canonicos extraidos para conferencia "
    "humana e BLOQUEIA ate aprovacao. Chame logo apos o Extrator e ANTES do Calculista. "
    "Se retornar status 'correcoes_necessarias', devolva ao Extrator com as observacoes "
    "e NAO prossiga para o calculo.",
    {"dados_canonicos_json": str},
)
async def confirmar_extracao(args):
    print("\n" + "=" * 60)
    print("GATE 1 — CONFERÊNCIA DOS DADOS EXTRAÍDOS (bloqueante)")
    print("=" * 60)
    print(_pretty(args.get("dados_canonicos_json", "")))
    print("-" * 60)
    if auto_aprovar():
        print("[GATE 1] AUTO-APROVADO (GATE_AUTO_APROVAR=1)")
        return _resp({"status": "aprovado"})
    resp = await _perguntar_humano(
        "[GATE 1] Aprovar estes dados para cálculo? "
        "(s = aprovar / digite as correções necessárias): "
    )
    if resp.lower() in ("s", "sim", "y", "ok"):
        return _resp({"status": "aprovado"})
    return _resp({"status": "correcoes_necessarias", "observacoes": resp})


@tool(
    "decidir_tese",
    "GATE 2 (condicional). Apresenta uma tese controvertida e suas opcoes ao advogado e "
    "retorna a escolha (id + rotulo). Chame quando o Revisor sinalizar uma tese (ex.: base "
    "de calculo da insalubridade). opcoes_json: lista de objetos {id, rotulo, descricao}.",
    {"descricao": str, "opcoes_json": str},
)
async def decidir_tese(args):
    try:
        opcoes = json.loads(args["opcoes_json"])
        assert isinstance(opcoes, list) and opcoes
    except (json.JSONDecodeError, AssertionError, KeyError):
        return {
            "content": [{"type": "text", "text": json.dumps({"erro": "opcoes_json invalido"}, ensure_ascii=False)}],
            "is_error": True,
        }

    print("\n" + "=" * 60)
    print("GATE 2 — DECISÃO DE TESE CONTROVERTIDA (bloqueante)")
    print("=" * 60)
    print(args.get("descricao", ""))
    for i, op in enumerate(opcoes, 1):
        print(f"  [{i}] {op.get('rotulo', op.get('id', '?'))} — {op.get('descricao', '')}")
    print("-" * 60)

    if auto_aprovar():
        print(f"[GATE 2] AUTO-ESCOLHA da opção [1] (GATE_AUTO_APROVAR=1)")
        return _resp({"status": "decidido", "escolha": opcoes[0]})

    escolha = None
    while escolha is None:
        resp = await _perguntar_humano(f"[GATE 2] Escolha (1-{len(opcoes)}): ")
        if resp.isdigit() and 1 <= int(resp) <= len(opcoes):
            escolha = opcoes[int(resp) - 1]
        else:
            print("Opção inválida.")
    return _resp({"status": "decidido", "escolha": escolha})


TOOLS = [confirmar_extracao, decidir_tese]

servidor_gate = create_sdk_mcp_server(name="gate", version="1.0.0", tools=TOOLS)

NOMES_QUALIFICADOS = [
    "mcp__gate__confirmar_extracao",
    "mcp__gate__decidir_tese",
]
