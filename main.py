import argparse
import json
import sys
import time
from arbitrage import analisar_arbitragem
from report_generator import exportar_docx, exportar_pdf, exportar_txt


def _tocar_alerta_sonoro() -> None:
    try:
        import winsound
        winsound.Beep(1100, 220)
    except Exception:
        print("\a", end="", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Monitor de arbitragem com calculadora por moeda, lucro liquido, loop e exportacao."
    )
    parser.add_argument("--gui", action="store_true", help="Abre a interface grafica profissional")
    parser.add_argument("-p", "--par", default="BTC/USDT", help="Par de moedas (padrao: BTC/USDT)")
    parser.add_argument("-s", "--spread", type=float, default=0.5, help="Limite minimo de ROI/lucro liquido (%%)")
    parser.add_argument("-l", "--liquidez", type=float, default=100000.0, help="Volume 24h minimo em USD")
    parser.add_argument("--taxa-pct", type=float, default=0.1, help="Taxa percentual por lado")
    parser.add_argument("--taxa-fixa", type=float, default=1.0, help="Taxa fixa de transferencia em USD")
    parser.add_argument("--capital", type=float, default=1000.0, help="Capital base em USD")
    parser.add_argument("--moeda", default="USD", help="Moeda para calculadora de resultado: USD, BRL, EUR")
    parser.add_argument("--cambio", type=float, default=None, help="Taxa de cambio 1 USD -> moeda escolhida")
    parser.add_argument("--ciclos", type=int, default=1, help="Quantidade de ciclos para projecao")
    parser.add_argument("--intervalo", type=float, default=0.0, help="Intervalo em segundos entre ciclos")
    parser.add_argument("--vezes", type=int, default=1, help="Numero de ciclos quando --intervalo > 0")
    parser.add_argument("--csv", default="", help="Arquivo CSV para salvar historico")
    parser.add_argument("--exportar-txt", default="", help="Exporta relatorio em .txt ao finalizar")
    parser.add_argument("--exportar-docx", default="", help="Exporta relatorio em .docx ao finalizar")
    parser.add_argument("--exportar-pdf", default="", help="Exporta relatorio em .pdf ao finalizar")
    parser.add_argument("--som", action="store_true", help="Emite bipe quando alerta_disparado for verdadeiro")
    parser.add_argument("--simulado", action="store_true", help="Usar dados simulados locais")
    args = parser.parse_args()

    if args.gui:
        from gui_app import abrir_interface
        abrir_interface()
        return

    historico: list[dict] = []
    ciclo = 0
    try:
        while True:
            ciclo += 1
            res = analisar_arbitragem(
                par=args.par,
                spread_alerta_pct=args.spread,
                liquidez_minima_usd=args.liquidez,
                usar_simulado=args.simulado,
                taxa_operacao_pct=args.taxa_pct,
                taxa_transferencia_usd=args.taxa_fixa,
                capital_base_usd=args.capital,
                moeda=args.moeda,
                taxa_usd_para_moeda=args.cambio,
                ciclos_projetados=args.ciclos,
                caminho_csv=args.csv or None,
            )
            historico.append(res)
            status = "ALERTA!" if res["alerta_disparado"] else "sem_alerta"
            print(f"\n--- Ciclo {ciclo} [{status}] ---")
            print(json.dumps(res, indent=2, ensure_ascii=False))

            if res["alerta_disparado"] and args.som:
                _tocar_alerta_sonoro()
            if args.intervalo <= 0 or (args.vezes > 0 and ciclo >= args.vezes):
                break
            time.sleep(args.intervalo)

        if args.exportar_txt:
            print(f"TXT salvo em: {exportar_txt(historico, args.exportar_txt)}")
        if args.exportar_docx:
            print(f"DOCX salvo em: {exportar_docx(historico, args.exportar_docx)}")
        if args.exportar_pdf:
            print(f"PDF salvo em: {exportar_pdf(historico, args.exportar_pdf)}")
    except KeyboardInterrupt:
        print("\nMonitor interrompido pelo usuario.")
        sys.exit(0)
    except Exception as erro:
        print(f"[ERRO] {erro}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
