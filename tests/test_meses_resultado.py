"""Vários meses do "depois" no Resultado da ação: nome dos arquivos, ciclos
antigos, mês sugerido no Upload e período de cada mês.
Rodar da raiz do projeto: python -m pytest tests"""
import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import modules.inventario as inventario
import modules.meses_resultado as mr

PLANOGRAMA = "2026-11"


def _arquivos(*nomes):
    return [(nome, f"0000/{PLANOGRAMA}/{nome}") for nome in nomes]


# ---- Nome dos arquivos ----

@pytest.mark.parametrize("nome, esperado", [
    ("retrato_vendas_2026-12.xlsx", (mr.RETRATO, "2026-12")),
    ("Estoque Atualizado 2027-01.XLSX", (mr.ESTOQUE_ATUALIZADO, "2027-01")),
    ("retrato_vendas.xlsx", (mr.RETRATO, None)),
    ("estoque_atualizado.xls", (mr.ESTOQUE_ATUALIZADO, None)),
    ("retrato_vendas_2026-13.xlsx", (mr.RETRATO, None)),
    ("estoque.xlsx", None),
    ("retrato_vendas_2026-12.pdf", None),
])
def test_identifica_chave_e_mes_pelo_nome(nome, esperado):
    assert mr.identificar(nome) == esperado


def test_nome_do_arquivo_leva_o_mes():
    assert mr.nome_arquivo(mr.RETRATO, "2026-12", ".XLSX") == "retrato_vendas_2026-12.xlsx"
    assert mr.identificar(mr.nome_arquivo(mr.ESTOQUE_ATUALIZADO, "2026-12", ".xlsx")) == (mr.ESTOQUE_ATUALIZADO, "2026-12")


def test_inventario_nao_confunde_estoque_atualizado_do_mes_com_estoque():
    mapa = inventario._mapa_basename_para_chave()
    assert inventario._identificar_chave_arquivo("estoque_atualizado_2026-12.xlsx", mapa) == "estoque_atualizado"
    assert inventario._identificar_chave_arquivo("retrato_vendas_2026-12.xlsx", mapa) == "retrato_vendas"
    assert inventario._identificar_chave_arquivo("estoque.xlsx", mapa) == "estoque"


# ---- Meses do ciclo ----

def test_separa_os_arquivos_por_mes():
    meses = mr.meses_do_ciclo(
        _arquivos("retrato_vendas_2026-12.xlsx", "estoque_atualizado_2026-12.xlsx", "retrato_vendas_2027-01.xlsx", "estoque.xlsx"),
        {}, PLANOGRAMA,
    )
    assert list(meses) == ["2026-12", "2027-01"]
    assert set(meses["2026-12"]) == {mr.RETRATO, mr.ESTOQUE_ATUALIZADO}
    assert mr.faltando(meses["2027-01"]) == [mr.ESTOQUE_ATUALIZADO]


def test_ciclo_antigo_vale_o_mes_do_metadata():
    metadata = {"retrato_vendas_periodo": {"inicio": "2026-12-01", "fim": "2026-12-31", "origem": "arquivo"}}
    meses = mr.meses_do_ciclo(_arquivos("retrato_vendas.xlsx", "estoque_atualizado.xlsx"), metadata, PLANOGRAMA)
    assert list(meses) == ["2026-12"]
    assert meses["2026-12"][mr.RETRATO].legado


def test_ciclo_antigo_usa_o_ano_mes_quando_nao_tem_periodo():
    meses = mr.meses_do_ciclo(_arquivos("retrato_vendas.xlsx"), {"retrato_vendas_ano_mes": "2027-01"}, PLANOGRAMA)
    assert list(meses) == ["2027-01"]


def test_ciclo_antigo_sem_metadata_vale_o_mes_seguinte_ao_planograma():
    assert list(mr.meses_do_ciclo(_arquivos("retrato_vendas.xlsx"), None, PLANOGRAMA)) == ["2026-12"]


def test_arquivo_com_mes_no_nome_vence_o_antigo_do_mesmo_mes():
    meses = mr.meses_do_ciclo(_arquivos("retrato_vendas.xlsx", "retrato_vendas_2026-12.xlsx"), {}, PLANOGRAMA)
    assert meses["2026-12"][mr.RETRATO].caminho.endswith("retrato_vendas_2026-12.xlsx")
    assert not meses["2026-12"][mr.RETRATO].legado


