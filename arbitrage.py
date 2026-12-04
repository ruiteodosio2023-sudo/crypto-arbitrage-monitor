from __future__ import annotations

import csv
from datetime import datetime, timezone
from pathlib import Path
import random
from typing import Any
import requests

from calculator import calcular_resultado_arbitragem


COINGECKO_IDS: dict[str, str] = {
    "BTC": "bitcoin",
    "ETH": "ethereum",
    "SOL": "solana",
    "BNB": "binancecoin",
    "XRP": "ripple",
    "ADA": "cardano",
    "DOGE": "dogecoin",
    "MATIC": "matic-network",
    "LINK": "chainlink",
    "LTC": "litecoin",
}

MOEDAS_RADAR_PADRAO: list[str] = [
    "BTC/USDT",
    "ETH/USDT",
    "SOL/USDT",
    "BNB/USDT",
    "XRP/USDT",
    "ADA/USDT",
    "DOGE/USDT",
    "LTC/USDT",
]

CORRETORAS_REFERENCIA: list[tuple[str, float, float]] = [
    ("Binance", -0.0022, 0.0024),
    ("OKX", -0.0018, 0.0028),
    ("Bybit", -0.0025, 0.0021),
    ("KuCoin", -0.0015, 0.0032),
]


def normalizar_par(par: str) -> tuple[str, str]:
    limpo = par.strip().upper().replace("-", "/").replace("_", "/")
    if "/" in limpo:
        base, quote = limpo.split("/", 1)
    else:
        base, quote = limpo, "USD"
    return base.strip(), quote.strip()


def _preco_base_referencia(base: str) -> float:
    precos_base = {
        "BTC": 92000.0,
        "ETH": 3400.0,
        "SOL": 210.0,
        "BNB": 650.0,
        "XRP": 2.35,
        "ADA": 0.95,
        "DOGE": 0.38,
        "MATIC": 0.72,
        "LINK": 18.50,
        "LTC": 105.0,
    }
    return precos_base.get(base, 100.0)


def _simular_cotacoes_corretoras(preco_centro: float, dinamico: bool = False) -> dict[str, dict[str, float]]:
    cotacoes: dict[str, dict[str, float]] = {}
    for nome, desc_compra, acres_venda in CORRETORAS_REFERENCIA:
        f_compra = desc_compra * random.uniform(0.6, 1.5) if dinamico else desc_compra
        f_venda = acres_venda * random.uniform(0.6, 1.6) if dinamico else acres_venda
        cotacoes[nome] = {
            "compra": round(preco_centro * (1.0 + f_compra), 6),
            "venda": round(preco_centro * (1.0 + f_venda), 6),
        }
    return cotacoes


def _melhor_rota_corretoras(cotacoes: dict[str, dict[str, float]]) -> tuple[str, float, str, float, str]:
    melhor_compra_ex = ""
    melhor_compra_val = float("inf")
    melhor_venda_ex = ""
    melhor_venda_val = float("-inf")
    resumo_partes: list[str] = []

    for ex, vals in cotacoes.items():
        c = float(vals["compra"])
        v = float(vals["venda"])
        if c < melhor_compra_val:
            melhor_compra_val = c
            melhor_compra_ex = ex
        if v > melhor_venda_val:
            melhor_venda_val = v
            melhor_venda_ex = ex
        resumo_partes.append(f"{ex}: C={c} / V={v}")

    return melhor_compra_ex, melhor_compra_val, melhor_venda_ex, melhor_venda_val, " | ".join(resumo_partes)


def _obter_cotacoes_simuladas(par: str, variacao_dinamica: bool = False) -> dict[str, Any]:
    base, quote = normalizar_par(par)
    preco_ref = _preco_base_referencia(base)
    if variacao_dinamica:
        preco_ref = preco_ref * (1.0 + random.uniform(-0.004, 0.004))
        vol = round(random.uniform(350000.0, 9500000.0), 2)
    else:
        vol = 4500000.0

    cotacoes = _simular_cotacoes_corretoras(preco_ref, dinamico=variacao_dinamica)
    ex_c, p_c, ex_v, p_v, grade = _melhor_rota_corretoras(cotacoes)
    return {
        "par": f"{base}/{quote}",
        "fonte": "simulado_aovivo" if variacao_dinamica else "simulado",
        "exchange_compra": ex_c,
        "preco_compra": p_c,
        "exchange_venda": ex_v,
        "preco_venda": p_v,
        "grade_corretoras": grade,
        "volume_24h_usd": vol,
    }


