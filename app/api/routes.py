"""Rotas HTTP."""
from __future__ import annotations

import uuid
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import Integer, cast, desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session
from app.core.audit import auditar
from app.core.dates import now_utc
from app.db.models import AuditLog, DlqEvento, Movimento, Processo, ProcessoMonitorado
from app.normalization.numero_cnj import parse_numero_cnj
from app.schemas.api import (
    AuditOut,
    NotificacaoOut,
    ProcessoListItemOut,
    ProcessoMonitoradoOut,
    ProcessoOut,
    RegistrarProcessoIn,
    ProcessoNovidadeOut,
    ResumoItemOut,
    ResumoOut,
    VerificacaoResultOut,
)
from app.workers.poller_datajud import _processar_um

router = APIRouter()


@router.get("/health")
async def health() -> dict:
    return {"status": "ok"}


def _contagem_movimentos_subquery():
    return (
        select(Movimento.numero_cnj, func.count().label("n"))
        .group_by(Movimento.numero_cnj)
        .subquery()
    )


@router.get("/resumo", response_model=ResumoOut)
async def resumo(
    janela_dias: int = Query(default=7, ge=1, le=90),
    session: AsyncSession = Depends(get_session),
) -> ResumoOut:
    """Visão geral para o painel da página inicial."""
    total_monitorados = (
        await session.execute(select(func.count()).select_from(ProcessoMonitorado))
    ).scalar_one()
    total_movimentos = (
        await session.execute(select(func.count()).select_from(Movimento))
    ).scalar_one()
    desde = now_utc() - timedelta(days=janela_dias)
    # "Novas movimentações" = só as detectadas APÓS o processo já estar na base
    # (eventos 'processo_persistido' do tipo 'atualizado'); a carga inicial de
    # cada processo é do tipo 'novo' e NÃO entra nessa conta.
    ins = cast(AuditLog.detalhe["movimentos_inseridos"].astext, Integer)
    novas = (
        await session.execute(
            select(func.coalesce(func.sum(ins), 0)).where(
                AuditLog.acao == "processo_persistido",
                AuditLog.ts >= desde,
                AuditLog.detalhe["tipo"].astext == "atualizado",
            )
        )
    ).scalar_one()

    # Quais processos sofreram movimentação nova (e quantas) na janela.
    nov_subq = (
        select(
            AuditLog.entidade_id.label("numero_cnj"),
            func.sum(ins).label("novas"),
            func.max(AuditLog.ts).label("ultima"),
        )
        .where(
            AuditLog.acao == "processo_persistido",
            AuditLog.ts >= desde,
            AuditLog.detalhe["tipo"].astext == "atualizado",
            ins > 0,
        )
        .group_by(AuditLog.entidade_id)
        .subquery()
    )
    stmt_nov = (
        select(nov_subq.c.numero_cnj, nov_subq.c.novas, nov_subq.c.ultima, Processo)
        .outerjoin(Processo, Processo.numero_cnj == nov_subq.c.numero_cnj)
        .order_by(nov_subq.c.ultima.desc())
    )
    rows_nov = (await session.execute(stmt_nov)).all()
    com_novidade = [
        ProcessoNovidadeOut(
            numero_cnj=numero,
            tribunal_alias=proc.tribunal_alias if proc else "",
            tribunal=proc.tribunal if proc else None,
            classe_nome=proc.classe_nome if proc else None,
            novas=int(novas or 0),
            ultima=ultima,
        )
        for numero, novas, ultima, proc in rows_nov
    ]
    processos_com_novidade = len(com_novidade)

    mov_count = _contagem_movimentos_subquery()
    stmt = (
        select(ProcessoMonitorado, Processo, mov_count.c.n)
        .outerjoin(Processo, Processo.numero_cnj == ProcessoMonitorado.numero_cnj)
        .outerjoin(mov_count, mov_count.c.numero_cnj == ProcessoMonitorado.numero_cnj)
        .order_by(ProcessoMonitorado.criado_em.desc())
        .limit(3)
    )
    ultimos = [
        ResumoItemOut(
            numero_cnj=mon.numero_cnj,
            tribunal_alias=mon.tribunal_alias,
            tribunal=proc.tribunal if proc else None,
            criado_em=mon.criado_em,
            coletado=proc is not None,
            classe_nome=proc.classe_nome if proc else None,
            total_movimentos=n or 0,
            last_checked_at=proc.last_checked_at if proc else None,
        )
        for mon, proc, n in (await session.execute(stmt)).all()
    ]
    return ResumoOut(
        total_monitorados=total_monitorados,
        total_movimentos=total_movimentos,
        novas_movimentacoes=novas,
        processos_com_novidade=processos_com_novidade,
        janela_dias=janela_dias,
        ultimos=ultimos,
        com_novidade=com_novidade,
    )


