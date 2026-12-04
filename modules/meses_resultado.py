"""Meses do "depois" do Resultado da ação: um Retrato de Vendas e um Estoque
atualizado por mês, dentro da pasta do ciclo (loja/mês do planograma).

Nome dos arquivos: "retrato_vendas_2026-12.xlsx", "estoque_atualizado_2026-12.xlsx".
Ciclos enviados antes disso têm "retrato_vendas.xlsx"/"estoque_atualizado.xlsx",
sem mês no nome ("legado"): valem como o mês registrado no metadata.json
(retrato_vendas_periodo / retrato_vendas_ano_mes) ou, sem isso, o mês seguinte
ao do planograma.

O período de vendas de cada mês fica em metadata.json, em
"resultado_meses": {"2026-12": {"inicio", "fim", "origem"}}.

Sem dependência de Streamlit — testável isoladamente.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, timedelta

from modules.file_resolver import _dividir_nome_extensao, _normalizar_nome

RETRATO = "retrato_vendas"
ESTOQUE_ATUALIZADO = "estoque_atualizado"
CHAVES = (RETRATO, ESTOQUE_ATUALIZADO)
CHAVE_METADATA = "resultado_meses"

# Ordem de preferência de extensão (a mesma de config.FILE_SPECS).
_EXTENSOES = (".xlsx", ".xls")
_MES_NO_NOME = re.compile(r"(\d{4})_(\d{2})")


@dataclass(frozen=True)
class ArquivoMes:
    caminho: str
    legado: bool  # sem mês no nome (envio anterior aos vários meses)


# ---------------------------------------------------------------------------
# Meses
# ---------------------------------------------------------------------------

def mes_seguinte(mes: str) -> str:
    ano, m = (int(p) for p in mes.split("-"))
    return f"{ano + 1:04d}-01" if m == 12 else f"{ano:04d}-{m + 1:02d}"


def mes_anterior(mes: str) -> str:
    ano, m = (int(p) for p in mes.split("-"))
    return f"{ano - 1:04d}-12" if m == 1 else f"{ano:04d}-{m - 1:02d}"


def primeiro_e_ultimo_dia(mes: str) -> tuple[date, date]:
    ano, m = (int(p) for p in mes.split("-"))
    inicio = date(ano, m, 1)
    fim = (inicio.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
    return inicio, fim


def e_mes_inteiro(inicio: date, fim: date) -> bool:
    return (inicio, fim) == primeiro_e_ultimo_dia(inicio.strftime("%Y-%m"))


def opcoes_de_mes(mes_planograma: str, mes_atual: str) -> list[str]:
    """Meses aceitos no pop-up, do mais novo ao mais antigo: do mês do
    planograma (inclusive) até o mês atual. Antes do planograma não existe
    "depois"."""
    opcoes, mes = [], mes_planograma
    while mes <= max(mes_atual, mes_planograma):
        opcoes.append(mes)
        mes = mes_seguinte(mes)
    return opcoes[::-1]


# ---------------------------------------------------------------------------
# Nome dos arquivos
# ---------------------------------------------------------------------------

def nome_arquivo(chave: str, mes: str, extensao: str) -> str:
    return f"{chave}_{mes}{extensao.lower()}"


def identificar(nome: str) -> tuple[str, str | None] | None:
    """(chave, mês) de um nome de arquivo; mês None = arquivo legado. None se o
    arquivo não for Retrato nem Estoque atualizado. Mesma tolerância de nome
    do resto do app (maiúsculas, acentos, espaços, traços)."""
    base, extensao = _dividir_nome_extensao(nome)
    if extensao not in _EXTENSOES:
        return None
    base_norm = _normalizar_nome(base)
    for chave in CHAVES:
        if chave not in base_norm:
            continue
        resto = base_norm.split(chave, 1)[1]
        achado = _MES_NO_NOME.search(resto)
        if achado and 1 <= int(achado.group(2)) <= 12:
            return chave, f"{achado.group(1)}-{achado.group(2)}"
        return chave, None
    return None


def mes_legado(metadata: dict | None, mes_planograma: str) -> str:
    """Mês dos arquivos sem mês no nome."""
    metadata = metadata or {}
    periodo = metadata.get("retrato_vendas_periodo")
    if isinstance(periodo, dict):
        try:
            return date.fromisoformat(periodo["inicio"]).strftime("%Y-%m")
        except (KeyError, TypeError, ValueError):
            pass
    ano_mes = metadata.get("retrato_vendas_ano_mes")
    if isinstance(ano_mes, str) and re.fullmatch(r"\d{4}-\d{2}", ano_mes):
        return ano_mes
    return mes_seguinte(mes_planograma)


def meses_do_ciclo(
    arquivos: list[tuple[str, str]], metadata: dict | None, mes_planograma: str
) -> dict[str, dict[str, ArquivoMes]]:
    """{mês: {chave: ArquivoMes}} a partir de (nome, caminho) dos arquivos da
    pasta do ciclo. Arquivo com mês no nome vence o legado do mesmo mês; entre
    extensões, vale a ordem de preferência (.xlsx antes de .xls)."""
    escolhidos: dict[tuple[str, str], tuple[tuple[int, int], ArquivoMes]] = {}
    for nome, caminho in arquivos:
        achado = identificar(nome)
        if achado is None:
            continue
        chave, mes = achado
        legado = mes is None
        mes = mes or mes_legado(metadata, mes_planograma)
        prioridade = (int(legado), _EXTENSOES.index(_dividir_nome_extensao(nome)[1]))
        atual = escolhidos.get((mes, chave))
        if atual is None or prioridade < atual[0]:
            escolhidos[(mes, chave)] = (prioridade, ArquivoMes(caminho, legado))

    meses: dict[str, dict[str, ArquivoMes]] = {}
    for (mes, chave), (_, arquivo) in escolhidos.items():
        meses.setdefault(mes, {})[chave] = arquivo
    return dict(sorted(meses.items()))


def faltando(arquivos_do_mes: dict) -> list[str]:
    return [chave for chave in CHAVES if chave not in arquivos_do_mes]


# ---------------------------------------------------------------------------
# Mês sugerido no pop-up do Upload
# ---------------------------------------------------------------------------

def mes_sugerido(
    mes_do_retrato: str | None,
    meses: dict[str, dict],
    mes_planograma: str,
    mes_atual: str,
) -> str:
    """Mês que o pop-up já traz marcado. Com Retrato: o mês lido do arquivo.
    Só com Estoque atualizado: o mês mais recente que tem Retrato e ainda não
    tem Estoque; senão o mês seguinte ao último enviado; senão o mês seguinte
    ao do planograma. Sempre dentro de opcoes_de_mes()."""
    opcoes = opcoes_de_mes(mes_planograma, mes_atual)
    if mes_do_retrato:
        sugerido = mes_do_retrato
    else:
        sem_estoque = [m for m, arqs in meses.items() if RETRATO in arqs and ESTOQUE_ATUALIZADO not in arqs]
        if sem_estoque:
            sugerido = max(sem_estoque)
        elif meses:
            sugerido = mes_seguinte(max(meses))
        else:
            sugerido = mes_seguinte(mes_planograma)
    if sugerido in opcoes:
        return sugerido
    return opcoes[0] if sugerido > opcoes[0] else opcoes[-1]


# ---------------------------------------------------------------------------
# Período de vendas de um mês
# ---------------------------------------------------------------------------

def _datas(periodo) -> tuple[date, date] | None:
    if not isinstance(periodo, dict):
        return None
    try:
        return date.fromisoformat(periodo["inicio"]), date.fromisoformat(periodo["fim"])
    except (KeyError, TypeError, ValueError):
        return None


def periodo_registrado(metadata: dict | None, mes: str, legado: bool) -> tuple[date, date] | None:
    """Período gravado no envio. O Retrato legado usa o período antigo do
    metadata.json. None quando não há registro — quem chama tenta o rodapé do
    próprio arquivo e, por último, o mês inteiro."""
    metadata = metadata or {}
    registrado = _datas((metadata.get(CHAVE_METADATA) or {}).get(mes))
    if registrado:
        return registrado
    if legado:
        return _datas(metadata.get("retrato_vendas_periodo"))
    return None


def periodo_para_envio(mes: str, periodo_do_arquivo: tuple[date, date] | None) -> dict:
    """Período gravado ao enviar um Retrato para `mes`. O do rodapé do arquivo
    vale quando começa nesse mês; se o consultor escolheu outro mês, vale o
    mês inteiro escolhido."""
    if periodo_do_arquivo and periodo_do_arquivo[0].strftime("%Y-%m") == mes:
        inicio, fim = periodo_do_arquivo
        origem = "arquivo"
    else:
        inicio, fim = primeiro_e_ultimo_dia(mes)
        origem = "informado"
    return {"inicio": inicio.isoformat(), "fim": fim.isoformat(), "origem": origem}


def registrar_periodo(metadata: dict, mes: str, periodo: dict) -> dict:
    metadata.setdefault(CHAVE_METADATA, {})[mes] = {k: periodo[k] for k in ("inicio", "fim", "origem")}
    return metadata


def esquecer_mes(metadata: dict, mes: str, tinha_legado: bool) -> dict:
    """Tira o mês do metadata.json ao remover os arquivos dele. Se um dos
    arquivos era legado, o período antigo também sai."""
    (metadata.get(CHAVE_METADATA) or {}).pop(mes, None)
    if tinha_legado:
        metadata.pop("retrato_vendas_periodo", None)
        metadata.pop("retrato_vendas_ano_mes", None)
    return metadata
