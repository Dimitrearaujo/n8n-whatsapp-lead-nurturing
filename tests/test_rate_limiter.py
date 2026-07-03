import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def _fresh_state_path():
    tmp_dir = tempfile.mkdtemp()
    return str(Path(tmp_dir) / "rate_limits.json")


def test_can_send_dentro_do_limite():
    os.environ["RATE_LIMITER_STATE"] = _fresh_state_path()
    import importlib
    from app import rate_limiter
    importlib.reload(rate_limiter)

    assert rate_limiter.can_send("whatsapp") is True


def test_record_send_incrementa_e_bloqueia_no_limite():
    os.environ["RATE_LIMITER_STATE"] = _fresh_state_path()
    import importlib
    from app import rate_limiter
    importlib.reload(rate_limiter)

    rate_limiter.DEFAULT_LIMITS["whatsapp"] = 2
    for _ in range(2):
        assert rate_limiter.can_send("whatsapp") is True
        rate_limiter.record_send("whatsapp")

    assert rate_limiter.can_send("whatsapp") is False


def test_get_status_reflete_envios():
    os.environ["RATE_LIMITER_STATE"] = _fresh_state_path()
    import importlib
    from app import rate_limiter
    importlib.reload(rate_limiter)

    rate_limiter.record_send("whatsapp")
    rate_limiter.record_send("whatsapp")
    status = rate_limiter.get_status()

    assert status["channels"]["whatsapp"]["sent_today"] == 2
    assert status["channels"]["whatsapp"]["remaining"] == status["channels"]["whatsapp"]["limit"] - 2


def test_get_delay_dentro_do_range_esperado():
    from app import rate_limiter

    delay = rate_limiter.get_delay("whatsapp")
    lo, hi = rate_limiter.DELAY_RANGES["whatsapp"]
    assert lo <= delay <= hi


def test_canal_desconhecido_permite_por_seguranca():
    os.environ["RATE_LIMITER_STATE"] = _fresh_state_path()
    import importlib
    from app import rate_limiter
    importlib.reload(rate_limiter)

    assert rate_limiter.can_send("sms") is True


def test_workflow_json_e_valido_e_tem_nodes_essenciais():
    workflow_path = Path(__file__).resolve().parents[1] / "workflows" / "whatsapp-lead-nurturing.json"
    data = json.loads(workflow_path.read_text(encoding="utf-8"))

    node_names = {node["name"] for node in data["nodes"]}
    assert "Webhook — Novo Lead" in node_names
    assert "Rate Limiter — Pode Enviar?" in node_names
    assert "Enviar WhatsApp (Evolution API)" in node_names
    assert len(data["nodes"]) >= 8
    assert "connections" in data
