# Datajud ETL — acompanhamento event-driven de processos judiciais

Consulta, armazena e acompanha processos judiciais da **API Pública do Datajud (CNJ)**,
gravando no banco **apenas quando há mudança** no processo, e correlaciona as
movimentações com as publicações do **DJEN** (Diário de Justiça Eletrônico Nacional).

## Como funciona (resumo)

O Datajud é uma API *pull* (REST sobre Elasticsearch) — não emite eventos. O padrão
event-driven é interno: um agendador varre os processos monitorados, um **detector de
mudança** compara o documento com o que está no banco e, **só quando algo muda**, publica
um evento `ProcessoAtualizado` no barramento. Consumidores desacoplados persistem,
notificam e correlacionam.

```
APScheduler ──▶ Extrator Datajud ──▶ Detector ──▶ (mudou?) ──▶ Redis Streams ──▶ persistência ──▶ PostgreSQL
                                                        │                        └─▶ notificação
                                                        └─(não)─▶ last_checked_at
APScheduler ──▶ Extrator DJEN ─────────────────────────────────▶ Redis Streams ──▶ correlação DJE↔movimento
```

## Requisitos atendidos

| Requisito | Onde |
|---|---|
| Idempotência | chave natural `uq_movimento_natural`, `id_comunicacao` único, dedup por `event_id` (`core/idempotency.py`) |
| DLQ com retry posterior | `events/dlq.py` + `workers/dlq_retry.py` (backoff exponencial, classificação transitório/permanente) |
| `last_checked_at` para auditoria de verificação | atualizado a cada ciclo em `workers/poller_datajud.py`, mesmo sem mudança |
| Raw JSONB + normalizado, 3 tabelas centrais | `db/models.py` (`processos.raw_json` + colunas; `movimentos`; `processos_monitorados`) |
| Normalização entre tribunais (anticorrupção) | `normalization/adapters.py` + quarentena (`needs_review`) |
| Integração DJEN + correlação | `clients/djen.py`, `workers/poller_djen.py`, `core/correlation.py` |
| Log de auditoria consultável | `audit_log` + `core/audit.py` + `GET /auditoria` |

## Subir com Docker

```bash
cp .env.example .env          # cole a chave pública do Datajud em DATAJUD_API_KEY
docker compose up --build
```

Sobe PostgreSQL, Redis, roda as migrations, e inicia a API (`:8000`), o worker
(pollers + consumidores + retry da DLQ) e a **interface web** (`:3000`).
Documentação interativa da API em `http://localhost:8000/docs`.

Abra **`http://localhost:3000`** no navegador para usar a interface.

## Interface web (React)

App em `web/` (Vite + React Router), servido por nginx que também faz proxy de
`/api/*` para a API — sem CORS no navegador. Telas:

- **Início** — registrar um processo para monitorar e **verificar um processo na
  hora** (mostra se houve movimentação nova e a linha do tempo).
- **Processos** — lista dos monitorados com filtros por número, tribunal, data de
  adição e data de ajuizamento; clique abre a capa do processo.
- **Processo** — capa (Datajud) + linha do tempo de movimentos com as publicações
  do **DJEN** correlacionadas ao movimento correspondente.
- **Auditoria** — trilha consultável de verificações e movimentações.
- **Falhas** — fila morta (DLQ) e retentativas, separada da auditoria comum.
- **Sininho** — notificações no app (movimentações + verificações periódicas), com
  contador de não lidas (teto visual de 100).

Desenvolvimento isolado do front (com a API rodando em `:8000`):

```bash
cd web
npm install
npm run dev      # http://localhost:5173 (proxy /api -> :8000)
```

## Subir numa VM com Vagrant

Se preferir uma máquina virtual isolada (Ubuntu 22.04 com Docker já instalado):

```bash
vagrant up        # cria a VM, instala Docker e sobe a stack
```

A API fica em `http://localhost:8000/docs` (portas 8000/5432/6379 são encaminhadas
para o host). O `.env` é criado automaticamente a partir do `.env.example` — já com
a chave pública do Datajud. Comandos úteis:

