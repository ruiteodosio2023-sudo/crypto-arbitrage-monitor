from __future__ import annotations

from dataclasses import dataclass
from typing import Any


TAXAS_USD_PARA_MOEDA_PADRAO: dict[str, float] = {
    "USD": 1.0,
    "BRL": 5.50,
    "EUR": 0.92,
}


@dataclass(frozen=True)
class ResultadoInvestimento:
    moeda: str
    taxa_usd_para_moeda: float
    capital_investido_usd: float
    capital_investido_moeda: float
    spread_bruto_pct: float
    lucro_bruto_usd: float
    lucro_bruto_moeda: float
    lucro_bruto_pct: float
    custo_taxas_usd: float
    custo_taxas_moeda: float
    custo_taxas_pct: float
    lucro_liquido_usd: float
    lucro_liquido_moeda: float
    lucro_liquido_pct: float
    roi_pct: float
    ciclos_projetados: int
    lucro_acumulado_projetado_usd: float
    lucro_acumulado_projetado_moeda: float
    lucro_acumulado_projetado_pct: float
    saldo_final_projetado_moeda: float
    retorno_total_projetado_pct: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "moeda_resultado": self.moeda,
            "taxa_usd_para_moeda": round(self.taxa_usd_para_moeda, 6),
            "capital_investido_usd": round(self.capital_investido_usd, 4),
            "capital_investido_moeda": round(self.capital_investido_moeda, 4),
            "spread_bruto_pct": round(self.spread_bruto_pct, 4),
            "lucro_bruto_usd": round(self.lucro_bruto_usd, 4),
            "lucro_bruto_moeda": round(self.lucro_bruto_moeda, 4),
            "lucro_bruto_pct": round(self.lucro_bruto_pct, 4),
            "custo_taxas_usd": round(self.custo_taxas_usd, 4),
            "custo_taxas_moeda": round(self.custo_taxas_moeda, 4),
            "custo_taxas_pct": round(self.custo_taxas_pct, 4),
            "lucro_liquido_usd": round(self.lucro_liquido_usd, 4),
            "lucro_liquido_moeda": round(self.lucro_liquido_moeda, 4),
            "lucro_liquido_pct": round(self.lucro_liquido_pct, 4),
            "roi_pct": round(self.roi_pct, 4),
            "ciclos_projetados": self.ciclos_projetados,
            "lucro_acumulado_projetado_usd": round(self.lucro_acumulado_projetado_usd, 4),
            "lucro_acumulado_projetado_moeda": round(self.lucro_acumulado_projetado_moeda, 4),
            "lucro_acumulado_projetado_pct": round(self.lucro_acumulado_projetado_pct, 4),
            "saldo_final_projetado_moeda": round(self.saldo_final_projetado_moeda, 4),
            "retorno_total_projetado_pct": round(self.retorno_total_projetado_pct, 4),
        }


def calcular_resultado_arbitragem(
    preco_compra: float,
    preco_venda: float,
    capital_base_usd: float = 1000.0,
    taxa_operacao_pct: float = 0.1,
    taxa_transferencia_usd: float = 1.0,
    moeda: str = "USD",
    taxa_usd_para_moeda: float | None = None,
    ciclos_projetados: int = 1,
) -> ResultadoInvestimento:
    if preco_compra <= 0 or preco_venda <= 0:
        raise ValueError("Precos de compra e venda devem ser maiores que zero.")
    if capital_base_usd <= 0:
        raise ValueError("capital_base_usd deve ser maior que zero.")
    if taxa_operacao_pct < 0 or taxa_transferencia_usd < 0:
        raise ValueError("Taxas nao podem ser negativas.")
    if ciclos_projetados < 1:
        raise ValueError("ciclos_projetados deve ser pelo menos 1.")

    moeda_norm = (moeda or "USD").strip().upper()
    if taxa_usd_para_moeda is None:
        taxa_cambio = TAXAS_USD_PARA_MOEDA_PADRAO.get(moeda_norm, 1.0)
    else:
        taxa_cambio = float(taxa_usd_para_moeda)

    if taxa_cambio <= 0:
        raise ValueError("taxa_usd_para_moeda deve ser maior que zero.")
    if moeda_norm == "USD":
        taxa_cambio = 1.0

    variacao_fracao = (preco_venda - preco_compra) / preco_compra
    spread_bruto_pct = variacao_fracao * 100.0
    lucro_bruto_usd = capital_base_usd * variacao_fracao
    lucro_bruto_pct = (lucro_bruto_usd / capital_base_usd) * 100.0
    custo_taxas_usd = (capital_base_usd * ((taxa_operacao_pct * 2.0) / 100.0)) + taxa_transferencia_usd
    custo_taxas_pct = (custo_taxas_usd / capital_base_usd) * 100.0
    lucro_liquido_usd = lucro_bruto_usd - custo_taxas_usd
    lucro_liquido_pct = (lucro_liquido_usd / capital_base_usd) * 100.0
    roi_pct = lucro_liquido_pct

    capital_investido_moeda = capital_base_usd * taxa_cambio
    lucro_bruto_moeda = lucro_bruto_usd * taxa_cambio
    custo_taxas_moeda = custo_taxas_usd * taxa_cambio
    lucro_liquido_moeda = lucro_liquido_usd * taxa_cambio

    lucro_acumulado_projetado_usd = lucro_liquido_usd * ciclos_projetados
    lucro_acumulado_projetado_moeda = lucro_liquido_moeda * ciclos_projetados
    lucro_acumulado_projetado_pct = (lucro_acumulado_projetado_usd / capital_base_usd) * 100.0
    saldo_final_projetado_moeda = capital_investido_moeda + lucro_acumulado_projetado_moeda
    retorno_total_projetado_pct = (saldo_final_projetado_moeda / capital_investido_moeda) * 100.0

    return ResultadoInvestimento(
        moeda=moeda_norm,
        taxa_usd_para_moeda=taxa_cambio,
        capital_investido_usd=capital_base_usd,
        capital_investido_moeda=capital_investido_moeda,
        spread_bruto_pct=spread_bruto_pct,
        lucro_bruto_usd=lucro_bruto_usd,
        lucro_bruto_moeda=lucro_bruto_moeda,
        lucro_bruto_pct=lucro_bruto_pct,
        custo_taxas_usd=custo_taxas_usd,
        custo_taxas_moeda=custo_taxas_moeda,
        custo_taxas_pct=custo_taxas_pct,
        lucro_liquido_usd=lucro_liquido_usd,
        lucro_liquido_moeda=lucro_liquido_moeda,
        lucro_liquido_pct=lucro_liquido_pct,
        roi_pct=roi_pct,
        ciclos_projetados=ciclos_projetados,
        lucro_acumulado_projetado_usd=lucro_acumulado_projetado_usd,
        lucro_acumulado_projetado_moeda=lucro_acumulado_projetado_moeda,
        lucro_acumulado_projetado_pct=lucro_acumulado_projetado_pct,
        saldo_final_projetado_moeda=saldo_final_projetado_moeda,
        retorno_total_projetado_pct=retorno_total_projetado_pct,
    )


def formatar_moeda(valor: float, moeda: str) -> str:
    simbolos = {"USD": "$", "BRL": "R$", "EUR": "€"}
    moeda_norm = moeda.strip().upper()
    simbolo = simbolos.get(moeda_norm, f"{moeda_norm} ")
    return f"{simbolo} {valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
