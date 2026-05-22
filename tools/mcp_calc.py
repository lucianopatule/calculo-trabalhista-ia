"""
MCP server in-process com as tools determinísticas de cálculo.

Cada tool e um wrapper FINO sobre engine/calculos.py: converte os args (que
chegam como str/float do modelo) para Decimal, chama a funcao pura e devolve
JSON com valor + memoria + versao dos parametros. O LLM recebe o numero pronto;
nunca calcula.

Nome qualificado no allowed_tools: mcp__calc__<nome_da_tool>.
"""
from __future__ import annotations

import json
from decimal import Decimal, InvalidOperation

from claude_agent_sdk import create_sdk_mcp_server, tool

from engine import calculos


def _dec(v) -> Decimal:
    """Converte entrada do modelo para Decimal de forma defensiva.

    Aceita str ("1518.00") ou numero; rejeita o que nao for conversivel para
    falhar cedo em vez de propagar lixo para o calculo.
    """
    try:
        return Decimal(str(v))
    except (InvalidOperation, ValueError) as e:
        raise ValueError(f"valor monetario invalido: {v!r}") from e


def _ok(resultado: calculos.ResultadoCalculo) -> dict:
    return {"content": [{"type": "text", "text": json.dumps(resultado.to_dict(), ensure_ascii=False)}]}


def _erro(msg: str) -> dict:
    return {"content": [{"type": "text", "text": json.dumps({"erro": msg}, ensure_ascii=False)}], "is_error": True}


@tool(
    "saldo_salario",
    "Calcula o saldo de salario (dias trabalhados no mes de rescisao).",
    {"salario_mensal": str, "dias_trabalhados": int},
)
async def saldo_salario(args):
    try:
        return _ok(calculos.saldo_salario(_dec(args["salario_mensal"]), int(args["dias_trabalhados"])))
    except Exception as e:  # noqa: BLE001
        return _erro(str(e))


@tool(
    "aviso_previo_indenizado",
    "Aviso previo indenizado proporcional (Lei 12.506/2011: 30 + 3/ano, teto 90 dias).",
    {"salario_mensal": str, "anos_completos": int},
)
async def aviso_previo_indenizado(args):
    try:
        return _ok(calculos.aviso_previo_indenizado(_dec(args["salario_mensal"]), int(args["anos_completos"])))
    except Exception as e:  # noqa: BLE001
        return _erro(str(e))


@tool(
    "decimo_terceiro_proporcional",
    "13o salario proporcional. 'meses' = avos (fracao >=15 dias conta mes cheio).",
    {"salario_mensal": str, "meses": int},
)
async def decimo_terceiro_proporcional(args):
    try:
        return _ok(calculos.decimo_terceiro_proporcional(_dec(args["salario_mensal"]), int(args["meses"])))
    except Exception as e:  # noqa: BLE001
        return _erro(str(e))


@tool(
    "ferias_proporcionais",
    "Ferias proporcionais + 1/3 constitucional. 'meses' = avos.",
    {"salario_mensal": str, "meses": int},
)
async def ferias_proporcionais(args):
    try:
        return _ok(calculos.ferias_proporcionais(_dec(args["salario_mensal"]), int(args["meses"])))
    except Exception as e:  # noqa: BLE001
        return _erro(str(e))


@tool(
    "fgts_mais_multa",
    "FGTS 8% sobre a base remuneratoria + multa rescisoria sobre o DEPOSITO (8% da base). "
    "percentual_multa: 0.40 dispensa s/ justa causa, 0.20 acordo (484-A), 0 pedido de demissao.",
    {"base_remuneratoria": str, "percentual_multa": str},
)
async def fgts_mais_multa(args):
    try:
        return _ok(calculos.fgts_mais_multa(_dec(args["base_remuneratoria"]), _dec(args["percentual_multa"])))
    except Exception as e:  # noqa: BLE001
        return _erro(str(e))


@tool(
    "horas_extras",
    "Horas extras + reflexo em DSR (Sumula 172). adicional opcional (default = minimo legal vigente na competencia). competencia no formato YYYY-MM-DD.",
    {
        "salario_base": str,
        "divisor": int,
        "quantidade_horas": str,
        "competencia_iso": str,
        "adicional": str,
        "dias_uteis": int,
        "domingos_feriados": int,
    },
)
async def horas_extras(args):
    try:
        adicional = _dec(args["adicional"]) if args.get("adicional") not in (None, "") else None
        return _ok(
            calculos.horas_extras(
                salario_base=_dec(args["salario_base"]),
                divisor=int(args["divisor"]),
                quantidade_horas=_dec(args["quantidade_horas"]),
                competencia_iso=str(args["competencia_iso"]),
                adicional=adicional,
                dias_uteis=int(args.get("dias_uteis", 25)),
                domingos_feriados=int(args.get("domingos_feriados", 5)),
            )
        )
    except Exception as e:  # noqa: BLE001
        return _erro(str(e))


@tool(
    "adicional_noturno",
    "Adicional noturno (CLT art. 73). 'horas_noturnas' ja convertido em horas reduzidas (52min30s). percentual opcional (default vigente).",
    {"salario_base": str, "divisor": int, "horas_noturnas": str, "competencia_iso": str, "percentual": str},
)
async def adicional_noturno(args):
    try:
        percentual = _dec(args["percentual"]) if args.get("percentual") not in (None, "") else None
        return _ok(
            calculos.adicional_noturno(
                salario_base=_dec(args["salario_base"]),
                divisor=int(args["divisor"]),
                horas_noturnas=_dec(args["horas_noturnas"]),
                competencia_iso=str(args["competencia_iso"]),
                percentual=percentual,
            )
        )
    except Exception as e:  # noqa: BLE001
        return _erro(str(e))


@tool(
    "correcao_selic",
    "Atualizacao monetaria pela SELIC acumulada entre duas competencias (YYYY-MM-DD).",
    {"valor_original": str, "competencia_inicio_iso": str, "competencia_fim_iso": str},
)
async def correcao_selic(args):
    try:
        return _ok(
            calculos.correcao_selic(
                _dec(args["valor_original"]),
                str(args["competencia_inicio_iso"]),
                str(args["competencia_fim_iso"]),
            )
        )
    except Exception as e:  # noqa: BLE001
        return _erro(str(e))


# Servidor MCP in-process. A chave "calc" usada em ClaudeAgentOptions.mcp_servers
# vira o prefixo: mcp__calc__<tool>.
TOOLS = [
    saldo_salario,
    aviso_previo_indenizado,
    decimo_terceiro_proporcional,
    ferias_proporcionais,
    fgts_mais_multa,
    horas_extras,
    adicional_noturno,
    correcao_selic,
]

servidor_calc = create_sdk_mcp_server(name="calc", version="1.0.0", tools=TOOLS)

# Lista de nomes qualificados -- usada no allowed_tools do calculista/revisor.
# Mantidos como literais (devem espelhar os nomes passados a @tool acima).
NOMES_QUALIFICADOS = [
    "mcp__calc__saldo_salario",
    "mcp__calc__aviso_previo_indenizado",
    "mcp__calc__decimo_terceiro_proporcional",
    "mcp__calc__ferias_proporcionais",
    "mcp__calc__fgts_mais_multa",
    "mcp__calc__horas_extras",
    "mcp__calc__adicional_noturno",
    "mcp__calc__correcao_selic",
]