```bash
vagrant ssh -c 'cd /vagrant && docker compose logs -f'   # logs
vagrant ssh -c 'cd /vagrant && docker compose down'       # parar a stack
vagrant destroy -f                                        # remover a VM
```

## Rodar local (sem Docker)

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
# suba postgres e redis (ex.: docker compose up db redis)
export $(grep -v '^#' .env.example | sed 's/db:/localhost:/; s/redis:/localhost:/' | xargs)
alembic upgrade head
uvicorn app.main:app --reload      # terminal 1
python -m app.worker               # terminal 2
pytest                             # testes de lógica
```

## Endpoints principais

| Método | Rota | Função |
|---|---|---|
| `GET` | `/resumo` | painel da Início: totais e 3 últimos processos adicionados |
| `POST` | `/processos` | registra um processo para monitorar (resolve o tribunal pelo número CNJ) |
| `GET` | `/processos` | lista os monitorados (enriquecida; filtros `q`, `tribunal`, `ativo`) |
| `GET` | `/processos/{numero_cnj}` | capa + movimentos + publicações |
| `POST` | `/processos/{numero_cnj}/verificar` | dispara verificação imediata (retorna o desfecho) |
| `GET` | `/notificacoes` | feed do sininho (movimentações, verificações, revisões) |
| `GET` | `/auditoria` | trilha de auditoria (filtra por `correlation_id`, `entidade_id`, `acao`) |
| `GET` | `/dlq` | inspeciona a fila morta |

Exemplo:

```bash
curl -X POST localhost:8000/processos \
  -H 'Content-Type: application/json' \
  -d '{"numero_cnj":"0001234-56.2023.8.26.0100","notificar_email":"voce@exemplo.com"}'
```

## Notas importantes

- **Chave do Datajud**: pública, obtida na Wiki do CNJ; pode rotacionar — está em `DATAJUD_API_KEY`.
- **DJEN**: a consulta de comunicações publicadas é a via pública. O DJEN entrou em vigor
  de forma escalonada por tribunal (a partir de 2021); publicações antigas de tribunais que
  migraram depois podem só existir no diário legado daquele tribunal. Confirme os parâmetros
  exatos da API Comunica no Swagger da PCP antes de produção.
- **Broker**: Redis Streams por trás da interface `EventBus` (`events/bus.py`). Trocar por
  RabbitMQ é implementar a mesma interface.
- **Normalização defensiva**: cada tribunal varia formato (datas em ISO, ISO básico
  `yyyyMMddHHmmss`, epoch) e estrutura (campos como objeto, string ou lista; nomes
  alternativos; movimento único vs. lista). A camada de anticorrupção (`normalization/`)
  absorve isso: normaliza o que dá, **omite com aviso** o que vier ilegível e marca o
  processo como `needs_review` (com o motivo), sem nunca alterar o bruto — que fica
  preservado em `raw_json`. Só vai para **quarentena** o documento sem número de
  processo legível (a chave natural). Movimentos individualmente inválidos (sem código
  TPU ou sem data utilizável) são pulados sem derrubar o processo.
- **Adapters de normalização**: `PJe`, `eproc` e `SAJ` herdam o comportamento defensivo
  da base; adicione sistemas registrando no `_REGISTRY` e sobrescreva só o que divergir.

## Estrutura

```
app/
  clients/        datajud.py, djen.py        — integração HTTP (retry, rate limit, paginação)
  normalization/  numero_cnj.py, adapters.py — roteamento por tribunal + camada de anticorrupção
  core/           change_detector, hashing, audit, correlation, idempotency, dates
  events/         types, bus (Redis Streams), dlq
  consumers/      base (runner), persistence, notification, dje_correlation
  workers/        poller_datajud, poller_djen, dlq_retry, scheduler
  api/            routes, deps
  db/             models, base
  main.py         FastAPI    worker.py  background
alembic/          migrations
tests/            lógica pura (parsing, normalização, detecção)
```
