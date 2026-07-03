"""
webhook.py — Servico FastAPI que o workflow n8n chama antes/depois de cada
envio de WhatsApp, para respeitar o limite diario e o ritmo humano de disparo.

Endpoints:
    GET  /status                  -> uso atual de todos os canais
    GET  /can-send/{channel}      -> {"can_send": true|false}
    POST /record-send/{channel}   -> registra 1 envio no canal
    GET  /delay/{channel}         -> delay recomendado (segundos) ate o proximo envio

Rodar local:
    uvicorn app.webhook:app --port 8001
"""

from fastapi import FastAPI, HTTPException

from app.rate_limiter import can_send, get_delay, get_status, record_send

app = FastAPI(title="WhatsApp Lead Nurturing — Rate Limiter Webhook")

VALID_CHANNELS = {"whatsapp", "email"}


def _validate_channel(channel: str) -> str:
    channel = channel.lower()
    if channel not in VALID_CHANNELS:
        raise HTTPException(status_code=400, detail=f"Canal invalido: {channel}. Use um de {sorted(VALID_CHANNELS)}")
    return channel


@app.get("/status")
def status():
    return get_status()


@app.get("/can-send/{channel}")
def check_can_send(channel: str):
    channel = _validate_channel(channel)
    return {"channel": channel, "can_send": can_send(channel)}


@app.post("/record-send/{channel}")
def register_send(channel: str):
    channel = _validate_channel(channel)
    record_send(channel)
    return {"channel": channel, "recorded": True}


@app.get("/delay/{channel}")
def recommended_delay(channel: str):
    channel = _validate_channel(channel)
    return {"channel": channel, "delay_seconds": get_delay(channel)}