@router.post("/processos", response_model=ProcessoMonitoradoOut, status_code=201)
async def registrar_processo(
    body: RegistrarProcessoIn, session: AsyncSession = Depends(get_session)
) -> ProcessoMonitorado:
    try:
        numero = parse_numero_cnj(body.numero_cnj)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e

    existente = (
        await session.execute(
            select(ProcessoMonitorado).where(ProcessoMonitorado.numero_cnj == numero.completo)
        )
    ).scalar_one_or_none()
    if existente:
        return existente

    mon = ProcessoMonitorado(
        numero_cnj=numero.completo,
        tribunal_alias=numero.alias,
        oab=body.oab,
        notificar_email=body.notificar_email,
        freq_horas=body.freq_horas,
    )
    session.add(mon)
    await session.flush()
    await auditar(
        session,
        acao="processo_registrado",
        entidade="processo",
        entidade_id=numero.completo,
        ator="api",
        detalhe={"alias": numero.alias},
    )
    return mon


@router.get("/processos", response_model=list[ProcessoListItemOut])
async def listar_monitorados(
    q: str | None = Query(default=None, description="Filtra por número do processo (parcial)."),
    tribunal: str | None = Query(default=None, description="Filtra por alias do tribunal."),
    ativo: bool | None = None,
    session: AsyncSession = Depends(get_session),
) -> list[ProcessoListItemOut]:
    # Conta de movimentos por processo (subquery agregada)
    mov_count = (
        select(Movimento.numero_cnj, func.count().label("n"))
        .group_by(Movimento.numero_cnj)
        .subquery()
    )
    stmt = (
        select(ProcessoMonitorado, Processo, mov_count.c.n)
        .outerjoin(Processo, Processo.numero_cnj == ProcessoMonitorado.numero_cnj)
        .outerjoin(mov_count, mov_count.c.numero_cnj == ProcessoMonitorado.numero_cnj)
        .order_by(ProcessoMonitorado.criado_em.desc())
    )
    if q:
        stmt = stmt.where(ProcessoMonitorado.numero_cnj.ilike(f"%{q}%"))
    if tribunal:
        stmt = stmt.where(ProcessoMonitorado.tribunal_alias == tribunal)
    if ativo is not None:
        stmt = stmt.where(ProcessoMonitorado.ativo.is_(ativo))

    out: list[ProcessoListItemOut] = []
    for mon, proc, n in (await session.execute(stmt)).all():
        out.append(
            ProcessoListItemOut(
                numero_cnj=mon.numero_cnj,
                tribunal_alias=mon.tribunal_alias,
                tribunal=proc.tribunal if proc else None,
                ativo=mon.ativo,
                criado_em=mon.criado_em,
                coletado=proc is not None,
                classe_nome=proc.classe_nome if proc else None,
                data_ajuizamento=proc.data_ajuizamento if proc else None,
                ultima_atualizacao=proc.ultima_atualizacao if proc else None,
                last_checked_at=proc.last_checked_at if proc else None,
                needs_review=proc.needs_review if proc else False,
                total_movimentos=n or 0,
            )
        )
    return out


@router.get("/processos/{numero_cnj}", response_model=ProcessoOut)
async def obter_processo(numero_cnj: str, session: AsyncSession = Depends(get_session)) -> Processo:
    try:
        numero = parse_numero_cnj(numero_cnj)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    proc = (
        await session.execute(select(Processo).where(Processo.numero_cnj == numero.completo))
    ).scalar_one_or_none()
    if proc is None:
        raise HTTPException(status_code=404, detail="processo ainda não coletado")
    return proc


