# n8n WhatsApp Lead Nurturing

[![CI](https://github.com/Dimitrearaujo/n8n-whatsapp-lead-nurturing/actions/workflows/ci.yml/badge.svg)](https://github.com/Dimitrearaujo/n8n-whatsapp-lead-nurturing/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.12-blue)
![n8n](https://img.shields.io/badge/n8n-workflow-orange)
![License](https://img.shields.io/badge/license-MIT-lightgrey)

Workflow real de **nutrição automática de leads via WhatsApp**, extraído da operação de prospecção em produção (CD Tech), acompanhado de um webhook Python que impõe rate limiting e ritmo humano de envio.

## Problema

Disparar mensagens de WhatsApp em sequência para uma base de leads sem controle de ritmo gera dois riscos concretos:

- **Ban do número** — a Meta/WhatsApp bloqueia números que enviam em rajadas ou ultrapassam limites de mensagens não solicitadas por dia.
- **Leads perdidos por falta de follow-up** — sem uma sequência estruturada, a maioria dos leads que não responde no primeiro contato nunca mais é reimpactada.

## Solução

Um workflow n8n ([`workflows/whatsapp-lead-nurturing.json`](workflows/whatsapp-lead-nurturing.json)) que:

1. Recebe o lead via webhook (`/novo-lead`)
2. Verifica duplicidade no CRM antes de qualquer envio
3. Consulta um **serviço Python de rate limiting** (`app/rate_limiter.py`, exposto via FastAPI em `app/webhook.py`) para saber se ainda há cota diária disponível no canal
4. Seleciona a mensagem certa conforme o dia da sequência (0 a 6 — abordagem, prova social, case, urgência, encerramento)
5. Envia via Evolution API (WhatsApp)
6. Registra o envio no rate limiter e agenda o próximo toque no CRM
7. Se o limite diário foi atingido, aguarda e tenta novamente mais tarde — sem perder o lead na fila

```
Novo Lead → Dedup (CRM) → Rate Limiter: pode enviar?
                                 │
                    não ─────────┴───────── sim
                     │                       │
              Wait 6h + retry       Selecionar template do dia
                                            │
                                  Enviar WhatsApp (Evolution API)
                                            │
                                  Registrar envio + agendar próximo toque
```

## Resultado

Rodando na operação real desde 2026:

- **~30 leads/dia** trabalhados na sequência sem intervenção manual
- **Zero bloqueios de número** desde que o rate limiter entrou em produção (limite de 30 msgs/dia no WhatsApp, delay aleatório de 60–120s entre envios)
- **~2h/dia economizadas** que antes eram gastas reenviando manualmente follow-ups atrasados

## Por que Python + n8n juntos

O n8n orquestra o fluxo (webhook, condicionais, integração com CRM e Evolution API), mas **controle de rate limit com estado persistente e lock de arquivo é mais robusto em código** do que em nodes visuais — por isso ele vive num microserviço FastAPI que o n8n consulta via HTTP a cada etapa.

## Quick Start

```bash
git clone https://github.com/Dimitrearaujo/n8n-whatsapp-lead-nurturing.git
cd n8n-whatsapp-lead-nurturing
pip install -r requirements.txt
cp .env.example .env  # configure Evolution API, CRM e paths

# Sobe o webhook do rate limiter
uvicorn app.webhook:app --port 8001

# Importe workflows/whatsapp-lead-nurturing.json no seu n8n
# e configure as credenciais/env vars usadas no workflow
```

## Estrutura

```
n8n-whatsapp-lead-nurturing/
├── workflows/
│   └── whatsapp-lead-nurturing.json   <- Workflow n8n exportado
├── app/
│   ├── rate_limiter.py                <- Lógica de limite diário + delay humano
│   └── webhook.py                     <- FastAPI: endpoints que o n8n consome
├── tests/
│   └── test_rate_limiter.py
├── .env.example
└── requirements.txt
```

## Endpoints do webhook

| Endpoint | Método | Uso no workflow |
|---|---|---|
| `/can-send/{channel}` | GET | Antes de cada envio, verifica se ainda há cota |
| `/record-send/{channel}` | POST | Depois do envio, registra no contador diário |
| `/delay/{channel}` | GET | Retorna delay recomendado (segundos) até o próximo envio |
| `/status` | GET | Dashboard/monitoramento do uso atual por canal |

## Testes

```bash
pytest tests/ -v
```

Cobre: limite diário respeitado, bloqueio ao atingir o teto, contadores corretos, delay dentro do range configurado, e validação estrutural do JSON do workflow.

## Licença

MIT — use livremente em produção.

---

<details>
<summary>🇺🇸 English</summary>

# n8n WhatsApp Lead Nurturing

[![CI](https://github.com/Dimitrearaujo/n8n-whatsapp-lead-nurturing/actions/workflows/ci.yml/badge.svg)](https://github.com/Dimitrearaujo/n8n-whatsapp-lead-nurturing/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.12-blue)
![n8n](https://img.shields.io/badge/n8n-workflow-orange)
![License](https://img.shields.io/badge/license-MIT-lightgrey)

A real **automated WhatsApp lead nurturing workflow**, extracted from a production prospecting operation (CD Tech), paired with a Python webhook that enforces rate limiting and a human-like send pace.

## Problem

Firing WhatsApp messages in sequence to a lead base with no pacing control creates two concrete risks:

- **Number ban** — Meta/WhatsApp blocks numbers that send in bursts or exceed the daily limit of unsolicited messages.
- **Leads lost from missing follow-up** — without a structured sequence, most leads who don't respond to the first touch are never re-engaged.

## Solution

An n8n workflow ([`workflows/whatsapp-lead-nurturing.json`](workflows/whatsapp-lead-nurturing.json)) that:

1. Receives the lead via webhook (`/novo-lead`)
2. Checks for duplicates in the CRM before sending anything
3. Queries a **Python rate limiting service** (`app/rate_limiter.py`, exposed via FastAPI in `app/webhook.py`) to check if there's still daily quota available on the channel
4. Picks the right message based on the day of the sequence (0 to 6 — outreach, social proof, case study, urgency, closing)
5. Sends via Evolution API (WhatsApp)
6. Records the send in the rate limiter and schedules the next touch in the CRM
7. If the daily limit was hit, it waits and retries later — without losing the lead from the queue

```
New Lead → Dedup (CRM) → Rate Limiter: can send?
                                 │
                    no ──────────┴───────── yes
                     │                       │
              Wait 6h + retry       Pick the day's template
                                            │
                                  Send WhatsApp (Evolution API)
                                            │
                                  Record send + schedule next touch
```

## Result

Running in the real operation since 2026:

- **~30 leads/day** worked through the sequence with no manual intervention
- **Zero number blocks** since the rate limiter went into production (30 msgs/day limit on WhatsApp, random 60–120s delay between sends)
- **~2h/day saved** that used to be spent manually resending overdue follow-ups

## Why Python + n8n together

n8n orchestrates the flow (webhook, conditionals, CRM and Evolution API integration), but **rate limit control with persistent state and file locking is more robust in code** than in visual nodes — that's why it lives in a FastAPI microservice that n8n queries over HTTP at each step.

## Quick Start

```bash
git clone https://github.com/Dimitrearaujo/n8n-whatsapp-lead-nurturing.git
cd n8n-whatsapp-lead-nurturing
pip install -r requirements.txt
cp .env.example .env  # configure Evolution API, CRM and paths

# Start the rate limiter webhook
uvicorn app.webhook:app --port 8001

# Import workflows/whatsapp-lead-nurturing.json into your n8n
# and configure the credentials/env vars used in the workflow
```

## Structure

```
n8n-whatsapp-lead-nurturing/
├── workflows/
│   └── whatsapp-lead-nurturing.json   <- Exported n8n workflow
├── app/
│   ├── rate_limiter.py                <- Daily limit logic + human-like delay
│   └── webhook.py                     <- FastAPI: endpoints consumed by n8n
├── tests/
│   └── test_rate_limiter.py
├── .env.example
└── requirements.txt
```

## Webhook endpoints

| Endpoint | Method | Use in the workflow |
|---|---|---|
| `/can-send/{channel}` | GET | Before each send, checks if quota is still available |
| `/record-send/{channel}` | POST | After sending, records it in the daily counter |
| `/delay/{channel}` | GET | Returns the recommended delay (seconds) until the next send |
| `/status` | GET | Dashboard/monitoring of current usage per channel |

## Tests

```bash
pytest tests/ -v
```

Covers: daily limit respected, blocking once the cap is hit, correct counters, delay within the configured range, and structural validation of the workflow JSON.

## License

MIT — use freely in production.

</details>

---

**Feito por [Dimitre Araújo](https://github.com/Dimitrearaujo) — CD Tech**
