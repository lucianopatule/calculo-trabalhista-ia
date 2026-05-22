# CLAUDE.md — Contexto do projeto (lido pelo Claude Code)

## O que é

Time de agentes de IA (runtime) que **analisa e calcula causas trabalhistas**,
sobre o **`claude-agent-sdk`** (Python), padrão *orchestrator–worker*.

## ⚠️ Regra de ouro (inviolável)

**Agentes orquestram e raciocinam; quem faz conta é código determinístico.**
Nenhum agente LLM calcula uma verba "de cabeça" — todo valor monetário vem de uma
tool `mcp__calc__*` (engine em [engine/calculos.py](engine/calculos.py), `Decimal`,
com memória de cálculo e versão dos parâmetros). É o que torna o resultado auditável.

## Estrutura

| Caminho | Papel |
|---|---|
| [engine/calculos.py](engine/calculos.py) | Engine determinístico (Decimal). **Sem LLM.** |
| [config/parametros.py](config/parametros.py) | Parâmetros normativos versionados por competência (placeholders) |
| [extracao/esquema.py](extracao/esquema.py) | Esquema canônico em Pydantic (contrato validado na fronteira) |
| [extracao/documentos.py](extracao/documentos.py) | Ingestão: pdfplumber + OCR (Tesseract) opcional |
| [tools/mcp_calc.py](tools/mcp_calc.py) | MCP `calc` — tools de cálculo |
| [tools/extracao_tools.py](tools/extracao_tools.py) | MCP `doc` — ler_documento + validar_canonico |
| [tools/gates.py](tools/gates.py) | MCP `gate` — Gate 1 (conferência) e Gate 2 (tese), bloqueantes |
| [agentes/subagentes.py](agentes/subagentes.py) | `AgentDefinition` + prompts + menor privilégio |
| [main.py](main.py) | Orquestrador (`ClaudeAgentOptions` + `query`) |

Fluxo: Extrator → **Gate 1** → Calculista → Revisor → **Gate 2** → Redator.

## Como rodar

```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...      # ou usa a auth do CLI `claude`
pytest -q                                # valida o engine (não gasta API)
python main.py                           # roda o time (caso de exemplo)
python main.py "caminho/holerite.pdf"    # roda sobre um documento
```

Modo de teste não-interativo (auto-aprova gates): `GATE_AUTO_APROVAR=1`.

## Convenções

- **Nenhum número sem tool** (regra de ouro acima).
- **Menor privilégio**: o Extrator não tem tools de cálculo; o Calculista não tem Read/Write.
- **Schema-first**: o JSON canônico é validado em Pydantic antes de seguir para o cálculo.
- **Nada de PII no repo**: dados de causas (PDFs, `.PJC`) ficam fora do versionamento (ver `.gitignore`).
- **Parâmetros** (SELIC/salário mínimo/CCT) são placeholders — ligar a fonte oficial antes de produção.
