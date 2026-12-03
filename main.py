import argparse
import json
import sys
from arbitrage import analisar_arbitragem


def main():
    parser = argparse.ArgumentParser(
        description="Monitor de arbitragem de criptomoedas com calculo de spread e filtro de liquidez."
    )
    parser.add_argument("-p", "--par", default="BTC/USDT", help="Par de moedas (padrao: BTC/USDT)")
    parser.add_argument(
        "-s", "--spread", type=float, default=0.5, help="Limite de spread (%%) para alerta (padrao: 0.5)"
    )
    parser.add_argument(
        "-l", "--liquidez", type=float, default=100000.0, help="Volume 24h minimo em USD (padrao: 100000)"
    )
    parser.add_argument(
        "--simulado", action="store_true", help="Usar dados simulados locais"
    )
    args = parser.parse_args()

    try:
        res = analisar_arbitragem(
            par=args.par,
            spread_alerta_pct=args.spread,
            liquidez_minima_usd=args.liquidez,
            usar_simulado=args.simulado,
        )
        print(json.dumps(res, indent=2, ensure_ascii=False))
    except Exception as erro:
        print(f"[ERRO] {erro}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