@router.post("/processos/{numero_cnj}/verificar", response_model=VerificacaoResultOut)
async def verificar_agora(
    numero_cnj: str, request: Request, session: AsyncSession = Depends(get_session)
) -> VerificacaoResultOut:
    """Dispara uma verificação imediata (fora do ciclo agendado)."""
    try:
        numero = parse_numero_cnj(numero_cnj)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    mon = (
        await session.execute(
            select(ProcessoMonitorado).where(ProcessoMonitorado.numero_cnj == numero.completo)
        )
    ).scalar_one_or_none()
    if mon is None:
        raise HTTPException(status_code=404, detail="processo não monitorado; registre antes")

    from app.clients.datajud import DatajudClient

    bus = request.app.state.bus
    async with DatajudClient() as client:
        res = await _processar_um(client, bus, mon)

    if not res.encontrado:
        msg = "Processo não encontrado na base do Datajud."
    elif res.em_quarentena:
        msg = "Processo encontrado, mas em revisão (falha de normalização)."
    elif res.houve_mudanca:
        msg = f"{res.movimentos_novos} movimentação(ões) nova(s) detectada(s)."
    else:
        msg = "Verificado: nenhuma movimentação nova."
    return VerificacaoResultOut(
        numero_cnj=numero.completo,
        encontrado=res.encontrado,
        houve_mudanca=res.houve_mudanca,
        movimentos_novos=res.movimentos_novos,
        em_quarentena=res.em_quarentena,
        mensagem=msg,
    )


@router.get("/auditoria", response_model=list[AuditOut])
async def consultar_auditoria(
    correlation_id: uuid.UUID | None = None,
    entidade_id: str | None = None,
    acao: str | None = None,
    limite: int = Query(default=100, le=1000),
    session: AsyncSession = Depends(get_session),
) -> list[AuditLog]:
    stmt = select(AuditLog).order_by(desc(AuditLog.ts)).limit(limite)
    if correlation_id:
        stmt = stmt.where(AuditLog.correlation_id == correlation_id)
    if entidade_id:
        stmt = stmt.where(AuditLog.entidade_id == entidade_id)
    if acao:
        stmt = stmt.where(AuditLog.acao == acao)
    return list((await session.execute(stmt)).scalars())


@router.get("/notificacoes", response_model=list[NotificacaoOut])
async def listar_notificacoes(
    limite: int = Query(default=100, le=500),
    session: AsyncSession = Depends(get_session),
) -> list[NotificacaoOut]:
    """Feed para o sininho: movimentações, verificações e falhas recentes."""
    acoes = ("processo_persistido", "verificacao_executada", "quarentena")
    stmt = (
        select(AuditLog)
        .where(AuditLog.acao.in_(acoes))
        .order_by(desc(AuditLog.ts))
        .limit(limite)
    )
    notifs: list[NotificacaoOut] = []
    for a in (await session.execute(stmt)).scalars():
        det = a.detalhe or {}
        if a.acao == "processo_persistido":
            n = det.get("movimentos_inseridos", 0)
            notifs.append(
                NotificacaoOut(
                    ts=a.ts, tipo="movimentacao", numero_cnj=a.entidade_id,
                    titulo="Nova movimentação" if n else "Processo atualizado",
                    detalhe=f"{n} movimentação(ões) registrada(s)" if n else None,
                    correlation_id=a.correlation_id,
                )
            )
        elif a.acao == "verificacao_executada":
            enc = det.get("encontrado")
            notifs.append(
                NotificacaoOut(
                    ts=a.ts, tipo="verificacao", numero_cnj=a.entidade_id,
                    titulo="Verificação periódica",
                    detalhe="Processo não encontrado na base" if enc is False else "Processo consultado",
                    correlation_id=a.correlation_id,
                )
            )
        else:  # quarentena
            notifs.append(
                NotificacaoOut(
                    ts=a.ts, tipo="falha", numero_cnj=a.entidade_id,
                    titulo="Processo em revisão",
                    detalhe=det.get("motivo"), correlation_id=a.correlation_id,
                )
            )
    return notifs


@router.get("/dlq")
async def listar_dlq(
    status: str | None = None,
    limite: int = Query(default=100, le=1000),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    stmt = select(DlqEvento).order_by(desc(DlqEvento.criado_em)).limit(limite)
    if status:
        stmt = stmt.where(DlqEvento.status == status)
    registros = (await session.execute(stmt)).scalars()
    return [
        {
            "id": str(r.id),
            "tipo_evento": r.tipo_evento,
            "status": r.status.value,
            "tentativas": r.tentativas,
            "erro": r.erro,
            "proxima_tentativa": r.proxima_tentativa.isoformat() if r.proxima_tentativa else None,
        }
        for r in registros
    ]
