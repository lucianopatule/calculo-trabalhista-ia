"""
Smoke test de fiacao do time de agentes (sem chamar a API).

Valida que ClaudeAgentOptions monta com os 2 servidores MCP, os 4 subagentes e
que o principio de menor privilegio esta intacto. Pula limpo se o
claude-agent-sdk ainda nao estiver instalado.
"""
import pytest

pytest.importorskip("claude_agent_sdk")


def test_options_montam_com_servidores_e_agentes():
    import main

    opts = main.build_options()
    assert set(opts.mcp_servers.keys()) == {"doc", "calc", "gate"}
    assert set(opts.agents.keys()) == {"extrator", "calculista", "revisor", "redator"}
    # tools de extracao, gates e calculo precisam estar no allow-list da raiz
    assert "mcp__doc__ler_documento" in opts.allowed_tools
    assert "mcp__gate__confirmar_extracao" in opts.allowed_tools
    assert "mcp__calc__horas_extras" in opts.allowed_tools


def test_menor_privilegio_dos_subagentes():
    from agentes.subagentes import AGENTES

    # Extrator: leitura + ingestao/validacao (doc), mas NENHUMA tool de calculo
    extrator_tools = AGENTES["extrator"].tools or []
    assert not any(t.startswith("mcp__calc__") for t in extrator_tools)
    assert "mcp__doc__ler_documento" in extrator_tools
    assert "mcp__doc__validar_canonico" in extrator_tools
    assert "Write" not in extrator_tools

    # Calculista: so tools de calculo, sem Read/Write/Bash
    calc_tools = AGENTES["calculista"].tools or []
    assert calc_tools and all(t.startswith("mcp__calc__") for t in calc_tools)

    # nenhum subagente pode despachar outro subagente
    for ag in AGENTES.values():
        assert "Agent" not in (ag.tools or [])
        assert "Task" not in (ag.tools or [])
