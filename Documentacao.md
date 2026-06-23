# Datajud ETL — Visão geral do sistema

## Objetivo

Acompanhar processos judiciais de forma automática e confiável. O sistema consulta
periodicamente a **API pública do Datajud (CNJ)**, detecta quando um processo teve
movimentação nova, correlaciona essas movimentações com as publicações do **DJEN**
(Diário de Justiça Eletrônico Nacional) e disponibiliza tudo — capa, linha do tempo,
notificações e auditoria — através de uma API e de uma interface web.

Na prática, ele responde de forma contínua a uma pergunta simples para cada processo
monitorado: *"mudou alguma coisa desde a última vez que olhei?"* — e, quando muda,
registra, notifica e deixa o histórico rastreável.

## Arquitetura

O sistema é **orientado a eventos** (event-driven) e dividido em três processos que
sobem juntos no Docker Compose:

- **API (FastAPI)** — expõe as rotas HTTP (registrar, listar, detalhar, verificar,
  resumo, notificações, auditoria, DLQ) e publica eventos.
- **Worker** — roda os agendadores (APScheduler), os *pollers* e os *consumidores*
  de eventos, além do *retry* da fila morta.
- **Web (nginx + React)** — serve o build do front-end e faz proxy de `/api` para a
  API, evitando CORS no navegador.

O fluxo de uma verificação:

1. O **APScheduler** dispara um ciclo (Datajud a cada 5 min, DJEN a cada 15 min, retry
   da DLQ a cada 2 min).
2. O **poller do Datajud** seleciona um lote de processos ordenado por
   `last_checked_at` (o mais defasado primeiro) e consulta a API pública.
3. A **detecção de mudança** roda em três sinais de custo crescente:
   `dataHoraUltimaAtualizacao` → *hash* de conteúdo → *diff* de movimentos. Se nada
   mudou, só atualiza o carimbo de verificação e registra `sem_mudanca`.
4. Havendo mudança, um **evento** é publicado no broker (**Redis Streams**, atrás de
   uma interface `EventBus` abstrata e trocável).
5. O **consumidor de persistência** grava o processo (upsert) e insere os movimentos
   novos; em seguida o **consumidor do DJEN** correlaciona publicações ao movimento
   correspondente.
6. Cada passo é gravado no **log de auditoria**, amarrado por um `correlation_id`.

Camadas de apoio que sustentam esse fluxo: uma **camada de anticorrupção** (adapters
por sistema de tribunal — PJe, eproc, SAJ — sobre uma base defensiva comum), o
armazenamento do **JSON bruto** lado a lado com as **colunas normalizadas**, uma
**fila morta (DLQ)** com *retry* e *backoff*, e **idempotência por chave natural** em
toda escrita.

## Decisões de robustez

A robustez foi construída a partir de falhas reais encontradas em produção contra
dados de tribunais — cada uma virou uma proteção permanente.

- **Normalização defensiva.** Cada tribunal varia formato e estrutura. A camada de
  normalização coage cada campo com tolerância, **degrada com aviso** o que vier
  estranho (marcando o processo como `needs_review`, com o motivo) e **nunca altera o
  dado de origem** — o bruto fica preservado em `raw_json`. Só vai para **quarentena**
  o documento sem número de processo legível (a chave natural).
- **Parsing de datas tolerante.** Reconhece ISO, ISO básico sem separadores
  (`yyyyMMddHHmmss`), epoch em segundos/ms/µs, `dd/mm/aaaa` e, como último recurso,
  `python-dateutil`. A função `coerce_datetime` nunca levanta exceção; data ilegível
  vira `None` + aviso, sem derrubar o processo.
- **Movimentos resilientes.** Um movimento individualmente inválido (sem código TPU
  ou sem data utilizável) é **pulado com aviso**, em vez de invalidar o processo
  inteiro.
- **Inserção em lotes.** O PostgreSQL limita 65.535 parâmetros por comando; movimentos
  são inseridos em lotes de 1.000 linhas e **deduplicados pela chave natural** antes
  da escrita, suportando processos com dezenas de milhares de movimentos.
