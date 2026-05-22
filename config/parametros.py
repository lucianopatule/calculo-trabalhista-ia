"""
Parametros normativos versionados por vigencia.

REGRA: nada de aliquota/indice cravado em codigo de calculo. Toda variavel
normativa (salario minimo, SELIC, adicional minimo) e uma serie temporal
buscada por competencia. Quando o STF/uma lei muda um indice, publica-se uma
nova faixa de vigencia aqui -- os calculos antigos permanecem reproduziveis.

Os valores abaixo sao PLACEHOLDERS para o scaffold. Substitua por fonte oficial
(IN RFB / tabela SELIC do BC / CCT da categoria) antes de usar em producao.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

VERSAO_PARAMETROS = "2026-05"  # carimbada em todo resultado de calculo


@dataclass(frozen=True)
class Faixa:
    inicio: date
    fim: date | None  # None = vigente
    valor: Decimal


# --- Salario minimo nacional (placeholder) -------------------------------
SALARIO_MINIMO: list[Faixa] = [
    Faixa(date(2024, 1, 1), date(2024, 12, 31), Decimal("1412.00")),
    Faixa(date(2025, 1, 1), date(2025, 12, 31), Decimal("1518.00")),
    Faixa(date(2026, 1, 1), None, Decimal("1630.00")),  # PLACEHOLDER
]

# --- Adicional minimo de hora extra (CF art. 7 XVI = 50%) ----------------
# CCT pode elevar; quando houver, sobrepor via config do cliente.
ADICIONAL_HE_MINIMO: list[Faixa] = [
    Faixa(date(2000, 1, 1), None, Decimal("0.50")),
]

# --- Adicional noturno urbano (CLT art. 73 = 20%) ------------------------
ADICIONAL_NOTURNO: list[Faixa] = [
    Faixa(date(2000, 1, 1), None, Decimal("0.20")),
]

# --- SELIC mensal por competencia (placeholder) --------------------------
# chave = primeiro dia da competencia; valor = taxa do mes (fracao).
SELIC_MENSAL: dict[date, Decimal] = {
    date(2025, 1, 1): Decimal("0.0100"),
    date(2025, 2, 1): Decimal("0.0099"),
    date(2025, 3, 1): Decimal("0.0096"),
    date(2026, 1, 1): Decimal("0.0089"),  # PLACEHOLDER
}


def _buscar_faixa(faixas: list[Faixa], competencia: date) -> Decimal:
    for f in faixas:
        if f.inicio <= competencia and (f.fim is None or competencia <= f.fim):
            return f.valor
    raise ValueError(
        f"Sem parametro vigente para a competencia {competencia.isoformat()}"
    )


def salario_minimo(competencia: date) -> Decimal:
    return _buscar_faixa(SALARIO_MINIMO, competencia)


def adicional_he_minimo(competencia: date) -> Decimal:
    return _buscar_faixa(ADICIONAL_HE_MINIMO, competencia)


def adicional_noturno(competencia: date) -> Decimal:
    return _buscar_faixa(ADICIONAL_NOTURNO, competencia)


def fator_selic(inicio: date, fim: date) -> tuple[Decimal, str]:
    """Fator de correcao acumulado entre duas competencias (inclusive).

    Retorna (fator, trilha) -- a trilha lista cada competencia/taxa usada,
    para a memoria de calculo. Levanta se faltar competencia na serie.
    """
    fator = Decimal("1")
    trilha: list[str] = []
    comp = date(inicio.year, inicio.month, 1)
    fim_comp = date(fim.year, fim.month, 1)
    while comp <= fim_comp:
        taxa = SELIC_MENSAL.get(comp)
        if taxa is None:
            raise ValueError(
                f"SELIC ausente para competencia {comp.isoformat()} -- "
                "atualize config/parametros.py"
            )
        fator *= Decimal("1") + taxa
        trilha.append(f"{comp.isoformat()}: +{taxa}")
        comp = date(comp.year + 1, 1, 1) if comp.month == 12 else date(comp.year, comp.month + 1, 1)
    return fator, "; ".join(trilha)