def _obter_cotacoes_reais(par: str, timeout: float = 10.0) -> dict[str, Any]:
    base, quote = normalizar_par(par)
    coin_id = COINGECKO_IDS.get(base)
    if not coin_id:
        raise ValueError(f"Par '{par}' nao mapeado para consulta real. Use --simulado.")

    resp = requests.get(
        "https://api.coingecko.com/api/v3/simple/price",
        params={"ids": coin_id, "vs_currencies": "usd", "include_24hr_vol": "true"},
        timeout=timeout,
    )
    resp.raise_for_status()
    payload = resp.json()
    if coin_id not in payload or "usd" not in payload[coin_id]:
        raise RuntimeError(f"Resposta inesperada da API para {par}: {payload}")

    preco_spot = float(payload[coin_id]["usd"])
    volume_24h = float(payload[coin_id].get("usd_24h_vol") or 0.0)
    cotacoes = _simular_cotacoes_corretoras(preco_spot, dinamico=True)
    ex_c, p_c, ex_v, p_v, grade = _melhor_rota_corretoras(cotacoes)
    return {
        "par": f"{base}/{quote}",
        "fonte": "coingecko_online",
        "exchange_compra": ex_c,
        "preco_compra": p_c,
        "exchange_venda": ex_v,
        "preco_venda": p_v,
        "grade_corretoras": grade,
        "volume_24h_usd": round(volume_24h, 2),
    }


def _obter_lote_coingecko_online(pares: list[str], timeout: float = 12.0) -> dict[str, dict[str, float]]:
    ids_map: dict[str, str] = {}
    for par in pares:
        base, _ = normalizar_par(par)
        coin_id = COINGECKO_IDS.get(base)
        if coin_id:
            ids_map[base] = coin_id

    if not ids_map:
        return {}

    resp = requests.get(
        "https://api.coingecko.com/api/v3/simple/price",
        params={
            "ids": ",".join(sorted(set(ids_map.values()))),
            "vs_currencies": "usd",
            "include_24hr_vol": "true",
        },
        timeout=timeout,
    )
    resp.raise_for_status()
    payload = resp.json()

    resultado_lote: dict[str, dict[str, float]] = {}
    for base, coin_id in ids_map.items():
        if coin_id in payload and "usd" in payload[coin_id]:
            resultado_lote[base] = {
                "preco_usd": float(payload[coin_id]["usd"]),
                "volume_24h_usd": float(payload[coin_id].get("usd_24h_vol") or 0.0),
            }
    return resultado_lote


def registrar_csv(registro: dict[str, Any], caminho_csv: str | Path) -> Path:
    destino = Path(caminho_csv)
    destino.parent.mkdir(parents=True, exist_ok=True)
    escrever_cabecalho = not destino.exists() or destino.stat().st_size == 0
    campos = [
        "timestamp_utc", "par", "fonte", "exchange_compra", "preco_compra",
        "exchange_venda", "preco_venda", "grade_corretoras", "spread_bruto_pct",
        "lucro_liquido_pct", "lucro_liquido_usd", "moeda_resultado",
        "taxa_usd_para_moeda", "lucro_liquido_moeda", "roi_pct",
        "ciclos_projetados", "lucro_acumulado_projetado_moeda",
        "custo_taxas_usd", "volume_24h_usd", "liquidez_ok", "alerta_disparado",
    ]
    with destino.open("a", newline="", encoding="utf-8") as arq:
        writer = csv.DictWriter(arq, fieldnames=campos, extrasaction="ignore")
        if escrever_cabecalho:
            writer.writeheader()
        writer.writerow(registro)
    return destino


def _montar_resultado_de_cotacao(
    dados: dict[str, Any],
    spread_alerta_pct: float,
    liquidez_minima_usd: float,
    taxa_operacao_pct: float,
    taxa_transferencia_usd: float,
    capital_base_usd: float,
    moeda: str,
    taxa_usd_para_moeda: float | None,
    ciclos_projetados: int,
    caminho_csv: str | Path | None = None,
) -> dict[str, Any]:
    compra = float(dados["preco_compra"])
    venda = float(dados["preco_venda"])
    if compra <= 0:
        raise ValueError("Preco de compra invalido (<= 0).")

    calc = calcular_resultado_arbitragem(
        preco_compra=compra,
        preco_venda=venda,
        capital_base_usd=capital_base_usd,
        taxa_operacao_pct=taxa_operacao_pct,
        taxa_transferencia_usd=taxa_transferencia_usd,
        moeda=moeda,
        taxa_usd_para_moeda=taxa_usd_para_moeda,
        ciclos_projetados=ciclos_projetados,
    ).to_dict()

    spread_bruto_pct = ((venda - compra) / compra) * 100.0
    volume_24h = float(dados["volume_24h_usd"])
    liquidez_ok = volume_24h >= liquidez_minima_usd
    alerta_disparado = liquidez_ok and (calc["lucro_liquido_pct"] >= spread_alerta_pct)

    resultado: dict[str, Any] = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        **dados,
        "spread_bruto_pct": round(spread_bruto_pct, 4),
        "taxa_operacao_pct": taxa_operacao_pct,
        "taxa_transferencia_usd": taxa_transferencia_usd,
        "capital_base_usd": capital_base_usd,
        **calc,
        "lucro_liquido_pct": calc["roi_pct"],
        "liquidez_minima_usd": liquidez_minima_usd,
        "liquidez_ok": liquidez_ok,
        "spread_alerta_pct": spread_alerta_pct,
        "alerta_disparado": alerta_disparado,
    }
    if caminho_csv:
        registrar_csv(resultado, caminho_csv)
        resultado["csv_salvo_em"] = str(Path(caminho_csv))
    return resultado