def test_xlsx_vence_xls_do_mesmo_mes():
    meses = mr.meses_do_ciclo(_arquivos("retrato_vendas_2026-12.xls", "retrato_vendas_2026-12.xlsx"), {}, PLANOGRAMA)
    assert meses["2026-12"][mr.RETRATO].caminho.endswith(".xlsx")


# ---- Meses aceitos e mês sugerido ----

def test_opcoes_vao_do_mes_atual_ate_o_planograma():
    assert mr.opcoes_de_mes("2026-11", "2027-01") == ["2027-01", "2026-12", "2026-11"]
    assert mr.opcoes_de_mes("2026-11", "2026-11") == ["2026-11"]


def test_sugere_o_mes_do_retrato():
    assert mr.mes_sugerido("2026-12", {}, PLANOGRAMA, "2027-01") == "2026-12"


def test_estoque_sozinho_vai_para_o_mes_que_tem_retrato_sem_estoque():
    meses = {"2026-12": {mr.RETRATO: None, mr.ESTOQUE_ATUALIZADO: None}, "2027-01": {mr.RETRATO: None}}
    assert mr.mes_sugerido(None, meses, PLANOGRAMA, "2027-02") == "2027-01"


def test_estoque_sozinho_sem_pendencia_vai_para_o_mes_seguinte_ao_ultimo():
    meses = {"2026-12": {mr.RETRATO: None, mr.ESTOQUE_ATUALIZADO: None}}
    assert mr.mes_sugerido(None, meses, PLANOGRAMA, "2027-02") == "2027-01"
    assert mr.mes_sugerido(None, {}, PLANOGRAMA, "2027-02") == "2026-12"


def test_sugestao_fica_dentro_dos_meses_aceitos():
    assert mr.mes_sugerido("2027-05", {}, PLANOGRAMA, "2026-12") == "2026-12"
    assert mr.mes_sugerido(None, {}, PLANOGRAMA, "2026-11") == "2026-11"


# ---- Período de cada mês ----

def test_periodo_do_rodape_vale_quando_e_do_mes_escolhido():
    periodo = mr.periodo_para_envio("2026-12", (date(2026, 12, 1), date(2026, 12, 15)))
    assert periodo == {"inicio": "2026-12-01", "fim": "2026-12-15", "origem": "arquivo"}


def test_mes_escolhido_diferente_do_rodape_vale_o_mes_inteiro():
    periodo = mr.periodo_para_envio("2027-01", (date(2026, 12, 1), date(2026, 12, 31)))
    assert periodo == {"inicio": "2027-01-01", "fim": "2027-01-31", "origem": "informado"}
    assert mr.periodo_para_envio("2027-02", None)["fim"] == "2027-02-28"


def test_periodo_registrado_por_mes_e_o_antigo_so_para_legado():
    metadata = mr.registrar_periodo({}, "2027-01", {"inicio": "2027-01-01", "fim": "2027-01-20", "origem": "arquivo"})
    metadata["retrato_vendas_periodo"] = {"inicio": "2026-12-01", "fim": "2026-12-31"}
    assert mr.periodo_registrado(metadata, "2027-01", legado=False) == (date(2027, 1, 1), date(2027, 1, 20))
    assert mr.periodo_registrado(metadata, "2026-12", legado=True) == (date(2026, 12, 1), date(2026, 12, 31))
    assert mr.periodo_registrado(metadata, "2026-12", legado=False) is None


def test_remover_mes_tira_o_periodo_e_o_legado():
    metadata = mr.registrar_periodo(
        {"retrato_vendas_ano_mes": "2026-12", "consultor": "X"}, "2026-12",
        {"inicio": "2026-12-01", "fim": "2026-12-31", "origem": "arquivo"},
    )
    mr.esquecer_mes(metadata, "2026-12", tinha_legado=True)
    assert metadata == {"consultor": "X", "resultado_meses": {}}


def test_mes_inteiro():
    assert mr.e_mes_inteiro(date(2028, 2, 1), date(2028, 2, 29))
    assert not mr.e_mes_inteiro(date(2026, 12, 1), date(2026, 12, 30))
