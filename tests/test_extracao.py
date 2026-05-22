"""
Testes da camada de extracao: validacao Pydantic do esquema canonico e
ingestao de documentos (texto + degradacao graciosa). Pula limpo se as
dependencias ainda nao estiverem instaladas.
"""
import pytest

pytest.importorskip("pydantic")

from extracao import esquema  # noqa: E402

CASO_VALIDO = {
    "contrato": {
        "admissao": "2023-02-10",
        "demissao": "2026-03-20",
        "motivo": "dispensa_sem_justa_causa",
        "anos_completos": 3,
        "meses_avos_13": 11,
        "meses_avos_ferias": 11,
        "dias_trabalhados_mes_rescisao": 20,
    },
    "remuneracao": [
        {"competencia": "2026-03-01", "salario_base": "3000.00", "divisor": 220, "confianca": "alta"}
    ],
    "fgts": {"base_acumulada": "8640.00", "percentual_multa": "0.40"},
}


def test_caso_valido():
    r = esquema.validar(CASO_VALIDO)
    assert r["status"] == "valido"
    # Decimal serializado como string no modo JSON
    assert r["normalizado"]["fgts"]["base_acumulada"] == "8640.00"


def test_json_malformado():
    r = esquema.validar("{nao e json}")
    assert r["status"] == "invalido"
    assert any("malformado" in e.lower() for e in r["erros"])


def test_motivo_invalido():
    caso = {**CASO_VALIDO, "contrato": {**CASO_VALIDO["contrato"], "motivo": "qualquer"}}
    r = esquema.validar(caso)
    assert r["status"] == "invalido"


def test_demissao_antes_da_admissao():
    caso = {**CASO_VALIDO, "contrato": {**CASO_VALIDO["contrato"], "demissao": "2022-01-01"}}
    r = esquema.validar(caso)
    assert r["status"] == "invalido"
    assert any("admissao" in e.lower() for e in r["erros"])


def test_remuneracao_obrigatoria():
    caso = {**CASO_VALIDO, "remuneracao": []}
    r = esquema.validar(caso)
    assert r["status"] == "invalido"


def test_campo_extra_rejeitado():
    caso = {**CASO_VALIDO, "campo_inventado": 1}
    r = esquema.validar(caso)
    assert r["status"] == "invalido"


def test_ingestao_texto(tmp_path):
    from extracao import documentos

    f = tmp_path / "holerite.txt"
    f.write_text("Salario base: 3000,00", encoding="utf-8")
    r = documentos.extrair_texto(str(f))
    assert r["metodo"] == "texto"
    assert "3000,00" in r["texto"]


def test_ingestao_arquivo_inexistente():
    from extracao import documentos

    with pytest.raises(FileNotFoundError):
        documentos.extrair_texto("nao_existe.pdf")
