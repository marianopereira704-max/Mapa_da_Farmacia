"""
Envia por e-mail os relatórios de conferência já gerados, com um resumo dos
checks no corpo. Chamado pelo gerar_relatorios_semanais.ps1 toda segunda,
depois de gerar as planilhas.

Uso:
    python scripts/enviar_relatorios_email.py relatorios/relatorio_conferencia_2026-11.xlsx [...]

Lê a seção [email] do .streamlit/secrets.toml (Gmail):
    [email]
    remetente = "conta@gmail.com"
    senha_app = "abcd efgh ijkl mnop"   # senha de app do Google, não a senha da conta
    destinatarios = ["pessoa@empresa.com.br"]

A senha de app exige verificação em duas etapas na conta e é criada em
https://myaccount.google.com/apppasswords.
"""

from __future__ import annotations

import argparse
import smtplib
import sys
from datetime import datetime
from email.message import EmailMessage
from pathlib import Path

from openpyxl import load_workbook

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # permite rodar de qualquer lugar

from scripts import relatorio_mensal as rm

SERVIDOR_SMTP = "smtp.gmail.com"
PORTA_SMTP = 465
TIPO_XLSX = ("application", "vnd.openxmlformats-officedocument.spreadsheetml.sheet")


def _resumo(caminho: Path) -> str:
    """Uma linha com o total de lojas e os ✅ de cada item, lida da aba Checklist."""
    wb = load_workbook(caminho, read_only=True)
    try:
        checklist = next((ws for ws in wb.worksheets if ws.title.startswith("Checklist")), None)
        if checklist is None:
            return caminho.name
        linhas = list(checklist.iter_rows(values_only=True))
        cabecalho, dados = linhas[0], linhas[1:]
        itens = [
            f"{rotulo}: {sum(linha[cabecalho.index(rotulo)] == '✅' for linha in dados)}"
            for rotulo in rm.ROTULOS_COLUNA.values() if rotulo in cabecalho
        ]
        fora = next((ws for ws in wb.worksheets if ws.title.startswith("Fora da rede")), None)
        qtd_fora = sum(1 for _ in fora.iter_rows(min_row=2)) if fora else 0
        extra = f" (+ {qtd_fora} fora da rede)" if qtd_fora else ""
        return f"• {caminho.name}: {len(dados)} lojas{extra}\n  ✅ " + " | ".join(itens)
    finally:
        wb.close()


def main():
    parser = argparse.ArgumentParser(description="Envia os relatórios de conferência por e-mail.")
    parser.add_argument("arquivos", nargs="+", type=Path)
    args = parser.parse_args()

    cfg = rm._carregar_secrets().get("email", {})
    destinatarios = cfg.get("destinatarios") or []
    if isinstance(destinatarios, str):
        destinatarios = [destinatarios]
    if not (cfg.get("remetente") and cfg.get("senha_app") and destinatarios):
        raise SystemExit("E-mail não configurado: preencha remetente, senha_app e destinatarios em [email] no secrets.toml.")

    agora = datetime.now()
    msg = EmailMessage()
    msg["Subject"] = f"Relatórios de conferência - Mapa da Farmácia ({agora:%d/%m/%Y})"
    msg["From"] = cfg["remetente"]
    msg["To"] = ", ".join(destinatarios)
    msg.set_content(
        "Bom dia,\n\n"
        f"Seguem os relatórios de conferência gerados em {agora:%d/%m/%Y} às {agora:%H:%M}.\n\n"
        + "\n\n".join(_resumo(caminho) for caminho in args.arquivos)
        + "\n\nO relatório \"ultima_atualizacao\" também conta o que a loja lançou na pasta do mês "
        "anterior depois que o mês começou; esses itens aparecem em âmbar.\n\n"
        "Envio automático do Mapa da Farmácia.\n"
    )
    for caminho in args.arquivos:
        msg.add_attachment(caminho.read_bytes(), maintype=TIPO_XLSX[0], subtype=TIPO_XLSX[1], filename=caminho.name)

    try:
        with smtplib.SMTP_SSL(SERVIDOR_SMTP, PORTA_SMTP, timeout=120) as smtp:
            smtp.login(cfg["remetente"], cfg["senha_app"].replace(" ", ""))
            smtp.send_message(msg)
    except (smtplib.SMTPException, OSError) as e:
        raise SystemExit(f"Falha ao enviar o e-mail: {e}")
    print(f"E-mail enviado para {', '.join(destinatarios)} com {len(args.arquivos)} anexo(s).")


if __name__ == "__main__":
    main()
