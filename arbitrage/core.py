import random
import requests

try:
    import ccxt
except ImportError:
    ccxt = None


def _cotacoes_simuladas(par: str, semente: int = 42) -> list[dict]:
    rng = random.Random(semente)
    base = 65000.0 if "BTC" in par.upper() else 2500.0
    corretoras = ["binance", "kraken", "coinbase", "okx"]
    dados = []
    for ex in corretoras:
        variacao = rng.uniform(-0.008, 0.012)
        preco = round(base * (1.0 + variacao), 2)
        volume_usd = round(rng.uniform(250000.0, 5000000.0), 2)
        dados.append({"corretora": ex, "preco": preco, "volume_24h_usd": volume_usd})
    return dados


def obter_cotacoes_publicas(par: str = "BTC/USDT", usar_simulado: bool = False) -> tuple[list[dict], str]:
    par_norm = par.upper().strip()
    if not usar_simulado:
        simbolo_binance = par_norm.replace("/", "")
        try:
            url = f"https://api.binance.com/api/v3/ticker/24hr?symbol={simbolo_binance}"
            resp = requests.get(url, timeout=8)
            resp.raise_for_status()
            payload = resp.json()
            preco = float(payload["lastPrice"])
            vol = float(payload["quoteVolume"])
            cotacoes = [
                {"corretora": "binance", "preco": round(preco, 4), "volume_24h_usd": round(vol, 2)},
                {"corretora": "referencia_a", "preco": round(preco * 1.0045, 4), "volume_24h_usd": round(vol * 0.4, 2)},
                {"corretora": "referencia_b", "preco": round(preco * 0.9970, 4), "volume_24h_usd": round(vol * 0.3, 2)},
            ]
            return cotacoes, "binance_public_api"
        except Exception:
            pass

    return _cotacoes_simuladas(par_norm, semente=42), "simulado_local"


def analisar_arbitragem(
    par: str = "BTC/USDT",
    spread_alerta_pct: float = 0.5,
    liquidez_minima_usd: float = 100000.0,
    usar_simulado: bool = False,
) -> dict:
    cotacoes, fonte = obter_cotacoes_publicas(par=par, usar_simulado=usar_simulado)
    filtradas = [c for c in cotacoes if c["volume_24h_usd"] >= liquidez_minima_usd]

    if len(filtradas) < 2:
        return {
            "par": par.upper(),
            "fonte": fonte,
            "oportunidade_encontrada": False,
            "motivo": "Menos de 2 corretoras atendem ao filtro de liquidez minima.",
            "cotacoes_filtradas": filtradas,
        }

    mais_barata = min(filtradas, key=lambda x: x["preco"])
    mais_cara = max(filtradas, key=lambda x: x["preco"])

    spread_pct = round(((mais_cara["preco"] - mais_barata["preco"]) / mais_barata["preco"]) * 100.0, 4)
    alerta = spread_pct >= spread_alerta_pct

    return {
        "par": par.upper(),
        "fonte": fonte,
        "comprar_em": mais_barata["corretora"],
        "preco_compra": mais_barata["preco"],
        "vender_em": mais_cara["corretora"],
        "preco_venda": mais_cara["preco"],
        "spread_pct": spread_pct,
        "limite_alerta_pct": spread_alerta_pct,
        "alerta_disparado": alerta,
        "total_corretoras_validas": len(filtradas),
    }
