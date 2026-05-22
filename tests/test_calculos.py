"""
Bateria de casos-teste com gabarito (padrao-ouro de confiabilidade).

Estes testes travam o comportamento do engine deterministico. Em producao,
adicione casos reais conferidos contra o PJe-Calc (calculadora oficial da
Justica do Trabalho) -- e o seu padrao-ouro. Rode: pytest -q
"""
from decimal import Decimal

from engine import calculos


def test_saldo_salario():
    r = calculos.saldo_salario(Decimal("3000.00"), 20)
    assert r.valor == Decimal("2000.00")  # 3000/30*20


def test_aviso_previo_teto_90():
    # 30 + 3*25 = 105 -> teto 90 dias
    r = calculos.aviso_previo_indenizado(Decimal("3000.00"), 25)
    assert r.valor == Decimal("9000.00")  # 3000/30*90


def test_aviso_previo_proporcional():
    # 3 anos -> 30 + 9 = 39 dias
    r = calculos.aviso_previo_indenizado(Decimal("3000.00"), 3)
    assert r.valor == Decimal("3900.00")  # 3000/30*39


def test_decimo_terceiro():
    r = calculos.decimo_terceiro_proporcional(Decimal("3000.00"), 11)
    assert r.valor == Decimal("2750.00")  # 3000/12*11


def test_ferias_mais_um_terco():
    r = calculos.ferias_proporcionais(Decimal("3000.00"), 12)
    # base 3000 + 1/3 (1000) = 4000
    assert r.valor == Decimal("4000.00")


def test_fgts_mais_multa_40():
    r = calculos.fgts_mais_multa(Decimal("8640.00"), Decimal("0.40"))
    # FGTS 8% = 691.20 ; multa 40% sobre o DEPOSITO (691.20) = 276.48 ; total 967.68
    assert r.reflexos["fgts_8pct"] == Decimal("691.20")
    assert r.reflexos["multa_rescisoria"] == Decimal("276.48")
    assert r.valor == Decimal("967.68")


def test_fgts_audita_planilha_real():
    # Gabarito real: calculos da reclamada, proc. 0011825-58.2024.5.15.0065.
    # Linha "FGTS 8%" bruto = 6.228,32 ; "MULTA SOBRE FGTS 20%" bruto = 1.245,66.
    base = Decimal("77854.00")  # base cujo 8% = 6228.32
    r = calculos.fgts_mais_multa(base, Decimal("0.20"))
    assert r.reflexos["fgts_8pct"] == Decimal("6228.32")
    assert r.reflexos["multa_rescisoria"] == Decimal("1245.66")


def test_horas_extras_com_dsr():
    # salario 2200, divisor 220 -> hora 10; adicional 50%; 10 HE
    # HE = 10 * 1.5 * 10 = 150 ; DSR = 150/25*5 = 30 ; total 180
    r = calculos.horas_extras(
        salario_base=Decimal("2200.00"),
        divisor=220,
        quantidade_horas=Decimal("10"),
        competencia_iso="2025-03-01",
        adicional=Decimal("0.50"),
    )
    assert r.reflexos["horas_extras"] == Decimal("150.00")
    assert r.reflexos["dsr"] == Decimal("30.00")
    assert r.valor == Decimal("180.00")


def test_correcao_selic_acumulada():
    # 1000 * (1.01 * 1.0099 * 1.0096) sobre jan-mar/2025
    r = calculos.correcao_selic(Decimal("1000.00"), "2025-01-01", "2025-03-01")
    assert r.valor == Decimal("1029.79")