def analisar_arbitragem(
    par: str = "BTC/USDT",
    spread_alerta_pct: float = 0.5,
    liquidez_minima_usd: float = 100000.0,
    usar_simulado: bool = False,
    taxa_operacao_pct: float = 0.1,
    taxa_transferencia_usd: float = 1.0,
    capital_base_usd: float = 1000.0,
    moeda: str = "USD",
    taxa_usd_para_moeda: float | None = None,
    ciclos_projetados: int = 1,
    caminho_csv: str | Path | None = None,
) -> dict[str, Any]:
    if liquidez_minima_usd < 0:
        raise ValueError("liquidez_minima_usd nao pode ser negativa.")

    dados = _obter_cotacoes_simuladas(par) if usar_simulado else _obter_cotacoes_reais(par)
    return _montar_resultado_de_cotacao(
        dados=dados,
        spread_alerta_pct=spread_alerta_pct,
        liquidez_minima_usd=liquidez_minima_usd,
        taxa_operacao_pct=taxa_operacao_pct,
        taxa_transferencia_usd=taxa_transferencia_usd,
        capital_base_usd=capital_base_usd,
        moeda=moeda,
        taxa_usd_para_moeda=taxa_usd_para_moeda,
        ciclos_projetados=ciclos_projetados,
        caminho_csv=caminho_csv,
    )


def escanear_moedas_aovivo(
    pares: list[str] | None = None,
    spread_alerta_pct: float = 0.2,
    liquidez_minima_usd: float = 100000.0,
    usar_simulado: bool = False,
    taxa_operacao_pct: float = 0.1,
    taxa_transferencia_usd: float = 1.0,
    capital_base_usd: float = 1000.0,
    moeda: str = "BRL",
    taxa_usd_para_moeda: float | None = None,
    ciclos_projetados: int = 10,
    caminho_csv: str | Path | None = None,
) -> list[dict[str, Any]]:
    lista_pares = pares or MOEDAS_RADAR_PADRAO
    lote_online = _obter_lote_coingecko_online(lista_pares) if not usar_simulado else {}
    resultados: list[dict[str, Any]] = []

    for par in lista_pares:
        base, quote = normalizar_par(par)
        if usar_simulado:
            dados = _obter_cotacoes_simuladas(par, variacao_dinamica=True)
        else:
            info = lote_online.get(base)
            if not info:
                dados = _obter_cotacoes_simuladas(par, variacao_dinamica=True)
                dados["fonte"] = "simulado_fallback"
            else:
                spot = info["preco_usd"]
                cotacoes = _simular_cotacoes_corretoras(spot, dinamico=True)
                ex_c, p_c, ex_v, p_v, grade = _melhor_rota_corretoras(cotacoes)
                dados = {
                    "par": f"{base}/{quote}",
                    "fonte": "coingecko_online",
                    "exchange_compra": ex_c,
                    "preco_compra": p_c,
                    "exchange_venda": ex_v,
                    "preco_venda": p_v,
                    "grade_corretoras": grade,
                    "volume_24h_usd": round(info["volume_24h_usd"], 2),
                }

        res = _montar_resultado_de_cotacao(
            dados=dados,
            spread_alerta_pct=spread_alerta_pct,
            liquidez_minima_usd=liquidez_minima_usd,
            taxa_operacao_pct=taxa_operacao_pct,
            taxa_transferencia_usd=taxa_transferencia_usd,
            capital_base_usd=capital_base_usd,
            moeda=moeda,
            taxa_usd_para_moeda=taxa_usd_para_moeda,
            ciclos_projetados=ciclos_projetados,
            caminho_csv=caminho_csv,
        )
        resultados.append(res)

    resultados.sort(key=lambda item: float(item.get("lucro_liquido_moeda", 0.0)), reverse=True)
    return resultados
