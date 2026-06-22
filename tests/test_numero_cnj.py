from app.normalization.numero_cnj import parse_numero_cnj


def test_estadual_sp():
    n = parse_numero_cnj("0001234-56.2023.8.26.0100")
    assert n.segmento == 8
    assert n.tribunal == 26
    assert n.alias == "api_publica_tjsp"
    assert n.digitos == "00012345620238260100"


def test_estadual_rj_sem_mascara():
    n = parse_numero_cnj("00012345620238190001")
    assert n.alias == "api_publica_tjrj"


def test_federal_trf1():
    n = parse_numero_cnj("0001234-56.2023.4.01.3400")
    assert n.alias == "api_publica_trf1"


def test_trabalho_trt5():
    n = parse_numero_cnj("0001234-56.2023.5.05.0001")
    assert n.alias == "api_publica_trt5"


def test_dft_e_caso_especial():
    n = parse_numero_cnj("0001234-56.2023.8.07.0001")
    assert n.alias == "api_publica_tjdft"


def test_invalido():
    import pytest

    with pytest.raises(ValueError):
        parse_numero_cnj("123")


def test_stj_tem_endpoint():
    # STJ (J=3) é atendido pela API pública.
    assert parse_numero_cnj("0001234-56.2023.3.00.0000").alias == "api_publica_stj"


def test_stf_nao_atendido():
    # STF (J=1) não tem endpoint público no Datajud -> mensagem clara.
    import pytest

    with pytest.raises(ValueError, match="Supremo Tribunal Federal"):
        parse_numero_cnj("0004863-75.2021.1.00.0000")


def test_cnj_nao_atendido():
    # CNJ (J=2) não tem endpoint público no Datajud -> mensagem clara.
    import pytest

    with pytest.raises(ValueError, match="Conselho Nacional de Justiça"):
        parse_numero_cnj("0000563-47.2025.2.00.0000")
