"""Tela do Resultado da ação, com arquivos pequenos em pasta temporária.
Rodar da raiz do projeto: python -m pytest tests"""
import json
import shutil
import sys
from datetime import date
from pathlib import Path

import pandas as pd
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

import modules.resultado_acao as ra
import modules.resultado_tela as tela

CICLO = "0000/2026-09"
GRUPO = f"resultado_grupo::{CICLO}"
SITUACAO = f"resultado_situacao::{CICLO}"


def _planilha(caminho: Path, cabecalho: list, linhas: list) -> None:
    pd.DataFrame([cabecalho, *linhas]).to_excel(caminho, header=False, index=False)


@pytest.fixture
def dados(tmp_path) -> Path:
    pasta = tmp_path / "0000" / "2026-09"
    pasta.mkdir(parents=True)
    shutil.copytree(RAIZ / "tests" / "fixtures" / "_Base", tmp_path / "_Base")
    _planilha(pasta / "mapa_farmacia.xlsx", ["Módulo", "Posição", "EAN", "Produto", "Frentes"], [
        [1, 1, "7891000000011", "<b>Cresce</b> & Cia", 1],
        [1, 2, "7891000000028", "Novo na loja", 1],
        [1, 3, "7891000000035", "Nunca entrou", 1],
    ])
    _planilha(pasta / "estoque.xlsx", ["Id lojas", "Cód. barras", "Unidades em estoque", "Estoque venda (R$)", "Unidades vendidas"], [
        ["0000", "7891000000011", 5, 50, 30],
        ["0000", "7890000000099", 2, 20, 30],
    ])
    _planilha(pasta / "retrato_vendas.xlsx", ["CodigoBarras", "Quantidade", "Variável de Análise"], [
        ["7891000000011", 20, 200],
        ["7891000000028", 3, 30],
        ["7890000000099", 10, 100],
    ])
    _planilha(pasta / "estoque_atualizado.xlsx", ["Id lojas", "Cód. barras", "Unidades em estoque", "Última compra"], [
        ["0000", "7891000000011", 4, "15/10/2026"],
        ["0000", "7891000000028", 1, "20/10/2026"],
    ])
    (pasta / "metadata.json").write_text(json.dumps({"consultor": "Teste"}), encoding="utf-8")
    return tmp_path


@pytest.fixture
def abrir(dados, monkeypatch):
    """O AppTest sempre volta para a página padrão: torna a Conferência a
    padrão só no teste."""
    pagina_original = st.Page

    def pagina_conferencia_padrao(pagina, **kwargs):
        kwargs["default"] = kwargs.get("url_path") == "analise-conferencia"
        return pagina_original(pagina, **kwargs)

    monkeypatch.setattr(st, "Page", pagina_conferencia_padrao)
    # O AppTest não registra nem clica em componentes: aqui o filtro é escolhido
    # pelo session_state. O clique real é conferido em navegador.
    monkeypatch.setattr(tela, "_filtro_clicavel", lambda **kwargs: None)
    st.cache_data.clear()

    def _abrir(**estado) -> AppTest:
        at = AppTest.from_file(str(RAIZ / "app.py"), default_timeout=120)
        at.secrets["storage_mode"] = "local"
        at.secrets["local"] = {"raiz": str(dados)}
        at.secrets["api_lojas"] = {"url": "", "api_key": ""}
        at.secrets["auth"] = {"senha": "x"}
        at.session_state["autenticado"] = True
        at.session_state["loja_atual_analise"] = "0000"
        at.session_state["ciclo_atual_analise"] = CICLO
        at.session_state["metadata_atual_analise"] = {"consultor": "Teste"}
        for chave, valor in estado.items():
            at.session_state[chave] = valor
        at.run()
        assert not at.exception, at.exception
        return at

    return _abrir


def _textos(at: AppTest) -> str:
    return "\n".join(m.value for m in at.markdown)


def test_mostra_resultado_sem_ajuste_de_mix_salvo(abrir, dados):
    assert not list(dados.glob("0000/2026-09/ajuste_mix*"))
    texto = _textos(abrir())
    assert "Faturamento da gôndola" in texto
    assert "Mostrando 3 de 3" in texto
    assert "vendas de" in texto


def test_nome_do_produto_nao_vira_html(abrir):
    assert "&lt;b&gt;Cresce&lt;/b&gt; &amp; Cia" in _textos(abrir())


