"""
Esquema canonico do caso (contrato Extrator -> Calculista), validado por Pydantic.

E a fronteira "schema-first": o Extrator produz este JSON, valida via a tool
mcp__doc__validar_canonico, e so entao o caso segue para o Gate 1 / Calculista.
Falhar aqui (cedo) e melhor do que propagar dado inconsistente para o calculo.

Valores monetarios sao Decimal (aceitam string "0.00"); datas em ISO.
"""
from __future__ import annotations

import json
from datetime import date
from decimal import Decimal
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator


class Confianca(str, Enum):
    alta = "alta"
    baixa = "baixa"


class Motivo(str, Enum):
    dispensa_sem_justa_causa = "dispensa_sem_justa_causa"
    pedido_demissao = "pedido_demissao"
    acordo_484A = "acordo_484A"
    justa_causa = "justa_causa"


class _Base(BaseModel):
    model_config = ConfigDict(extra="forbid")  # estrito na fronteira


class Remuneracao(_Base):
    competencia: date
    salario_base: Decimal = Field(ge=0)
    divisor: int = Field(default=220, gt=0)
    confianca: Confianca = Confianca.alta
    fonte: str | None = None


class HoraExtra(_Base):
    competencia: date
    quantidade: Decimal = Field(ge=0)
    adicional: Decimal | None = Field(default=None, ge=0)  # None = minimo legal vigente
    confianca: Confianca = Confianca.alta


class Noturno(_Base):
    competencia: date
    horas_reduzidas: Decimal = Field(ge=0)  # ja convertidas (52min30s)
    confianca: Confianca = Confianca.alta


class Jornada(_Base):
    horas_extras: list[HoraExtra] = Field(default_factory=list)
    noturno: list[Noturno] = Field(default_factory=list)


class Contrato(_Base):
    admissao: date
    demissao: date
    motivo: Motivo
    anos_completos: int = Field(ge=0)
    meses_avos_13: int = Field(ge=0, le=12)
    meses_avos_ferias: int = Field(ge=0, le=12)
    dias_trabalhados_mes_rescisao: int = Field(ge=0, le=31)

    @model_validator(mode="after")
    def _datas_coerentes(self):
        if self.demissao < self.admissao:
            raise ValueError("demissao anterior a admissao")
        return self


class Fgts(_Base):
    base_acumulada: Decimal = Field(ge=0)
    percentual_multa: Decimal = Field(ge=0, le=1)  # 0.40 / 0.20 / 0.00


class Caso(_Base):
    contrato: Contrato
    remuneracao: list[Remuneracao] = Field(min_length=1)
    jornada: Jornada = Field(default_factory=Jornada)
    fgts: Fgts
    campos_incertos: list[str] = Field(default_factory=list)


def validar(canonico_json: str | dict) -> dict:
    """Valida o JSON canonico. Retorna dict serializavel:

    - {"status": "valido", "normalizado": {...}}        -> objeto normalizado (datas ISO, Decimais como string)
    - {"status": "invalido", "erros": ["campo: msg"]}   -> lista de erros legiveis
    """
    try:
        data = json.loads(canonico_json) if isinstance(canonico_json, str) else canonico_json
    except json.JSONDecodeError as e:
        return {"status": "invalido", "erros": [f"JSON malformado: {e}"]}

    try:
        caso = Caso.model_validate(data)
    except ValidationError as e:
        erros = [
            f"{'.'.join(str(p) for p in err['loc'])}: {err['msg']}" for err in e.errors()
        ]
        return {"status": "invalido", "erros": erros}

    return {"status": "valido", "normalizado": caso.model_dump(mode="json")}
