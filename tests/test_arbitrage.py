from pathlib import Path
import pytest
from arbitrage import analisar_arbitragem
from calculator import calcular_resultado_arbitragem
from report_generator import exportar_docx, exportar_pdf, exportar_txt


def test_calculadora_moeda_brl_e_projecao():
    calc = calcular_resultado_arbitragem(
        preco_compra=100.0,
        preco_venda=102.0,
        capital_base_usd=1000.0,
        taxa_operacao_pct=0.1,
        taxa_transferencia_usd=1.0,
        moeda="BRL",
        taxa_usd_para_moeda=5.5,
        ciclos_projetados=5,
    )
    assert calc.lucro_liquido_usd == pytest.approx(17.0)
    assert calc.lucro_liquido_moeda == pytest.approx(93.5)
    assert calc.lucro_acumulado_projetado_moeda == pytest.approx(467.5)


def test_fluxo_completo_e_exportacao_txt(tmp_path: Path):
    res = analisar_arbitragem(
        par="BTC/USDT",
        spread_alerta_pct=0.2,
        liquidez_minima_usd=100000.0,
        usar_simulado=True,
        moeda="BRL",
        taxa_usd_para_moeda=5.5,
        ciclos_projetados=3,
        caminho_csv=tmp_path / "hist.csv",
    )
    assert res["alerta_disparado"] is True
    assert res["moeda_resultado"] == "BRL"
    assert res["lucro_liquido_moeda"] > 0

    arq_txt = exportar_txt([res], tmp_path / "rel.txt")
    assert arq_txt.exists()
    assert "BRL" in arq_txt.read_text(encoding="utf-8")


def test_exportacao_docx_e_pdf_quando_disponiveis(tmp_path: Path):
    res = analisar_arbitragem(par="ETH/USDT", usar_simulado=True, moeda="EUR", taxa_usd_para_moeda=0.92)
    try:
        assert exportar_docx([res], tmp_path / "rel.docx").exists()
    except RuntimeError:
        pytest.skip("python-docx nao instalado")
    try:
        assert exportar_pdf([res], tmp_path / "rel.pdf").exists()
    except RuntimeError:
        pytest.skip("fpdf2 nao instalado")
