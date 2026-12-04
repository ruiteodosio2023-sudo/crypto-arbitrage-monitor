from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import subprocess
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import Any

from arbitrage import MOEDAS_RADAR_PADRAO, escanear_moedas_aovivo
from calculator import TAXAS_USD_PARA_MOEDA_PADRAO, formatar_moeda
from report_generator import exportar_docx, exportar_pdf, exportar_txt


class ArbitragePanelApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Crypto Arbitrage Monitor - Valor Investido, Ao Vivo & Relatorios")
        self.root.geometry("1340x780")
        self.root.minsize(1100, 640)

        self.ultimos_resultados: list[dict[str, Any]] = []
        self.historico_relatorio: list[dict[str, Any]] = []
        self.ao_vivo = False
        self._after_id: str | None = None

        self._construir_interface()

    def _construir_interface(self) -> None:
        style = ttk.Style(self.root)
        style.theme_use("clam")

        topo = ttk.Frame(self.root, padding=(12, 10, 12, 6))
        topo.pack(fill="x")
        ttk.Label(
            topo,
            text="MONITOR DE MOEDAS AO VIVO / ONLINE, VALOR INVESTIDO & RELATORIOS",
            font=("Segoe UI", 12, "bold"),
        ).pack(side="left")
        self.lbl_status = ttk.Label(
            topo,
            text="Status: Pronto",
            font=("Segoe UI", 10, "bold"),
            foreground="#0f766e",
        )
        self.lbl_status.pack(side="right")

        cfg = ttk.LabelFrame(self.root, text="Valor Investido na Moeda Escolhida, Moedas e Parametros", padding=8)
        cfg.pack(fill="x", padx=12, pady=(0, 6))

        ttk.Label(cfg, text="Valor Investido:").grid(row=0, column=0, sticky="e", padx=(4, 3), pady=3)
        self.var_valor_investido = tk.StringVar(value="1000.00")
        ttk.Entry(cfg, textvariable=self.var_valor_investido, width=13).grid(
            row=0, column=1, sticky="w", padx=(0, 8), pady=3
        )

        ttk.Label(cfg, text="Moeda Escolhida:").grid(row=0, column=2, sticky="e", padx=(4, 3), pady=3)
        self.var_moeda_res = tk.StringVar(value="BRL")
        combo = ttk.Combobox(
            cfg, textvariable=self.var_moeda_res, values=["BRL", "USD", "EUR"], width=6, state="readonly"
        )
        combo.grid(row=0, column=3, sticky="w", padx=(0, 8), pady=3)
        combo.bind("<<ComboboxSelected>>", self._ao_trocar_moeda)

        ttk.Label(cfg, text="Cambio (1 USD=):").grid(row=0, column=4, sticky="e", padx=(4, 3), pady=3)
        self.var_cambio = tk.StringVar(value=str(TAXAS_USD_PARA_MOEDA_PADRAO["BRL"]))
        ttk.Entry(cfg, textvariable=self.var_cambio, width=8).grid(row=0, column=5, sticky="w", padx=(0, 8), pady=3)

        ttk.Label(cfg, text="Ciclos:").grid(row=0, column=6, sticky="e", padx=(4, 3), pady=3)
        self.var_ciclos = tk.StringVar(value="10")
        ttk.Entry(cfg, textvariable=self.var_ciclos, width=6).grid(row=0, column=7, sticky="w", padx=(0, 8), pady=3)

        ttk.Label(cfg, text="Intervalo (s):").grid(row=0, column=8, sticky="e", padx=(4, 3), pady=3)
        self.var_intervalo = tk.StringVar(value="5")
        ttk.Entry(cfg, textvariable=self.var_intervalo, width=6).grid(row=0, column=9, sticky="w", padx=(0, 8), pady=3)

        self.var_simulado = tk.BooleanVar(value=True)
        ttk.Checkbutton(cfg, text="Simulado (Offline)", variable=self.var_simulado).grid(
            row=0, column=10, sticky="w", padx=(4, 4), pady=3
        )

        ttk.Label(cfg, text="Moedas:").grid(row=1, column=0, sticky="e", padx=(4, 3), pady=3)
        self.var_moedas = tk.StringVar(value=", ".join(MOEDAS_RADAR_PADRAO))
        ttk.Entry(cfg, textvariable=self.var_moedas, width=42).grid(
            row=1, column=1, columnspan=3, sticky="w", padx=(0, 8), pady=3
        )

        ttk.Label(cfg, text="Spread Min (%):").grid(row=1, column=4, sticky="e", padx=(4, 3), pady=3)
        self.var_spread = tk.StringVar(value="0.20")
        ttk.Entry(cfg, textvariable=self.var_spread, width=8).grid(row=1, column=5, sticky="w", padx=(0, 8), pady=3)

        ttk.Label(cfg, text="Taxa Lado (%):").grid(row=1, column=6, sticky="e", padx=(4, 3), pady=3)
        self.var_taxa_pct = tk.StringVar(value="0.10")
        ttk.Entry(cfg, textvariable=self.var_taxa_pct, width=6).grid(row=1, column=7, sticky="w", padx=(0, 8), pady=3)

        ttk.Label(cfg, text="Taxa Fixa ($):").grid(row=1, column=8, sticky="e", padx=(4, 3), pady=3)
        self.var_taxa_fixa = tk.StringVar(value="1.00")
        ttk.Entry(cfg, textvariable=self.var_taxa_fixa, width=6).grid(row=1, column=9, sticky="w", padx=(0, 8), pady=3)

        self.var_liquidez = tk.StringVar(value="100000")

        bar = ttk.Frame(self.root, padding=(12, 4, 12, 6))
        bar.pack(fill="x")

        self.btn_escanear = ttk.Button(bar, text="Calcular e Atualizar", command=self.atualizar_uma_vez)
        self.btn_escanear.pack(side="left", padx=(0, 6))

        self.btn_aovivo = ttk.Button(bar, text="Iniciar Ao Vivo", command=self.iniciar_ao_vivo)
        self.btn_aovivo.pack(side="left", padx=(0, 6))

        self.btn_parar = ttk.Button(bar, text="Parar Ao Vivo", command=self.parar_ao_vivo, state="disabled")
        self.btn_parar.pack(side="left", padx=(0, 12))

        ttk.Button(
            bar, text="Gerar Relatorio Valor Investido", command=self.gerar_relatorio_valor_investido
        ).pack(side="left", padx=(0, 8))

        ttk.Button(bar, text="TXT", command=lambda: self.gerar_relatorio("txt")).pack(side="left", padx=(0, 4))
        ttk.Button(bar, text="DOCX", command=lambda: self.gerar_relatorio("docx")).pack(side="left", padx=(0, 4))
        ttk.Button(bar, text="PDF", command=lambda: self.gerar_relatorio("pdf")).pack(side="left", padx=(0, 4))
        ttk.Button(bar, text="Bloco de Notas", command=self.abrir_bloco_notas).pack(side="left", padx=(0, 10))

        ttk.Button(bar, text="Limpar", command=self.limpar).pack(side="right")

        res_box = ttk.LabelFrame(self.root, text="Resultado do Valor Investido (Valor e % na Moeda Escolhida)", padding=8)
        res_box.pack(fill="x", padx=12, pady=(0, 6))

        self.lbl_investido = ttk.Label(
            res_box, text="Valor Investido: --", font=("Segoe UI", 9, "bold"), foreground="#1d4ed8"
        )
        self.lbl_investido.grid(row=0, column=0, sticky="w", padx=(4, 16), pady=2)

        self.lbl_bruto = ttk.Label(res_box, text="Lucro Bruto: -- (0,00%)", font=("Segoe UI", 9, "bold"))
        self.lbl_bruto.grid(row=0, column=1, sticky="w", padx=(0, 16), pady=2)

        self.lbl_taxas = ttk.Label(res_box, text="Taxas: -- (0,00%)", font=("Segoe UI", 9, "bold"))
        self.lbl_taxas.grid(row=0, column=2, sticky="w", padx=(0, 16), pady=2)

        self.lbl_liquido = ttk.Label(
            res_box, text="Lucro Liq.: -- (ROI 0,00%)", font=("Segoe UI", 9, "bold"), foreground="#15803d"
        )
        self.lbl_liquido.grid(row=1, column=0, sticky="w", padx=(4, 16), pady=2)

        self.lbl_proj = ttk.Label(res_box, text="Projecao Ciclos: -- (0,00%)", font=("Segoe UI", 9, "bold"))
        self.lbl_proj.grid(row=1, column=1, columnspan=2, sticky="w", padx=(0, 16), pady=2)

        self.lbl_melhor = ttk.Label(res_box, text="Melhor Par: --", font=("Segoe UI", 9, "bold"), foreground="#15803d")
        self.lbl_melhor.grid(row=0, column=3, sticky="e", padx=(12, 4), pady=2)

        self.lbl_qtd = ttk.Label(res_box, text="Historico Relatorio: 0", font=("Segoe UI", 9, "bold"))
        self.lbl_qtd.grid(row=1, column=3, sticky="e", padx=(12, 4), pady=2)

        tab_box = ttk.Frame(self.root, padding=(12, 0, 12, 12))
        tab_box.pack(fill="both", expand=True)

        cols = (
            "par",
            "valor_inv",
            "compra",
            "venda",
            "spread",
            "liq_valor",
            "liq_pct",
            "proj_valor",
            "proj_pct",
            "origem",
            "alerta",
        )
        self.tree = ttk.Treeview(tab_box, columns=cols, show="headings", height=16)

        headers = {
            "par": ("Moeda / Par", 92),
            "valor_inv": ("Valor Investido", 125),
            "compra": ("Compra (USD)", 110),
            "venda": ("Venda (USD)", 110),
            "spread": ("Spread %", 88),
            "liq_valor": ("Lucro Liq.", 130),
            "liq_pct": ("ROI / Liq %", 92),
            "proj_valor": ("Proj. Ciclos", 135),
            "proj_pct": ("Proj. %", 85),
            "origem": ("Origem", 120),
            "alerta": ("Alerta", 78),
        }
        for c, (txt, w) in headers.items():
            self.tree.heading(c, text=txt)
            self.tree.column(c, width=w, anchor="center")

        scroll = ttk.Scrollbar(tab_box, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")

    def _ao_trocar_moeda(self, _event: object = None) -> None:
        m = self.var_moeda_res.get().strip().upper()
        if m in TAXAS_USD_PARA_MOEDA_PADRAO:
            self.var_cambio.set(str(TAXAS_USD_PARA_MOEDA_PADRAO[m]))

    def _ler_params(self) -> dict[str, Any]:
        moeda = self.var_moeda_res.get().strip().upper() or "BRL"
        cambio = 1.0 if moeda == "USD" else float(self.var_cambio.get())
        if cambio <= 0:
            raise ValueError("Cambio invalido.")
        valor_digitado = float(self.var_valor_investido.get())
        if valor_digitado <= 0:
            raise ValueError("Valor investido deve ser maior que zero.")
        capital_base_usd = valor_digitado if moeda == "USD" else (valor_digitado / cambio)

        return {
            "spread_alerta_pct": float(self.var_spread.get()),
            "liquidez_minima_usd": float(self.var_liquidez.get()),
            "capital_base_usd": capital_base_usd,
            "taxa_operacao_pct": float(self.var_taxa_pct.get()),
            "taxa_transferencia_usd": float(self.var_taxa_fixa.get()),
            "moeda": moeda,
            "taxa_usd_para_moeda": cambio,
            "ciclos_projetados": int(self.var_ciclos.get()),
            "usar_simulado": bool(self.var_simulado.get()),
            "caminho_csv": None,
        }

    def atualizar_uma_vez(self) -> None:
        try:
            params = self._ler_params()
        except ValueError as err:
            messagebox.showerror("Erro de Campo", str(err) or "Verifique os valores numericos.")
            return

        pares = [p.strip() for p in self.var_moedas.get().split(",") if p.strip()] or list(MOEDAS_RADAR_PADRAO)
        self.btn_escanear.config(state="disabled")
        self.lbl_status.config(
            text="Status: Buscando valores..." if not params["usar_simulado"] else "Status: Simulando ao vivo...",
            foreground="#b45309",
        )

        def worker() -> None:
            try:
                itens = escanear_moedas_aovivo(pares=pares, **params)
                self.root.after(0, lambda: self._renderizar_itens(itens))
            except Exception as err:
                self.root.after(0, lambda e=err: self._erro_atualizacao(str(e)))

        threading.Thread(target=worker, daemon=True).start()

    def _renderizar_itens(self, itens: list[dict[str, Any]]) -> None:
        self.ultimos_resultados = itens
        self.historico_relatorio.extend(itens)

        for row in self.tree.get_children():
            self.tree.delete(row)

        for r in itens:
            moeda = str(r.get("moeda_resultado", "BRL"))
            inv_fmt = formatar_moeda(float(r.get("capital_investido_moeda", 0.0)), moeda)
            liq_fmt = formatar_moeda(float(r.get("lucro_liquido_moeda", 0.0)), moeda)
            proj_fmt = formatar_moeda(float(r.get("lucro_acumulado_projetado_moeda", 0.0)), moeda)
            liq_pct = float(r.get("lucro_liquido_pct", r.get("roi_pct", 0.0)))
            proj_pct = float(r.get("lucro_acumulado_projetado_pct", 0.0))

            self.tree.insert(
                "",
                "end",
                values=(
                    r["par"],
                    inv_fmt,
                    r["preco_compra"],
                    r["preco_venda"],
                    f"{r['spread_bruto_pct']}%",
                    liq_fmt,
                    f"{liq_pct:.2f}%",
                    proj_fmt,
                    f"{proj_pct:.2f}%",
                    r["fonte"],
                    "ALERTA" if r["alerta_disparado"] else "OK",
                ),
            )

        if itens:
            top = itens[0]
            moeda = str(top.get("moeda_resultado", "BRL"))
            inv_fmt = formatar_moeda(float(top.get("capital_investido_moeda", 0.0)), moeda)
            bruto_fmt = formatar_moeda(float(top.get("lucro_bruto_moeda", 0.0)), moeda)
            taxas_fmt = formatar_moeda(float(top.get("custo_taxas_moeda", 0.0)), moeda)
            liq_fmt = formatar_moeda(float(top.get("lucro_liquido_moeda", 0.0)), moeda)
            proj_fmt = formatar_moeda(float(top.get("lucro_acumulado_projetado_moeda", 0.0)), moeda)

            bruto_pct = float(top.get("lucro_bruto_pct", 0.0))
            taxas_pct = float(top.get("custo_taxas_pct", 0.0))
            liq_pct = float(top.get("lucro_liquido_pct", top.get("roi_pct", 0.0)))
            proj_pct = float(top.get("lucro_acumulado_projetado_pct", 0.0))

            self.lbl_investido.config(text=f"Valor Investido: {inv_fmt} ({moeda})")
            self.lbl_melhor.config(text=f"Melhor Par: {top['par']} ({liq_fmt})")
            self.lbl_bruto.config(text=f"Lucro Bruto: {bruto_fmt} ({bruto_pct:.2f}%)")
            self.lbl_taxas.config(text=f"Taxas: {taxas_fmt} ({taxas_pct:.2f}%)")
            self.lbl_liquido.config(text=f"Lucro Liq.: {liq_fmt} (ROI {liq_pct:.2f}%)")
            self.lbl_proj.config(text=f"Projecao ({top.get('ciclos_projetados', 1)}x): {proj_fmt} ({proj_pct:.2f}%)")

        self.lbl_qtd.config(text=f"Historico Relatorio: {len(self.historico_relatorio)}")
        self.btn_escanear.config(state="normal")
        self.lbl_status.config(
            text="Status: Ao Vivo Ativo" if self.ao_vivo else "Status: Atualizado",
            foreground="#15803d" if self.ao_vivo else "#0f766e",
        )

        if self.ao_vivo:
            try:
                ms = max(2000, int(float(self.var_intervalo.get()) * 1000))
            except ValueError:
                ms = 5000
            self._after_id = self.root.after(ms, self.atualizar_uma_vez)

    def _erro_atualizacao(self, msg: str) -> None:
        self.btn_escanear.config(state="normal")
        self.parar_ao_vivo()
        self.lbl_status.config(text="Status: Erro", foreground="#b91c1c")
        messagebox.showerror("Erro ao Buscar Moedas", msg)

    def iniciar_ao_vivo(self) -> None:
        if self.ao_vivo:
            return
        self.ao_vivo = True
        self.btn_aovivo.config(state="disabled")
        self.btn_parar.config(state="normal")
        self.lbl_status.config(text="Status: Ao Vivo Ativo", foreground="#15803d")
        self.atualizar_uma_vez()

    def parar_ao_vivo(self) -> None:
        self.ao_vivo = False
        if self._after_id is not None:
            self.root.after_cancel(self._after_id)
            self._after_id = None
        self.btn_aovivo.config(state="normal")
        self.btn_parar.config(state="disabled")
        if self.lbl_status.cget("text") == "Status: Ao Vivo Ativo":
            self.lbl_status.config(text="Status: Parado", foreground="#0f766e")

    def limpar(self) -> None:
        self.ultimos_resultados.clear()
        self.historico_relatorio.clear()
        for row in self.tree.get_children():
            self.tree.delete(row)
        self.lbl_investido.config(text="Valor Investido: --")
        self.lbl_melhor.config(text="Melhor Par: --")
        self.lbl_bruto.config(text="Lucro Bruto: -- (0,00%)")
        self.lbl_taxas.config(text="Taxas: -- (0,00%)")
        self.lbl_liquido.config(text="Lucro Liq.: -- (ROI 0,00%)")
        self.lbl_proj.config(text="Projecao Ciclos: -- (0,00%)")
        self.lbl_qtd.config(text="Historico Relatorio: 0")

    def _dados_para_relatorio(self) -> list[dict[str, Any]]:
        return self.ultimos_resultados or self.historico_relatorio

    def gerar_relatorio_valor_investido(self) -> None:
        dados = self._dados_para_relatorio()
        if not dados:
            messagebox.showwarning(
                "Sem Dados",
                "Digite o Valor Investido, escolha a moeda e clique em 'Calcular e Atualizar' antes de gerar o relatorio.",
            )
            return

        Path("relatorios").mkdir(parents=True, exist_ok=True)
        moeda = self.var_moeda_res.get().strip().upper() or "BRL"
        destino = Path(f"relatorios/relatorio_valor_investido_{moeda.lower()}.txt")

        try:
            exportar_txt(dados, destino)
            top = dados[0]
            inv_fmt = formatar_moeda(float(top.get("capital_investido_moeda", 0.0)), moeda)
            liq_fmt = formatar_moeda(float(top.get("lucro_liquido_moeda", 0.0)), moeda)
            proj_fmt = formatar_moeda(float(top.get("lucro_acumulado_projetado_moeda", 0.0)), moeda)
            liq_pct = float(top.get("lucro_liquido_pct", top.get("roi_pct", 0.0)))
            proj_pct = float(top.get("lucro_acumulado_projetado_pct", 0.0))

            linhas_resumo = [
                "",
                "============================================================",
                "RESUMO DO VALOR INVESTIDO NA MOEDA ESCOLHida".replace("Escolhida", "ESCOLHIDA"),
                f"Gerado em (UTC): {datetime.now(timezone.utc).isoformat(timespec='seconds')}",
                f"Moeda Escolhida: {moeda}",
                f"Valor Investido: {inv_fmt}",
                f"Melhor Par: {top.get('par', '--')}",
                f"Lucro Liquido por Ciclo: {liq_fmt} ({liq_pct:.2f}%)",
                f"Projecao ({top.get('ciclos_projetados', 1)} ciclos): {proj_fmt} ({proj_pct:.2f}%)",
                "============================================================",
            ]
            with destino.open("a", encoding="utf-8") as arq:
                arq.write("\n".join(linhas_resumo) + "\n")

            subprocess.Popen(["notepad.exe", str(destino.resolve())])
            messagebox.showinfo(
                "Relatorio Gerado",
                f"Relatorio do valor investido em {moeda} salvo e aberto no Bloco de Notas:\n{destino.resolve()}",
            )
        except Exception as err:
            messagebox.showerror("Erro ao Gerar Relatorio", str(err))

    def gerar_relatorio(self, formato: str) -> None:
        dados = self._dados_para_relatorio()
        if not dados:
            messagebox.showwarning(
                "Sem Dados", "Clique em 'Calcular e Atualizar' ou 'Iniciar Ao Vivo' antes de gerar o relatorio."
            )
            return

        Path("relatorios").mkdir(parents=True, exist_ok=True)
        mapa = {
            "txt": ("Texto (*.txt)", "*.txt", "relatorios/relatorio_moedas.txt", exportar_txt),
            "docx": ("Word (*.docx)", "*.docx", "relatorios/relatorio_moedas.docx", exportar_docx),
            "pdf": ("PDF (*.pdf)", "*.pdf", "relatorios/relatorio_moedas.pdf", exportar_pdf),
        }
        desc, ext, padrao, fn = mapa[formato]
        caminho = filedialog.asksaveasfilename(
            title=f"Salvar Relatorio {formato.upper()}",
            initialdir="relatorios",
            initialfile=Path(padrao).name,
            defaultextension=ext.replace("*", ""),
            filetypes=[(desc, ext), ("Todos os arquivos", "*.*")],
        )
        if not caminho:
            return

        try:
            salvo = fn(dados, caminho)
            messagebox.showinfo("Relatorio Gerado", f"Relatorio salvo em:\n{salvo}")
        except Exception as err:
            messagebox.showerror("Erro ao Gerar Relatorio", str(err))

    def abrir_bloco_notas(self) -> None:
        dados = self._dados_para_relatorio()
        if not dados:
            messagebox.showwarning("Sem Dados", "Calcule e atualize as moedas primeiro antes de abrir no Bloco de Notas.")
            return

        destino = Path("relatorios/relatorio_bloco_de_notas.txt")
        exportar_txt(dados, destino)
        subprocess.Popen(["notepad.exe", str(destino.resolve())])


def abrir_interface() -> None:
    root = tk.Tk()
    ArbitragePanelApp(root)
    root.mainloop()


if __name__ == "__main__":
    abrir_interface()