def test_filtros_reduzem_a_lista(abrir):
    assert "Mostrando 1 de 1" in _textos(abrir(**{GRUPO: ra.GRUPO_NOVO}))
    assert "Mostrando 1 de 1" in _textos(abrir(**{SITUACAO: ra.SITUACAO_NAO_ENTROU}))


def test_filtros_sem_produto_avisam(abrir):
    assert "Nenhum produto neste filtro" in _textos(abrir(**{GRUPO: ra.GRUPO_NOVO, SITUACAO: ra.SITUACAO_CAIU}))


def test_limpar_filtros_volta_para_a_lista_inteira(abrir):
    at = abrir(**{GRUPO: ra.GRUPO_NOVO})
    next(b for b in at.button if b.label == "Limpar filtros").click().run()
    assert "Mostrando 3 de 3" in _textos(at)


@pytest.mark.parametrize("arquivo, aviso", [
    ("retrato_vendas.xlsx", "Retrato de Vendas"),
    ("estoque_atualizado.xlsx", "Estoque atualizado"),
])
def test_arquivo_faltando_avisa_qual(abrir, dados, arquivo, aviso):
    (dados / "0000" / "2026-09" / arquivo).unlink()
    at = abrir()
    assert any(aviso in i.value for i in at.info)
    assert "Faturamento da gôndola" not in _textos(at)


# ---- Vários meses do "depois" ----

def _mes_completo(pasta: Path, mes: str, vendidas: int) -> None:
    _planilha(pasta / f"retrato_vendas_{mes}.xlsx", ["CodigoBarras", "Quantidade", "Variável de Análise"], [
        ["7891000000011", vendidas, vendidas * 10],
    ])
    _planilha(pasta / f"estoque_atualizado_{mes}.xlsx", ["Id lojas", "Cód. barras", "Unidades em estoque"], [
        ["0000", "7891000000011", 3],
    ])


def _mes_do_seletor(at: AppTest) -> str:
    return next(s for s in at.selectbox if s.label == "Mês do depois").value


def test_ciclo_antigo_vira_um_mes_e_mostra_a_evolucao(abrir):
    at = abrir()
    texto = _textos(at)
    assert "Evolução mês a mês" in texto and "Outubro 2026" in texto
    assert _mes_do_seletor(at) == "2026-10"


def test_mes_incompleto_aparece_e_o_seletor_abre_no_ultimo_completo(abrir, dados):
    pasta = dados / "0000" / "2026-09"
    _planilha(pasta / "retrato_vendas_2026-11.xlsx", ["CodigoBarras", "Quantidade", "Variável de Análise"], [
        ["7891000000011", 5, 50],
    ])
    at = abrir()
    assert "Falta Estoque atualizado" in _textos(at)
    assert _mes_do_seletor(at) == "2026-10"


def test_mes_incompleto_escolhido_avisa_o_que_falta(abrir, dados):
    pasta = dados / "0000" / "2026-09"
    _planilha(pasta / "estoque_atualizado_2026-11.xlsx", ["Id lojas", "Cód. barras", "Unidades em estoque"], [
        ["0000", "7891000000011", 3],
    ])
    at = abrir(**{f"resultado_mes::{CICLO}": "2026-11"})
    assert any("Retrato de Vendas" in i.value and "Novembro 2026" in i.value for i in at.info)
    assert "Faturamento da gôndola" not in _textos(at)


def test_cada_mes_tem_o_proprio_depois(abrir, dados):
    _mes_completo(dados / "0000" / "2026-09", "2026-11", 7)
    at = abrir()
    assert _mes_do_seletor(at) == "2026-11"
    assert "7 un · R$ 70" in _textos(at)
    at = abrir(**{f"resultado_mes::{CICLO}": "2026-10"})
    assert "20 un · R$ 200" in _textos(at)


def test_marca_mes_parcial_e_mes_da_execucao(abrir, dados):
    pasta = dados / "0000" / "2026-09"
    _mes_completo(pasta, "2026-09", 4)
    (pasta / "metadata.json").write_text(json.dumps({
        "consultor": "Teste",
        "resultado_meses": {"2026-09": {"inicio": "2026-09-15", "fim": "2026-09-30", "origem": "informado"}},
    }), encoding="utf-8")
    at = abrir(**{f"resultado_mes::{CICLO}": "2026-09"})
    texto = _textos(at)
    assert "Mês da execução" in texto and "Parcial: 15/09 a 30/09" in texto
    assert "vendas de 15/09/2026 a 30/09/2026" in texto


