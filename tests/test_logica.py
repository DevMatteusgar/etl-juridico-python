from types import SimpleNamespace

from app.core.change_detector import detectar
from app.core.hashing import hash_conteudo, hash_movimento
from app.normalization.adapters import normalizar

RAW = {
    "numeroProcesso": "00012345620238260100",
    "tribunal": "TJSP",
    "grau": "G1",
    "sistema": {"nome": "PJe"},
    "classe": {"codigo": 7, "nome": "Procedimento Comum Cível"},
    "orgaoJulgador": {"nome": "1ª Vara Cível"},
    "dataHoraUltimaAtualizacao": "2023-05-01T10:00:00.000Z",
    "movimentos": [
        {"codigo": 26, "nome": "Distribuição", "dataHora": "2023-04-01T09:00:00.000Z", "complementosTabelados": []},
        {"codigo": 51, "nome": "Conclusão", "dataHora": "2023-05-01T09:30:00.000Z", "complementosTabelados": []},
    ],
}


def test_normalizar_ok():
    r = normalizar(RAW)
    assert r.ok
    assert r.processo.tribunal_alias == "api_publica_tjsp"
    assert len(r.processo.movimentos) == 2
    assert r.processo.movimentos[0].codigo_tpu == 26


def test_normalizar_falha_vai_para_quarentena():
    ruim = dict(RAW)
    ruim["numeroProcesso"] = "abc"  # número inválido
    r = normalizar(ruim)
    assert not r.ok
    assert r.erro


def test_detectar_processo_novo():
    canonical = normalizar(RAW).processo
    mudanca = detectar(canonical, RAW, armazenado=None)
    assert mudanca is not None
    assert mudanca.tipo == "novo"
    assert len(mudanca.movimentos_novos) == 2


def test_detectar_sem_mudanca():
    canonical = normalizar(RAW).processo
    # Simula armazenado idêntico
    armazenado = SimpleNamespace(
        ultima_atualizacao=canonical.ultima_atualizacao,
        hash_conteudo=hash_conteudo(RAW),
        movimentos=[],
    )
    assert detectar(canonical, RAW, armazenado) is None


def test_detectar_movimento_novo():
    canonical = normalizar(RAW).processo
    # Armazenado conhece só o primeiro movimento; hash de conteúdo diferente
    h0 = hash_movimento(26, canonical.movimentos[0].data_hora.isoformat(), [])
    armazenado = SimpleNamespace(
        ultima_atualizacao=None,
        hash_conteudo="diferente",
        movimentos=[SimpleNamespace(hash_movimento=h0)],
    )
    mudanca = detectar(canonical, RAW, armazenado)
    assert mudanca is not None
    assert mudanca.tipo == "atualizado"
    assert len(mudanca.movimentos_novos) == 1
    assert mudanca.movimentos_novos[0].codigo_tpu == 51