- **404 do Datajud = "não encontrado".** Endpoints inexistentes ou tribunais sem a
  funcionalidade retornam 404; isso é tratado como "processo não encontrado" (sem erro
  500, sem *retry*).
- **Segmentos não atendidos.** STF (J=1) e CNJ (J=2) não têm endpoint na API pública;
  são recusados na leitura do número com mensagem clara, antes de qualquer chamada.
- **Idempotência.** Toda movimentação tem um *hash* natural; a escrita usa
  `ON CONFLICT DO NOTHING`, então reprocessar um evento nunca duplica dados.
- **Isolamento de falhas.** Um processo problemático não derruba o ciclo (cada um é
  processado em `try/except`); eventos que falham vão para a **DLQ** e são reprocessados
  com *backoff*.
- **Consumidores blindados.** Drenagem da lista de pendências (PEL) do Redis,
  auto-restart dos consumidores e *timeout* de leitura adequado às leituras
  bloqueantes evitam mensagens presas.
- **Métricas honestas.** "Novas movimentações" conta apenas o que foi detectado **após**
  o cadastro (eventos do tipo `atualizado`), excluindo a carga inicial do histórico.

## Features

- **Registro de processos** para monitoramento, com identificação automática do
  tribunal a partir do número CNJ.
- **Lista de monitorados** com filtros por número, tribunal, data de adição e data de
  ajuizamento.
- **Detalhe do processo**: capa (Datajud) e **linha do tempo** de movimentos com as
  publicações do DJEN correlacionadas ao movimento correspondente.
- **Verificação manual** na hora, mostrando se houve movimentação nova e exibindo-a.
- **Sininho de notificações** no app: movimentações e verificações periódicas, com
  contador de não lidas (teto visual de 100).
- **Painel na página inicial**: total de monitorados, novas movimentações (pós-cadastro)
  e os 3 últimos processos adicionados.
- **Auditoria** consultável de verificações e movimentações.
- **Falhas (DLQ)** em seção separada, com status e retentativas.

## Stack de tecnologias e suas funções

| Tecnologia | Função no sistema |
|---|---|
| **FastAPI** | Framework da API REST (rotas, validação, documentação automática) |
| **Uvicorn** | Servidor ASGI que roda a aplicação |
| **Pydantic / pydantic-settings** | Schemas, validação de entrada/saída e configuração por ambiente |
| **httpx** | Cliente HTTP assíncrono para Datajud e DJEN |
| **tenacity** | *Retry* com *backoff* nas chamadas externas (falhas transitórias/5xx/429) |
| **SQLAlchemy (async)** | ORM e camada de acesso ao banco |
| **asyncpg** | Driver assíncrono do PostgreSQL |
| **Alembic** | Migrações de esquema do banco |
| **PostgreSQL** | Persistência: JSON bruto (JSONB) + colunas normalizadas, auditoria e DLQ |
| **Redis + Redis Streams** | Broker de eventos (atrás da interface `EventBus`, trocável por RabbitMQ) |
| **APScheduler** | Agendamento dos ciclos (poll do Datajud, DJEN e *retry* da DLQ) |
| **python-dateutil** | *Fallback* do parser de datas para formatos não previstos |
| **React + React Router** | Interface web (SPA) e navegação entre as telas |
| **Vite** | Build e servidor de desenvolvimento do front-end |
| **nginx** | Serve o build estático e faz proxy de `/api` para a API |
| **Docker / Docker Compose** | Empacotamento e orquestração dos serviços |
| **Vagrant** | VM de desenvolvimento reproduzível |

## Princípios que atravessam o sistema

Três ideias guiam as decisões em todas as camadas: **degradar, não quebrar** (um dado
estranho gera aviso, não falha em cascata); **nunca perder o original** (o bruto é
sempre preservado, a normalização é só uma projeção); e **rastreabilidade** (todo
efeito é auditável por `correlation_id`, do disparo da verificação até a persistência).