def test_quadro_de_evolucao_mostra_variacao_e_o_que_falta():
    html = tela.evolucao_html([
        {"mes": "Dezembro 2026", "marcas": [], "antes": 1000.0, "depois": 1200.0, "falta": []},
        {"mes": "Janeiro 2027", "marcas": ["Parcial: 01/01 a 15/01"], "antes": 1000.0, "depois": 400.0, "falta": []},
        {"mes": "Fevereiro 2027", "marcas": [], "antes": None, "depois": None, "falta": ["Estoque atualizado"]},
    ])
    assert "+R$ 200 · +20,0%" in html and "mdf-ra-positivo" in html
    assert "−R$ 600 · −60,0%" in html and "Parcial: 01/01 a 15/01" in html
    assert "Falta Estoque atualizado" in html


# ---- Peças de texto ----

def _resultado(unidades_depois, faturamento_depois) -> ra.ResultadoAcao:
    return ra.ResultadoAcao(
        tabela=pd.DataFrame(columns=["grupo", "situacao"]),
        gondola=ra.Comparativo(100, unidades_depois, 1000, faturamento_depois),
    )


def test_cartao_principal_mostra_queda_em_vermelho():
    html = tela.cartao_principal_html(_resultado(90, 800))
    assert "−R$ 200" in html and "mdf-ra-negativo" in html
    assert "A gôndola faturou 20,0% menos e vendeu 10,0% menos unidades." in html


def test_cartao_principal_explica_faturamento_subindo_com_menos_unidades():
    html = tela.cartao_principal_html(_resultado(90, 1100))
    assert "+R$ 100" in html and "mdf-ra-positivo" in html
    assert "A gôndola faturou 10,0% mais, com 10,0% menos unidades." in html
    assert "R$ 1.000" in html and "R$ 1.100" in html and "100 un" in html and "90 un" in html


def test_cartao_principal_nao_fala_do_resto_da_loja():
    assert "Resto da loja" not in tela.cartao_principal_html(_resultado(90, 1100))


def test_cartao_principal_sem_base_nao_mostra_numero():
    resultado = ra.ResultadoAcao(pd.DataFrame(), ra.Comparativo(0, 5, 0, 50))
    html = tela.cartao_principal_html(resultado)
    assert "Sem base para comparar" in html and "<small>" not in html


@pytest.mark.parametrize("situacao, grupo, antes, depois, pct, esperado", [
    (ra.SITUACAO_CRESCEU, ra.GRUPO_NA_LOJA, 12, 21, 75.0, "+9 un · +75%"),
    (ra.SITUACAO_CRESCEU, ra.GRUPO_NA_LOJA, 1, 2, None, "+1 un"),
    (ra.SITUACAO_ESTAVEL, ra.GRUPO_NA_LOJA, 0.7, 1, None, "+0,3 un"),
    (ra.SITUACAO_NAO_ENTROU, ra.GRUPO_NAO_ENTROU, 0, 0, None, "—"),
])
def test_texto_da_variacao(situacao, grupo, antes, depois, pct, esperado):
    row = {"situacao": situacao, "grupo": grupo, "variacao_unidades": depois - antes, "variacao_pct": pct}
    assert tela._variacao(row)[0] == esperado


def test_unidades_do_cartao_principal_sem_casa_decimal():
    resultado = ra.ResultadoAcao(pd.DataFrame(), ra.Comparativo(156.7, 152, 1000, 900))
    html = tela.cartao_principal_html(resultado)
    assert "157 un" in html and "152 un" in html


def test_barras_antes_e_depois_na_mesma_escala():
    html = tela.cartao_principal_html(_resultado(90, 1100))
    assert "width: 90.9%" in html and "width: 100.0%" in html


def test_cartao_principal_mostra_selos_de_faturamento_e_unidades():
    html = tela.cartao_principal_html(_resultado(90, 1100))
    assert "+10,0%</b> no faturamento" in html and "−10,0%</b> em unidades" in html


@pytest.mark.parametrize("fracao", [0.0, 0.0004, -0.0004])
def test_selo_sem_mudanca_fica_neutro_e_sem_seta(fracao):
    html = tela._selo(fracao, "em unidades")
    assert "mdf-chip-neutro" in html and "<b>0,0%</b>" in html and "↗" not in html and "↘" not in html


