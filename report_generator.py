from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any


def _resumo_linhas(registros: list[dict[str, Any]], titulo: str) -> list[str]:
    total = len(registros)
    alertas = sum(1 for r in registros if r.get("alerta_disparado"))
    moeda = str(registros[0].get("moeda_resultado", "USD")) if registros else "USD"
    lucro_medio_moeda = (
        sum(float(r.get("lucro_liquido_moeda", r.get("lucro_liquido_usd", 0.0))) for r in registros) / total
        if total
        else 0.0
    )
    lucro_medio_pct = (
        sum(float(r.get("lucro_liquido_pct", r.get("roi_pct", 0.0))) for r in registros) / total
        if total
        else 0.0
    )

    linhas = [
        titulo,
        f"Gerado em: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}",
        f"Moeda: {moeda} | Total de analises: {total} | Alertas: {alertas}",
        f"Lucro liquido medio: {moeda} {lucro_medio_moeda:.4f} ({lucro_medio_pct:.4f}%)",
        "-" * 90,
    ]

    for idx, reg in enumerate(registros, start=1):
        m = str(reg.get("moeda_resultado", "USD"))
        liq_m = reg.get("lucro_liquido_moeda", reg.get("lucro_liquido_usd"))
        liq_pct = reg.get("lucro_liquido_pct", reg.get("roi_pct"))
        proj_m = reg.get("lucro_acumulado_projetado_moeda", liq_m)
        proj_pct = reg.get("lucro_acumulado_projetado_pct", liq_pct)
        linhas.append(
            f"[{idx}] {reg.get('timestamp_utc')} | Par: {reg.get('par')} | "
            f"Spread: {reg.get('spread_bruto_pct')}% | "
            f"Liq.: {m} {liq_m} ({liq_pct}%) | "
            f"Proj. ({reg.get('ciclos_projetados', 1)}x): {m} {proj_m} ({proj_pct}%) | "
            f"Alerta: {reg.get('alerta_disparado')}"
        )
    return linhas


def exportar_txt(
    registros: list[dict[str, Any]],
    caminho_arquivo: str | Path,
    titulo: str = "RELATORIO DE MONITORAMENTO DE ARBITRAGEM",
) -> Path:
    destino = Path(caminho_arquivo)
    if destino.suffix.lower() != ".txt":
        destino = destino.with_suffix(".txt")
    destino.parent.mkdir(parents=True, exist_ok=True)
    conteudo = "\n".join(_resumo_linhas(registros, titulo)) + "\n"
    destino.write_text(conteudo, encoding="utf-8")
    return destino


def exportar_docx(
    registros: list[dict[str, Any]],
    caminho_arquivo: str | Path,
    titulo: str = "Relatorio de Monitoramento de Arbitragem",
) -> Path:
    try:
        from docx import Document
    except ImportError as exc:
        raise RuntimeError(
            "Biblioteca 'python-docx' nao instalada. Execute: python -m pip install python-docx"
        ) from exc

    destino = Path(caminho_arquivo)
    if destino.suffix.lower() != ".docx":
        destino = destino.with_suffix(".docx")
    destino.parent.mkdir(parents=True, exist_ok=True)

    doc = Document()
    doc.add_heading(titulo, level=1)
    doc.add_paragraph(f"Gerado em: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}")

    total = len(registros)
    alertas = sum(1 for r in registros if r.get("alerta_disparado"))
    doc.add_paragraph(f"Total de registros: {total} | Alertas disparados: {alertas}")

    if registros:
        tabela = doc.add_table(rows=1, cols=7)
        cabecalhos = [
            "Hora (UTC)",
            "Par",
            "Spread %",
            "Lucro Liq. (Valor)",
            "Lucro Liq. (%)",
            "Proj. Ciclos (Valor / %)",
            "Alerta",
        ]
        for i, h in enumerate(cabecalhos):
            tabela.rows[0].cells[i].text = h

        for r in registros:
            m = str(r.get("moeda_resultado", "USD"))
            liq_m = r.get("lucro_liquido_moeda", r.get("lucro_liquido_usd"))
            liq_pct = r.get("lucro_liquido_pct", r.get("roi_pct"))
            proj_m = r.get("lucro_acumulado_projetado_moeda", liq_m)
            proj_pct = r.get("lucro_acumulado_projetado_pct", liq_pct)
            celulas = tabela.add_row().cells
            celulas[0].text = str(r.get("timestamp_utc", ""))
            celulas[1].text = str(r.get("par", ""))
            celulas[2].text = f"{r.get('spread_bruto_pct')}%"
            celulas[3].text = f"{m} {liq_m}"
            celulas[4].text = f"{liq_pct}%"
            celulas[5].text = f"{m} {proj_m} ({proj_pct}%)"
            celulas[6].text = "SIM" if r.get("alerta_disparado") else "NAO"

    doc.save(str(destino))
    return destino


def exportar_pdf(
    registros: list[dict[str, Any]],
    caminho_arquivo: str | Path,
    titulo: str = "Relatorio de Monitoramento de Arbitragem",
) -> Path:
    try:
        from fpdf import FPDF
    except ImportError as exc:
        raise RuntimeError(
            "Biblioteca 'fpdf2' nao instalada. Execute: python -m pip install fpdf2"
        ) from exc

    destino = Path(caminho_arquivo)
    if destino.suffix.lower() != ".pdf":
        destino = destino.with_suffix(".pdf")
    destino.parent.mkdir(parents=True, exist_ok=True)

    pdf = FPDF(orientation="L", unit="mm", format="A4")
    pdf.set_auto_page_break(auto=True, margin=12)
    pdf.add_page()

    pdf.set_font("Helvetica", "B", 14)
    pdf.cell(0, 10, titulo, ln=True)

    pdf.set_font("Helvetica", "", 9)
    total = len(registros)
    alertas = sum(1 for r in registros if r.get("alerta_disparado"))
    pdf.cell(
        0,
        6,
        f"Gerado em: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')} | Total: {total} | Alertas: {alertas}",
        ln=True,
    )
    pdf.ln(3)

    pdf.set_font("Helvetica", "B", 8)
    colunas = [
        ("UTC", 42),
        ("Par", 22),
        ("Spread %", 22),
        ("Moeda", 18),
        ("Lucro Liq.", 32),
        ("Liq. %", 22),
        ("Proj. Ciclos", 34),
        ("Proj. %", 22),
        ("Alerta", 18),
    ]
    for nome, largura in colunas:
        pdf.cell(largura, 7, nome, border=1)
    pdf.ln()

    pdf.set_font("Helvetica", "", 8)
    for r in registros:
        m = str(r.get("moeda_resultado", "USD"))
        liq_m = r.get("lucro_liquido_moeda", r.get("lucro_liquido_usd"))
        liq_pct = r.get("lucro_liquido_pct", r.get("roi_pct"))
        proj_m = r.get("lucro_acumulado_projetado_moeda", liq_m)
        proj_pct = r.get("lucro_acumulado_projetado_pct", liq_pct)
        valores = [
            str(r.get("timestamp_utc", ""))[:19],
            str(r.get("par", "")),
            f"{r.get('spread_bruto_pct', '')}%",
            m,
            str(liq_m),
            f"{liq_pct}%",
            str(proj_m),
            f"{proj_pct}%",
            "SIM" if r.get("alerta_disparado") else "NAO",
        ]
        for val, (_, largura) in zip(valores, colunas):
            pdf.cell(largura, 6, val, border=1)
        pdf.ln()

    pdf.output(str(destino))
    return destino
