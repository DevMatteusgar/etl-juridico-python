"""Rotas HTTP."""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session
from app.core.audit import auditar
from app.db.models import AuditLog, DlqEvento, Processo, ProcessoMonitorado
from app.normalization.numero_cnj import parse_numero_cnj
from app.schemas.api import (
    AuditOut,
    ProcessoMonitoradoOut,
    ProcessoOut,
    RegistrarProcessoIn,
)
from app.workers.poller_datajud import _processar_um

router = APIRouter()


@router.get("/health")
async def health() -> dict:
    return {"status": "ok"}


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


@router.get("/processos", response_model=list[ProcessoMonitoradoOut])
async def listar_monitorados(session: AsyncSession = Depends(get_session)) -> list[ProcessoMonitorado]:
    return list(
        (await session.execute(select(ProcessoMonitorado).order_by(ProcessoMonitorado.criado_em.desc()))).scalars()
    )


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


@router.post("/processos/{numero_cnj}/verificar")
async def verificar_agora(
    numero_cnj: str, request: Request, session: AsyncSession = Depends(get_session)
) -> dict:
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
        await _processar_um(client, bus, mon)
    return {"status": "verificacao_disparada", "numero_cnj": numero.completo}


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
