# Central Bank Messaging System (PIX)

Trabalho da disciplina de **Sistemas Paralelos e Distribuídos** — IFPE Campus
Belo Jardim. Implementa um sistema de mensageria inspirado no PIX:

- **Produtores** (bancos simulados) publicam transações no broker;
- **Broker**: RabbitMQ (exchange `pix.transactions`, fila `pix.audit`);
- **Consumidor**: *Audit Logging Service* que grava cada transação em
  `audit.log`;
- **API + Dashboard**: FastAPI expõe o log via REST/WebSocket; Next.js mostra
  as transações em tempo real.

```
┌────────────┐     ┌────────────┐     ┌──────────────────────┐
│ BankA / B  │ ──▶ │  RabbitMQ  │ ──▶ │ Audit Logging Service│ ──▶ audit.log
│  BankC ... │     │ (exchange  │     │ (consumer)           │          │
└────────────┘     │   topic)   │     └──────────────────────┘          │
                   └────────────┘                                       ▼
                                                          ┌──────────────────┐
                                                          │ FastAPI (REST/WS)│
                                                          └────────┬─────────┘
                                                                   ▼
                                                          ┌──────────────────┐
                                                          │ Next.js Dashboard│
                                                          └──────────────────┘
```

## Estrutura

```
.
├── docker-compose.yml          # RabbitMQ
├── backend/
│   ├── requirements.txt
│   ├── common/                 # broker, config, transaction model
│   ├── producers/              # bancos simulados
│   ├── consumers/              # Audit Logging Service
│   └── api/                    # FastAPI (REST + WebSocket)
└── frontend/                   # Next.js (App Router, TS, Tailwind)
```

## Pré-requisitos

- Docker + Docker Compose
- Python 3.10+
- Node.js 18+ (recomendado 20+)

## 1) Subir o broker (RabbitMQ)

```bash
docker compose up -d
```

UI de administração: <http://localhost:15672> (usuário `guest` / senha `guest`).

## 2) Backend Python

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

(Opcional) copie `.env.example` para `.env` para customizar host/portas.

### Rodar o Audit Logging Service (consumidor)

Em um terminal:

```bash
cd backend
source .venv/bin/activate
python -m consumers.audit_logging_service
```

Cada transação consumida é anexada em `backend/audit.log` no formato exigido:

```
[2026-06-01 10:15:30] TX123456 | BankA | BankB | 1500.50
```

### Rodar a API (para o dashboard)

Em outro terminal:

```bash
cd backend
source .venv/bin/activate
python -m api.main
```

Endpoints:
- `GET  http://localhost:8000/health`
- `GET  http://localhost:8000/api/audit?limit=100`
- `WS   ws://localhost:8000/ws/audit`

### Rodar os produtores (bancos)

Vários bancos em paralelo (uma chamada só):

```bash
cd backend
source .venv/bin/activate
python -m producers.run_producers --banks BankA BankB BankC
```

Ou um banco por vez (em terminais distintos):

```bash
python -m producers.bank_producer --bank BankA
python -m producers.bank_producer --bank BankB
python -m producers.bank_producer --bank BankC
```

Opções úteis:
- `--min-delay 1 --max-delay 5` — intervalo entre mensagens (segundos);
- `--iterations 20` — encerra após N transações (default: infinito).

## 3) Frontend (Next.js)

```bash
cd frontend
npm install
npm run dev
```

Acesse <http://localhost:3000>. O dashboard:
- Carrega as últimas 100 entradas via REST;
- Conecta no `WebSocket` e mostra novas transações em tempo real;
- Exibe estatísticas (volume total, banco mais ativo, etc.).

Se o backend não estiver em `localhost:8000`, copie
`frontend/.env.local.example` para `frontend/.env.local` e ajuste.

## Roteiro de teste (atende a Seção 6 do enunciado)

1. `docker compose up -d` — sobe o RabbitMQ.
2. Terminal 1 — `python -m consumers.audit_logging_service`.
3. Terminal 2 — `python -m api.main`.
4. Terminal 3 — `python -m producers.run_producers --banks BankA BankB BankC`.
5. (Opcional) Terminal 4 — `cd frontend && npm run dev` e abrir
   <http://localhost:3000>.
6. Verifique `backend/audit.log` — cada linha corresponde a uma transação,
   sem sobrescrita (append-only).

## Formato da mensagem (Seção 4 do enunciado)

```json
{
  "transactionId": "TX123456",
  "timestamp": "2026-06-01T10:15:30",
  "senderBank": "BankA",
  "receiverBank": "BankB",
  "senderAccount": "12345",
  "receiverAccount": "98765",
  "amount": 1500.50
}
```

## Observações de design

- **Topic exchange** em vez de fila direta: permite plugar futuros
  consumidores (Fraud, Tax, Validation) apenas declarando novas filas
  ligadas ao mesmo `routing key`, sem alterar produtores.
- **`prefetch_count=1` + `basic_ack`** no consumidor garantem ordem
  estável de escrita e *at-least-once delivery*.
- **Mensagens persistentes** (`delivery_mode=2`) + fila durável: nenhum
  evento é perdido se o broker reiniciar.
- O dashboard nunca grava no log; a fonte da verdade continua sendo o
  `audit.log` produzido pelo consumidor.
