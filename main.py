"""
Orquestrador do time de calculo trabalhista (Claude Agent SDK, Python).

Padrao orchestrator-worker: o loop principal (opus) recebe o caso, planeja e
delega aos subagentes, intercalando os gates de human-in-the-loop:

  Extrator -> [GATE 1: confirmar_extracao] -> Calculista -> Revisor
           -> [GATE 2: decidir_tese, se houver] -> Redator

A aritmetica roda 100% nas tools deterministicas do servidor MCP 'calc'.
Os gates sao tools do servidor MCP 'gate' que BLOQUEIAM aguardando o humano.

Pre-requisitos:
  pip install -r requirements.txt
  set ANTHROPIC_API_KEY=sk-ant-...   (Windows)  /  export ... (Linux)

Rode:  python main.py
"""
from __future__ import annotations

import asyncio
import sys

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    ResultMessage,
    TextBlock,
    query,
)

from agentes.subagentes import AGENTES
from tools.extracao_tools import NOMES_QUALIFICADOS as DOC_TOOLS, servidor_doc
from tools.gates import NOMES_QUALIFICADOS as GATE_TOOLS, auto_aprovar, servidor_gate
from tools.mcp_calc import NOMES_QUALIFICADOS as CALC_TOOLS, servidor_calc

# Tools de extracao + calculo + gates + dispatch de subagentes + leitura/escrita.
ALLOWED_TOOLS = [
    *DOC_TOOLS,    # mcp__doc__*
    *CALC_TOOLS,   # mcp__calc__*
    *GATE_TOOLS,   # mcp__gate__*
    "Read",
    "Write",
    "Glob",
    "Grep",
    "Task",   # dispatch de subagentes (nome em versoes recentes)
    "Agent",  # alias em algumas versoes do SDK
]

ORQUESTRADOR_PROMPT = (
    "Voce e o ORQUESTRADOR de um time que analisa e calcula causas trabalhistas.\n\n"
    "REGRA DE OURO inviolavel: agentes orquestram e raciocinam; quem faz conta e "
    "codigo. Nenhum valor monetario pode ser inventado por um modelo — todo numero "
    "vem de uma tool mcp__calc__*. Voce mesmo nao calcula nada.\n\n"
    "FLUXO OBRIGATORIO (nao pule etapas, nao reordene):\n"
    "1. Delegue ao subagente 'extrator' para obter o JSON canonico do caso.\n"
    "2. GATE 1 — chame a tool mcp__gate__confirmar_extracao passando o JSON canonico. "
    "   Ela BLOQUEIA ate o humano aprovar. Se retornar 'correcoes_necessarias', "
    "   devolva ao 'extrator' com as observacoes e repita o Gate 1. NAO calcule "
    "   enquanto o Gate 1 nao retornar 'aprovado'.\n"
    "3. Com os dados aprovados, delegue ao 'calculista' para calcular as verbas via tools.\n"
    "4. Delegue ao 'revisor' para a sanidade e a deteccao de teses controvertidas.\n"
    "5. GATE 2 — para CADA tese sinalizada pelo revisor, chame mcp__gate__decidir_tese "
    "   (descricao + opcoes). Repasse a escolha ao calculista para refazer o calculo "
    "   daquela verba sob a tese decidida.\n"
    "6. Delegue ao 'redator' para o relatorio final + memoria de calculo.\n\n"
    "Ao final, consolide e cite sempre a versao dos parametros usada. Se faltar dado "
    "essencial e o Gate 1 nao puder ser aprovado, pare e explique o que falta."
)


async def gate_escrita(tool_name: str, input_data: dict, context):
    """Guardrail secundario: aprovacao da gravacao de arquivos pelo Redator.

    Os gates de fluxo (1 e 2) sao tools dedicadas; este callback cobre apenas a
    acao colateral de gravar em disco. Em producao, troque o input() pela sua UI.
    """
    if tool_name == "Write":
        print(f"\n[GATE-WRITE] Gravar arquivo: {input_data.get('file_path', '?')}")
        if not auto_aprovar():
            loop = asyncio.get_event_loop()
            resp = (await loop.run_in_executor(None, input, "[GATE-WRITE] Aprovar? (s/N) ")).strip().lower()
            if resp not in ("s", "sim", "y"):
                return {"behavior": "deny", "message": "Gravação negada pelo advogado."}
    return {"behavior": "allow", "updatedInput": input_data}


def build_options() -> ClaudeAgentOptions:
    return ClaudeAgentOptions(
        model="opus",  # orquestrador raciocina; subagentes tem modelo proprio
        system_prompt=ORQUESTRADOR_PROMPT,
        mcp_servers={"doc": servidor_doc, "calc": servidor_calc, "gate": servidor_gate},
        allowed_tools=ALLOWED_TOOLS,
        agents=AGENTES,
        can_use_tool=gate_escrita,
        permission_mode="default",
        setting_sources=None,  # ignora settings do ambiente; config 100% no codigo
    )


async def _prompt_stream(texto: str):
    """Streaming input: exigido pelo SDK quando ha can_use_tool configurado."""
    yield {"type": "user", "message": {"role": "user", "content": texto}}


async def processar_caso(instrucao: str) -> None:
    options = build_options()
    async for message in query(prompt=_prompt_stream(instrucao), options=options):
        if isinstance(message, AssistantMessage):
            for block in message.content:
                if isinstance(block, TextBlock):
                    print(block.text, end="", flush=True)
        elif isinstance(message, ResultMessage):
            print(f"\n\n--- fim --- custo: US$ {message.total_cost_usd}")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        # Run sobre um documento real: python main.py "C:\\caminho\\arquivo.pdf"
        caminho = sys.argv[1]
        caso = (
            f"Audite esta causa trabalhista a partir do documento '{caminho}'.\n"
            f"Siga o fluxo obrigatorio: 1) Extrator usa mcp__doc__ler_documento('{caminho}') "
            f"e produz o JSON canonico validado; 2) Gate 1; 3) Calculista recalcula via "
            f"tools as verbas que o engine suporta (saldo, aviso, 13o, ferias+1/3, "
            f"FGTS+multa, horas extras, correcao SELIC); 4) Revisor confere e sinaliza "
            f"teses; 5) Redator gera a memoria de calculo. Se o documento for uma planilha "
            f"da parte contraria, APONTE divergencias entre o recalculo e os valores dela."
        )
    else:
        # Caso de exemplo (sem documento):
        caso = (
            "Calcule a rescisao: dispensa sem justa causa. Salario mensal R$ 3.000,00, "
            "admissao 2023-02-10, demissao 2026-03-20 (3 anos completos), 20 dias "
            "trabalhados no mes da rescisao, 11 avos de 13 e ferias. Base de FGTS "
            "acumulada R$ 8.640,00, multa de 40%. Comece pelo plano e siga o fluxo "
            "obrigatorio, incluindo o Gate 1 antes de qualquer calculo."
        )
    asyncio.run(processar_caso(caso))
