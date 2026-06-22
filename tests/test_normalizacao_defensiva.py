"""Normalização defensiva: cada tribunal pode variar formato e estrutura.

A regra é: normalizar o que der, degradar com aviso o que vier estranho, nunca
perder o bruto, e só ir à quarentena quando o documento é inutilizável (sem
número de processo legível).
"""
from app.core.dates import coerce_datetime, parse_datetime_tolerante
from app.normalization.adapters import normalizar

NUM = "01076724920238050001"


def test_datas_em_varios_formatos():
    # ISO básico (sem separadores), epoch ms, ISO com Z, dd/mm/aaaa, só data básica
    assert parse_datetime_tolerante("20230618234623").year == 2023
    assert parse_datetime_tolerante("20230618").month == 6
    assert parse_datetime_tolerante("1687131983000").year == 2023  # epoch ms
    assert parse_datetime_tolerante("2023-06-18T23:46:23.000Z").hour == 23
    assert parse_datetime_tolerante("18/06/2023").day == 18


def test_coerce_nunca_levanta():
    assert coerce_datetime("formato impossível") is None
    assert coerce_datetime(None) is None
    assert coerce_datetime("") is None


def test_data_basica_iso_normaliza_sem_revisao():
    r = normalizar({
        "numeroProcesso": NUM, "tribunal": "TJBA", "sistema": {"nome": "PJe"},
        "dataAjuizamento": "20230618234623",
        "movimentos": [{"codigo": 26, "nome": "Distribuição", "dataHora": "20230618234623"}],
    })
    assert r.ok and not r.needs_review
    assert r.processo.data_ajuizamento.year == 2023
    assert len(r.processo.movimentos) == 1


def test_variacao_estrutural_campos_como_string():
    # classe/sistema/orgao como string; movimento como objeto único; código string;
    # nomes de campo alternativos (numero, codigoNacional, descricao)
    r = normalizar({
        "numero": NUM, "tribunal": "TJBA",
        "sistema": "eproc", "classe": "Execução Fiscal", "orgaoJulgador": "Vara Única",
        "movimentos": {"codigoNacional": "246", "descricao": "Juntada", "dataHora": "2023-06-18"},
    })
    assert r.ok
    assert r.processo.sistema == "eproc"
    assert r.processo.classe_nome == "Execução Fiscal"
    assert r.processo.orgao_julgador == "Vara Única"
    assert len(r.processo.movimentos) == 1
    assert r.processo.movimentos[0].codigo_tpu == 246


def test_movimentos_ruins_sao_pulados_com_aviso():
    r = normalizar({
        "numeroProcesso": NUM, "tribunal": "TJBA", "sistema": {"nome": "SAJ"},
        "movimentos": [
            {"codigo": 100, "nome": "Bom", "dataHora": "2023-01-01"},
            {"codigo": 101, "nome": "Data podre", "dataHora": "xyz"},
            {"nome": "Sem código", "dataHora": "2023-01-01"},
        ],
    })
    assert r.ok and r.needs_review
    assert len(r.processo.movimentos) == 1  # só o bom
    assert "movimento" in r.review_motivo


def test_data_ajuizamento_ilegivel_degrada_sem_quarentena():
    r = normalizar({
        "numeroProcesso": NUM, "tribunal": "TJBA", "sistema": {"nome": "PJe"},
        "dataAjuizamento": "nada-reconhecível",
        "movimentos": [{"codigo": 1, "dataHora": "2023-01-01"}],
    })
    assert r.ok and r.needs_review
    assert r.processo.data_ajuizamento is None
    assert "ajuizamento" in r.review_motivo.lower()


def test_sem_numero_vai_para_quarentena():
    r = normalizar({"tribunal": "TJBA", "sistema": {"nome": "PJe"}, "movimentos": []})
    assert not r.ok
    assert r.erro is not None


def test_numero_ilegivel_vai_para_quarentena():
    r = normalizar({"numeroProcesso": "123", "tribunal": "TJBA"})
    assert not r.ok
