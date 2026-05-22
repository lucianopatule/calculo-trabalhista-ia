# Cálculo Trabalhista — Time de Agentes (Claude Agent SDK)

Time de agentes de IA, em runtime, que analisa e calcula causas trabalhistas.
Construído sobre o **`claude-agent-sdk`** (Python), padrão *orchestrator–worker*.

## ⚠️ Regra de ouro

**Agentes orquestram e raciocinam; quem faz conta é código determinístico.**
Nenhum agente LLM calcula uma verba "de cabeça". Todo valor monetário vem de uma
tool `mcp__calc__*`, que roda em [`engine/calculos.py`](engine/calculos.py) com
`Decimal` e devolve **valor + memória de cálculo + versão dos parâmetros**.

## Arquitetura

```
ORQUESTRADOR (opus) ── delega ──┐
  Extrator (sonnet)  doc tools  │  pdfplumber/OCR -> JSON canônico (Pydantic)
  [Gate 1 humano]               │  conferência antes de calcular
  Calculista (sonnet) mcp__calc │  monta ordem de cálculo, CHAMA tools
  Revisor (opus)     +mcp__calc │  sanidade + flag de teses (não altera)
  [Gate 2 humano]               │  decisão de tese controvertida
  Redator (sonnet)   Read/Write │  relatório + memória + planilha/PDF
                                 ▼
        Tools determinísticas (MCP in-process 'calc')  <- fonte da verdade
```

Menor privilégio: o Extrator não tem as tools de cálculo; o Calculista não tem
`Read`/`Write`. Isso é o que impede um agente de "encurtar caminho" e alucinar.

## Estrutura

| Caminho | Papel |
|---|---|
| [engine/calculos.py](engine/calculos.py) | Engine determinístico (Decimal). **Sem LLM.** |
| [config/parametros.py](config/parametros.py) | Parâmetros normativos versionados por competência |
| [extracao/esquema.py](extracao/esquema.py) | Esquema canônico em Pydantic (contrato validado na fronteira) |
| [extracao/documentos.py](extracao/documentos.py) | Ingestão determinística: pdfplumber + OCR (Tesseract) gracioso |
| [tools/extracao_tools.py](tools/extracao_tools.py) | MCP server `doc`: `ler_documento` + `validar_canonico` |
| [tools/mcp_calc.py](tools/mcp_calc.py) | MCP server in-process `calc`; wrappers `@tool` sobre o engine |
| [tools/gates.py](tools/gates.py) | MCP server `gate`; Gate 1 (conferência) e Gate 2 (tese), bloqueantes |
| [agentes/subagentes.py](agentes/subagentes.py) | `AgentDefinition` + prompts definitivos + `allowed_tools` |
| [main.py](main.py) | Orquestrador (`ClaudeAgentOptions` + `query`) + fluxo com gates |
| [tests/test_calculos.py](tests/test_calculos.py) | Gabarito do engine (conferir contra PJe-Calc) |
| [tests/test_wiring.py](tests/test_wiring.py) | Smoke test de fiação (menor privilégio, servidores, agentes) |

## Rodar

```powershell
pip install -r requirements.txt
$env:ANTHROPIC_API_KEY = "sk-ant-..."
pytest -q            # valida o engine (não gasta API)
python main.py       # roda o time de agentes em um caso de exemplo
```

## O que ainda é stub (próximos passos)

- **Extração real**: OCR (Tesseract) / parser de holerite e ponto + extração
  estruturada por LLM. Hoje o Extrator só tem `Read`/`Grep`.
- **Canal dos gates**: a *lógica* dos gates (1 e 2) está pronta e é bloqueante;
  só o canal de I/O humano é o terminal (`_perguntar_humano` em `tools/gates.py`).
  Troque essa função por uma chamada à sua UI/fila de aprovação.
- **Parâmetros**: `config/parametros.py` tem placeholders — ligue a fontes
  oficiais (tabela SELIC do BC, salário mínimo, CCT da categoria).
- **Verbas**: faltam insalubridade/periculosidade (como cenário/tese) e o motor
  completo de juros (regimes ADC 58/59, EC 113, Lei 14.905/2024 por período).