def _resultado_com_novos() -> ra.ResultadoAcao:
    tabela = pd.DataFrame([
        {"grupo": ra.GRUPO_NA_LOJA, "situacao": ra.SITUACAO_CAIU, "unidades_antes": 157.0, "unidades_depois": 148.0,
         "faturamento_antes": 2962.0, "faturamento_depois": 3000.0},
        {"grupo": ra.GRUPO_NOVO, "situacao": ra.SITUACAO_NOVO_COM_VENDA, "unidades_antes": 0.0, "unidades_depois": 4.0,
         "faturamento_antes": 0.0, "faturamento_depois": 259.0},
    ])
    return ra.ResultadoAcao(tabela, ra.Comparativo(157, 152, 2962, 3259))


def test_cartao_principal_separa_unidades_dos_novos():
    html = tela.cartao_principal_html(_resultado_com_novos())
    assert "<b>148 un</b> dos produtos que já estavam na loja + <b>4 un</b> dos produtos novos" in html


def test_cartao_principal_sem_novos_nao_mostra_composicao():
    assert "dos produtos novos" not in tela.cartao_principal_html(_resultado(90, 1100))


def test_card_em_estoque_leva_o_detalhe_para_a_dica():
    card = tela.itens_cards(_resultado_com_novos())[0]
    assert card["apoio"] == ""
    assert card["detalhe"] == "Unidades dos que já estavam na loja: 157 → 148 por mês. 0 cresceram, 1 caiu."


def test_card_nao_entraram_nao_sugere_compra():
    card = tela.itens_cards(_resultado_com_novos())[2]
    assert card["apoio"] == "Estão no Mapa e a loja não tem"


def _lista() -> pd.DataFrame:
    return pd.DataFrame([
        {"produto": "Benegrip", "ean": "789001", "variacao_unidades": -4.3},
        {"produto": "Natus Gerin", "ean": "789002", "variacao_unidades": 2.0},
        {"produto": "Expec Xarope", "ean": "789003", "variacao_unidades": -5.0},
    ])


def test_busca_por_nome_sem_diferenciar_maiusculas():
    assert list(tela.buscar_e_ordenar(_lista(), "  natus ", "impacto")["produto"]) == ["Natus Gerin"]


def test_busca_nao_acha_produto_sem_ean_pelo_texto_nan():
    lista = pd.concat([_lista(), pd.DataFrame([{"produto": "Sem código", "ean": float("nan"), "variacao_unidades": 0.0}])])
    assert list(tela.buscar_e_ordenar(lista, "na", "impacto")["produto"]) == ["Natus Gerin"]


def test_limpar_filtros_tambem_limpa_a_busca(abrir):
    at = abrir(**{f"resultado_busca::{CICLO}": "nada assim"})
    assert "Nenhum produto neste filtro" in _textos(at)
    next(b for b in at.button if b.label == "Limpar filtros").click().run()
    assert "Mostrando 3 de 3" in _textos(at)


def test_busca_por_ean():
    assert list(tela.buscar_e_ordenar(_lista(), "789003", "impacto")["produto"]) == ["Expec Xarope"]


@pytest.mark.parametrize("ordem, esperado", [
    ("impacto", ["Benegrip", "Natus Gerin", "Expec Xarope"]),
    ("queda", ["Expec Xarope", "Benegrip", "Natus Gerin"]),
    ("alta", ["Natus Gerin", "Benegrip", "Expec Xarope"]),
])
def test_ordenacao_da_lista(ordem, esperado):
    assert list(tela.buscar_e_ordenar(_lista(), "", ordem)["produto"]) == esperado


def test_textos_das_colunas_usam_un_sem_ponto():
    row = {"grupo": ra.GRUPO_NA_LOJA, "unidades_antes": 2.0, "faturamento_antes": 90.0, "unidades_depois": 1.0, "faturamento_depois": 45.0}
    assert tela._texto_antes(row) == "2 un · R$ 90"
    assert tela._texto_depois(row) == "1 un · R$ 45"
    assert tela._texto_depois({**row, "unidades_depois": 0}) == "0 un"


def test_csv_abre_no_excel_em_portugues():
    tabela = pd.DataFrame([{
        "produto": "Á", "ean": "1", "grupo": ra.GRUPO_NA_LOJA, "situacao": ra.SITUACAO_CAIU,
        "unidades_antes": 3.3333, "unidades_depois": 3.0, "faturamento_antes": 10.5, "faturamento_depois": 9.0,
        "variacao_unidades": -0.3333, "variacao_pct": -10.0,
    }])
    conteudo = tela.csv_da_lista(tabela)
    assert conteudo.startswith(b"\xef\xbb\xbf")
    texto = conteudo.decode("utf-8-sig")
    assert "Produto;EAN;Grupo" in texto and ";3,3;" in texto and "Em estoque;Caiu" in texto
