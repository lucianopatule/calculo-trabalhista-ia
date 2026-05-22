"""
Engine deterministico de calculo trabalhista.

PRINCIPIO: aqui NAO ha LLM. Toda funcao e pura, usa Decimal (nunca float),
politica de arredondamento explicita e devolve um ResultadoCalculo com a
memoria de calculo e a versao dos parametros usada -- para ser auditavel e
reproduzivel meses depois.

Os agentes de IA chamam estas funcoes via tools; jamais inventam um numero.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, ROUND_HALF_UP

from config import parametros

CENTAVO = Decimal("0.01")


def _q(v: Decimal) -> Decimal:
    """Arredonda para centavos (ROUND_HALF_UP -- convencao trabalhista)."""
    return v.quantize(CENTAVO, rounding=ROUND_HALF_UP)


@dataclass
class ResultadoCalculo:
    verba: str
    valor: Decimal
    memoria: str
    parametros_versao: str = parametros.VERSAO_PARAMETROS
    reflexos: dict[str, Decimal] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "verba": self.verba,
            "valor": str(self.valor),
            "memoria": self.memoria,
            "parametros_versao": self.parametros_versao,
            "reflexos": {k: str(v) for k, v in self.reflexos.items()},
        }


# --------------------------------------------------------------------------
# Verbas rescisorias (camada 1)
# --------------------------------------------------------------------------

def saldo_salario(salario_mensal: Decimal, dias_trabalhados: int) -> ResultadoCalculo:
    valor = _q(salario_mensal / Decimal(30) * Decimal(dias_trabalhados))
    return ResultadoCalculo(
        "saldo_salario",
        valor,
        f"({salario_mensal}/30) * {dias_trabalhados} dias = {valor}",
    )


def aviso_previo_indenizado(salario_mensal: Decimal, anos_completos: int) -> ResultadoCalculo:
    """Lei 12.506/2011: 30 dias + 3 dias por ano completo, teto 90 dias."""
    dias = min(30 + 3 * anos_completos, 90)
    valor = _q(salario_mensal / Decimal(30) * Decimal(dias))
    return ResultadoCalculo(
        "aviso_previo_indenizado",
        valor,
        f"30 + 3*{anos_completos} = {dias} dias (teto 90); "
        f"({salario_mensal}/30)*{dias} = {valor}",
    )


def decimo_terceiro_proporcional(salario_mensal: Decimal, meses: int) -> ResultadoCalculo:
    """Fracao >= 15 dias conta mes cheio; 'meses' ja deve vir arredondado."""
    valor = _q(salario_mensal / Decimal(12) * Decimal(meses))
    return ResultadoCalculo(
        "13_proporcional",
        valor,
        f"({salario_mensal}/12) * {meses}/12 avos = {valor}",
    )


def ferias_proporcionais(salario_mensal: Decimal, meses: int) -> ResultadoCalculo:
    """Ferias proporcionais + 1/3 constitucional."""
    base = salario_mensal / Decimal(12) * Decimal(meses)
    um_terco = base / Decimal(3)
    valor = _q(base + um_terco)
    return ResultadoCalculo(
        "ferias_proporcionais",
        valor,
        f"base ({salario_mensal}/12*{meses}) = {_q(base)} + 1/3 ({_q(um_terco)}) = {valor}",
    )


def fgts_mais_multa(
    base_remuneratoria: Decimal, percentual_multa: Decimal
) -> ResultadoCalculo:
    """FGTS 8% sobre a base remuneratoria + multa rescisoria sobre o DEPOSITO.

    A multa (0.40 dispensa s/ justa causa, 0.20 acordo 484-A, 0 demissao) incide
    sobre o deposito de FGTS (8% da base), NAO sobre a base remuneratoria.
    Para rescisao completa, base_remuneratoria deve ser o montante cujo 8% gera o
    saldo da conta vinculada. (Modelagem confirmada contra planilha real:
    proc. 0011825-58.2024.5.15.0065 -> 8%=6.228,32; multa 20%=1.245,66.)
    """
    deposito = _q(base_remuneratoria * Decimal("0.08"))
    multa = _q(deposito * percentual_multa)
    valor = _q(deposito + multa)
    return ResultadoCalculo(
        "fgts_mais_multa",
        valor,
        f"FGTS 8% de {base_remuneratoria} = {deposito}; "
        f"multa {percentual_multa} sobre deposito {deposito} = {multa}; total = {valor}",
        reflexos={"fgts_8pct": deposito, "multa_rescisoria": multa},
    )


# --------------------------------------------------------------------------
# Verbas complexas (camada 2) -- com reflexos
# --------------------------------------------------------------------------

def horas_extras(
    salario_base: Decimal,
    divisor: int,
    quantidade_horas: Decimal,
    competencia_iso: str,
    adicional: Decimal | None = None,
    dias_uteis: int = 25,
    domingos_feriados: int = 5,
) -> ResultadoCalculo:
    """Horas extras + reflexo em DSR (Sumula 172 TST).

    valor_hora = salario_base / divisor
    he = valor_hora * (1 + adicional) * quantidade_horas
    DSR = he / dias_uteis * domingos_feriados
    """
    competencia = date.fromisoformat(competencia_iso)
    if adicional is None:
        adicional = parametros.adicional_he_minimo(competencia)

    valor_hora = salario_base / Decimal(divisor)
    he = valor_hora * (Decimal("1") + adicional) * quantidade_horas
    dsr = he / Decimal(dias_uteis) * Decimal(domingos_feriados)
    he_q, dsr_q = _q(he), _q(dsr)
    valor = _q(he_q + dsr_q)
    return ResultadoCalculo(
        "horas_extras",
        valor,
        f"hora=({salario_base}/{divisor})={_q(valor_hora)}; "
        f"HE={_q(valor_hora)}*(1+{adicional})*{quantidade_horas}={he_q}; "
        f"DSR={he_q}/{dias_uteis}*{domingos_feriados}={dsr_q}; total={valor}",
        reflexos={"horas_extras": he_q, "dsr": dsr_q},
    )


def adicional_noturno(
    salario_base: Decimal,
    divisor: int,
    horas_noturnas: Decimal,
    competencia_iso: str,
    percentual: Decimal | None = None,
) -> ResultadoCalculo:
    """Adicional noturno (CLT art. 73). 'horas_noturnas' ja deve vir convertido
    em horas reduzidas (52min30s) pela camada de extracao/ponto."""
    competencia = date.fromisoformat(competencia_iso)
    if percentual is None:
        percentual = parametros.adicional_noturno(competencia)
    valor_hora = salario_base / Decimal(divisor)
    valor = _q(valor_hora * percentual * horas_noturnas)
    return ResultadoCalculo(
        "adicional_noturno",
        valor,
        f"hora=({salario_base}/{divisor})={_q(valor_hora)}; "
        f"adic={_q(valor_hora)}*{percentual}*{horas_noturnas}h={valor}",
    )


# --------------------------------------------------------------------------
# Atualizacao monetaria (camada 3)
# --------------------------------------------------------------------------

def correcao_selic(
    valor_original: Decimal, competencia_inicio_iso: str, competencia_fim_iso: str
) -> ResultadoCalculo:
    inicio = date.fromisoformat(competencia_inicio_iso)
    fim = date.fromisoformat(competencia_fim_iso)
    fator, trilha = parametros.fator_selic(inicio, fim)
    valor = _q(valor_original * fator)
    return ResultadoCalculo(
        "correcao_selic",
        valor,
        f"{valor_original} * fator {fator.quantize(Decimal('0.000001'))} "
        f"[{trilha}] = {valor}",
    )
