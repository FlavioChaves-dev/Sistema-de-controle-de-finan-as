"""
Controle de Gastos Mensal - Interface Gráfica (tkinter)
=======================================================

Reaproveita todo o domínio de `controle_gastos.py` (mesma pasta) e acrescenta
observadores específicos da tela, sem alterar a classe ControleMensal:

    Observador (ABC)
      |- AlertaLogGUI   -> escreve os alertas no painel "Alertas" da janela
      |- AlertaPopup    -> abre uma janela de aviso quando o limite é excedido
      |- AlertaArquivo  -> (já existente) grava em alertas.log

Visual: indicadores no topo, gráfico de rosca por categoria e barras de limite.
Tudo desenhado só com a biblioteca padrão (tkinter), sem instalar nada.

Executar:  python controle_gastos_gui.py
"""

from __future__ import annotations

import tkinter as tk
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from tkinter import messagebox, ttk

from controle_gastos import (
    LIMIAR_ALERTA,
    LIMIAR_CARTAO_BOM,
    LIMIAR_CARTAO_MEDIO,
    MAX_PARCELAS,
    AlertaArquivo,
    Categoria,
    Compra,
    ControleMensal,
    EventoOrcamento,
    FormaPagamento,
    Gasto,
    GestorFinanceiro,
    NivelCartao,
    Observador,
    RepositorioJSON,
    Situacao,
    TipoEvento,
    moeda,
)

MESES = [
    "Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho",
    "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro",
]

# ----------------------------------------------------------------------------
# Identidade visual
# ----------------------------------------------------------------------------
FONTE = "Segoe UI"
BG, SUPERFICIE, BORDA = "#EEF2F1", "#FFFFFF", "#D5DDDB"
TEXTO, MUDO = "#1F2937", "#6B7280"
PRIMARIA, PRIMARIA_ESCURA, PRIMARIA_CLARA = "#0F766E", "#0B5D57", "#CFEDE9"
COR_OK, COR_ATENCAO, COR_PERIGO = "#16A34A", "#D97706", "#B91C1C"
COR_SITUACAO = {Situacao.FOLGA: COR_OK, Situacao.APERTADO: COR_ATENCAO,
                Situacao.ESTOURADO: COR_PERIGO}

COR_PAGAMENTO = {FormaPagamento.CREDITO: "#334155", FormaPagamento.PIX: "#14B8A6"}
COR_NIVEL = {  # (fundo, texto) da etiqueta do cartão
    NivelCartao.BOM: ("#DCFCE7", "#166534"),
    NivelCartao.MEDIO: ("#FEF3C7", "#92400E"),
    NivelCartao.ALTO: ("#FEE2E2", "#991B1B"),
}

CORES_CATEGORIA = {
    Categoria.ALIMENTACAO: "#F97316",
    Categoria.MORADIA: "#6366F1",
    Categoria.TRANSPORTE: "#0EA5E9",
    Categoria.SAUDE: "#10B981",
    Categoria.LAZER: "#EC4899",
    Categoria.EDUCACAO: "#8B5CF6",
    Categoria.OUTROS: "#94A3B8",
}


# ----------------------------------------------------------------------------
# Observadores específicos da GUI
# ----------------------------------------------------------------------------

class AlertaLogGUI(Observador):
    """Mostra cada evento no painel de alertas, com cor por tipo."""

    ESTILOS = {
        TipoEvento.GASTO_REGISTRADO: ("✔", "#374151", SUPERFICIE),
        TipoEvento.LIMITE_PROXIMO: ("⚠", "#92400E", "#FEF3C7"),
        TipoEvento.LIMITE_EXCEDIDO: ("⛔", "#991B1B", "#FEE2E2"),
        TipoEvento.SITUACAO_FOLGA: ("✔", "#166534", "#DCFCE7"),
        TipoEvento.SITUACAO_APERTADO: ("⚠", "#92400E", "#FEF3C7"),
        TipoEvento.SITUACAO_ESTOURADO: ("⛔", "#991B1B", "#FEE2E2"),
    }

    def __init__(self, texto: tk.Text) -> None:
        self._texto = texto
        for tipo, (_, cor, fundo) in self.ESTILOS.items():
            self._texto.tag_configure(tipo.value, foreground=cor,
                                      background=fundo, spacing1=1, spacing3=1,
                                      lmargin1=4, lmargin2=26)

    def atualizar(self, evento: EventoOrcamento) -> None:
        icone = self.ESTILOS[evento.tipo][0]
        hora = datetime.now().strftime("%H:%M")
        self._texto.configure(state="normal")
        self._texto.insert("end", f" {icone}  {hora}  {evento.mensagem}\n", evento.tipo.value)
        self._texto.see("end")
        self._texto.configure(state="disabled")


class AlertaPopup(Observador):
    """Abre uma janela de aviso quando um limite ou o orçamento do mês estoura."""

    TITULOS = {
        TipoEvento.LIMITE_EXCEDIDO: "Limite excedido",
        TipoEvento.SITUACAO_ESTOURADO: "Orçamento estourado",
    }

    def atualizar(self, evento: EventoOrcamento) -> None:
        titulo = self.TITULOS.get(evento.tipo)
        if titulo:
            messagebox.showwarning(titulo, evento.mensagem)


# ----------------------------------------------------------------------------
# Aplicação
# ----------------------------------------------------------------------------

class App(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Controle de Gastos Mensal")
        largura = min(1560, self.winfo_screenwidth() - 40)
        self.geometry(f"{largura}x{min(850, self.winfo_screenheight() - 90)}")
        self.minsize(min(1340, largura), 720)
        self.configure(bg=BG)

        self._repo = RepositorioJSON()
        self._gestor = GestorFinanceiro(self._repo)
        self._controle: ControleMensal | None = None
        self._editando: Gasto | None = None  # gasto em edição (None = modo "novo gasto")
        self._observadores: list[Observador] = []

        self._configurar_estilos()
        self._montar_topo()
        self._montar_kpis()
        self._montar_corpo()

        self._observadores = [
            AlertaLogGUI(self._txt_alertas),
            AlertaPopup(),
            AlertaArquivo("alertas.log"),
        ]
        hoje = date.today()
        self._carregar_mes(hoje.month, hoje.year)

    # -- estilos ------------------------------------------------------------
    def _configurar_estilos(self) -> None:
        e = ttk.Style(self)
        e.theme_use("clam")
        self.option_add("*TCombobox*Listbox.font", (FONTE, 10))
        self.option_add("*TCombobox*Listbox.selectBackground", PRIMARIA)

        campo = dict(fieldbackground=SUPERFICIE, background=SUPERFICIE, foreground=TEXTO,
                     bordercolor=BORDA, lightcolor=BORDA, darkcolor=BORDA, padding=6)
        foco = [("focus", PRIMARIA)]
        for nome in ("TEntry", "TCombobox", "TSpinbox"):
            e.configure(nome, font=(FONTE, 10), arrowcolor=TEXTO, **campo)
            e.map(nome, bordercolor=foco, lightcolor=foco, darkcolor=foco)
        e.map("TCombobox",
              fieldbackground=[("readonly", SUPERFICIE)],
              selectbackground=[("readonly", SUPERFICIE)],
              selectforeground=[("readonly", TEXTO)])

        def botao(nome: str, fundo: str, texto: str, ativo: str, borda: str) -> None:
            e.configure(nome, font=(FONTE, 10, "bold"), background=fundo, foreground=texto,
                        bordercolor=borda, lightcolor=fundo, darkcolor=fundo,
                        focuscolor=fundo, padding=(12, 8))
            e.map(nome, background=[("active", ativo), ("pressed", ativo)],
                  lightcolor=[("active", ativo)], darkcolor=[("active", ativo)])

        botao("Primary.TButton", PRIMARIA, "#FFFFFF", PRIMARIA_ESCURA, PRIMARIA)
        botao("Ghost.TButton", SUPERFICIE, TEXTO, "#F1F5F4", BORDA)
        botao("Nav.TButton", PRIMARIA_ESCURA, "#FFFFFF", "#084842", PRIMARIA_ESCURA)

        e.configure("Vertical.TScrollbar", background="#C9D3D1", troughcolor=SUPERFICIE,
                    bordercolor=SUPERFICIE, lightcolor="#C9D3D1", darkcolor="#C9D3D1",
                    arrowcolor=MUDO, gripcount=0)
        e.layout("Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
        e.configure("Treeview", font=(FONTE, 10), rowheight=28, background=SUPERFICIE,
                    fieldbackground=SUPERFICIE, foreground=TEXTO, borderwidth=0)
        e.map("Treeview", background=[("selected", PRIMARIA_CLARA)],
              foreground=[("selected", TEXTO)])
        e.configure("Treeview.Heading", font=(FONTE, 9, "bold"), background="#F3F6F5",
                    foreground=MUDO, relief="flat", padding=6, borderwidth=0)
        e.map("Treeview.Heading", background=[("active", "#E8EEEC")])

        for nome, cor in (("Verde", COR_OK), ("Amarelo", COR_ATENCAO), ("Vermelho", COR_PERIGO)):
            e.configure(f"{nome}.Horizontal.TProgressbar", background=cor,
                        troughcolor="#E5EBEA", bordercolor="#E5EBEA",
                        lightcolor=cor, darkcolor=cor, thickness=12)

    # -- peças reutilizáveis ------------------------------------------------
    @staticmethod
    def _card(pai: tk.Misc) -> tk.Frame:
        return tk.Frame(pai, bg=SUPERFICIE, highlightbackground=BORDA, highlightcolor=BORDA,
                        highlightthickness=1)

    @staticmethod
    def _titulo(pai: tk.Misc, texto: str) -> tk.Label:
        return tk.Label(pai, text=texto, bg=SUPERFICIE, fg=TEXTO, font=(FONTE, 12, "bold"))

    @staticmethod
    def _campo(pai: tk.Misc, rotulo: str, tipo=ttk.Entry, **opcoes):
        tk.Label(pai, text=rotulo, bg=SUPERFICIE, fg=MUDO,
                 font=(FONTE, 9)).pack(anchor="w", pady=(8, 2))
        widget = tipo(pai, **opcoes)
        widget.pack(fill="x")
        return widget

    # -- construção da tela -------------------------------------------------
    def _montar_topo(self) -> None:
        topo = tk.Frame(self, bg=PRIMARIA)
        topo.pack(fill="x")
        interno = tk.Frame(topo, bg=PRIMARIA)
        interno.pack(fill="x", padx=20, pady=14)
        tk.Label(interno, text="Controle de gastos", bg=PRIMARIA, fg="#FFFFFF",
                 font=(FONTE, 17, "bold")).pack(side="left")

        # Os widgets são empacotados da direita para a esquerda.
        ttk.Button(interno, text="▶", width=3, style="Nav.TButton",
                   command=lambda: self._mudar_mes(+1)).pack(side="right", padx=(6, 0))
        self._var_ano = tk.IntVar()
        spin = ttk.Spinbox(interno, from_=2000, to=2100, width=6,
                           textvariable=self._var_ano, command=self._abrir_periodo)
        spin.pack(side="right", padx=4)
        spin.bind("<Return>", lambda _e: self._abrir_periodo())
        self._var_mes = tk.StringVar()
        cmb = ttk.Combobox(interno, values=MESES, textvariable=self._var_mes,
                           state="readonly", width=12)
        cmb.pack(side="right", padx=4)
        cmb.bind("<<ComboboxSelected>>", lambda _e: self._abrir_periodo())
        ttk.Button(interno, text="◀", width=3, style="Nav.TButton",
                   command=lambda: self._mudar_mes(-1)).pack(side="right", padx=(0, 6))

    def _montar_alertas(self, pai: tk.Frame) -> None:
        card = self._card(pai)
        card.pack(fill="both", expand=True, pady=(16, 0))
        self._titulo(card, "Alertas (Observer)").pack(anchor="w", padx=16, pady=(12, 4))
        self._txt_alertas = tk.Text(card, width=10, height=4, state="disabled", wrap="word",
                                    relief="flat", bg=SUPERFICIE, fg=TEXTO, font=(FONTE, 10),
                                    padx=6, pady=2, borderwidth=0, highlightthickness=0)
        self._txt_alertas.pack(fill="both", expand=True, padx=10, pady=(0, 10))

    def _montar_kpis(self) -> None:
        linha = tk.Frame(self, bg=BG)
        linha.pack(fill="x", padx=20, pady=(16, 0))
        self._kpis: dict[str, tuple[tk.Label, tk.Label]] = {}
        for i, (chave, titulo) in enumerate((
            ("ganhos", "Ganhos do mês"),
            ("total", "Total gasto"),
            ("situacao", "Situação do mês"),
            ("categoria", "Maior categoria"),
            ("limites", "Limites"),
        )):
            linha.columnconfigure(i, weight=1, uniform="kpi")
            card = self._card(linha)
            card.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 12, 0))
            cab = tk.Frame(card, bg=SUPERFICIE)
            cab.pack(fill="x", padx=16, pady=(10, 0))
            tk.Label(cab, text=titulo, bg=SUPERFICIE, fg=MUDO, font=(FONTE, 9)).pack(side="left")
            if chave == "ganhos":
                self._lnk_ganhos = tk.Label(cab, text="Definir", bg=SUPERFICIE, fg=PRIMARIA,
                                            cursor="hand2", font=(FONTE, 9, "underline"))
                self._lnk_ganhos.pack(side="right")
                self._lnk_ganhos.bind("<Button-1>", lambda _e: self._definir_ganhos())
            valor = tk.Label(card, bg=SUPERFICIE, fg=TEXTO, font=(FONTE, 16, "bold"))
            valor.pack(anchor="w", padx=16)
            sub = tk.Label(card, bg=SUPERFICIE, fg=MUDO, font=(FONTE, 9))
            sub.pack(anchor="w", padx=16, pady=(0, 10))
            self._kpis[chave] = (valor, sub)

    def _montar_corpo(self) -> None:
        corpo = tk.Frame(self, bg=BG)
        corpo.pack(fill="both", expand=True, padx=20, pady=16)
        corpo.columnconfigure(1, weight=1)
        corpo.rowconfigure(0, weight=1)

        esquerda = tk.Frame(corpo, bg=BG, width=290)
        esquerda.grid(row=0, column=0, sticky="ns", padx=(0, 16))
        esquerda.pack_propagate(False)
        direita = tk.Frame(corpo, bg=BG)
        direita.grid(row=0, column=1, sticky="nsew")
        direita.columnconfigure(0, weight=1)
        direita.rowconfigure(0, weight=1)

        self._montar_form_gasto(esquerda)
        self._montar_alertas(esquerda)
        self._montar_lista(direita)
        self._montar_graficos(direita)

    def _montar_form_gasto(self, pai: tk.Frame) -> None:
        card = self._card(pai)
        card.pack(fill="x")
        corpo = tk.Frame(card, bg=SUPERFICIE)
        corpo.pack(fill="x", padx=16, pady=14)
        self._lbl_form = self._titulo(corpo, "Novo gasto")
        self._lbl_form.pack(anchor="w")

        self._ent_desc = self._campo(corpo, "Descrição")

        def par() -> tuple[tk.Frame, tk.Frame]:
            linha = tk.Frame(corpo, bg=SUPERFICIE)
            linha.pack(fill="x")
            linha.columnconfigure((0, 1), weight=1, uniform="par")
            esq, dir_ = tk.Frame(linha, bg=SUPERFICIE), tk.Frame(linha, bg=SUPERFICIE)
            esq.grid(row=0, column=0, sticky="ew", padx=(0, 6))
            dir_.grid(row=0, column=1, sticky="ew", padx=(6, 0))
            return esq, dir_

        esq, dir_ = par()
        self._ent_valor = self._campo(esq, "Valor total (R$)", width=8)
        self._ent_data = self._campo(dir_, "Data (dd/mm/aaaa)", width=8)

        esq, dir_ = par()
        self._cmb_pag = self._campo(esq, "Pagamento", ttk.Combobox, width=8, state="readonly",
                                    values=[f.value for f in FormaPagamento])
        self._cmb_pag.current(0)
        self._cmb_pag.bind("<<ComboboxSelected>>", self._ao_mudar_pagamento)
        self._var_parc = tk.IntVar(value=1)
        self._spin_parc = self._campo(dir_, "Parcelas", ttk.Spinbox, width=8, from_=1,
                                      to=MAX_PARCELAS, textvariable=self._var_parc,
                                      command=self._atualizar_dica)
        self._spin_parc.configure(state="disabled")
        self._spin_parc.bind("<KeyRelease>", self._atualizar_dica)

        self._lbl_dica = tk.Label(corpo, bg=SUPERFICIE, fg=MUDO, font=(FONTE, 9),
                                  wraplength=250, justify="left", anchor="w")
        self._lbl_dica.pack(fill="x", pady=(6, 0))

        self._cmb_cat = self._campo(corpo, "Categoria", ttk.Combobox,
                                    values=[c.value for c in Categoria], state="readonly")
        self._cmb_cat.current(0)

        self._btn_salvar = ttk.Button(corpo, text="Adicionar gasto", style="Primary.TButton",
                                      command=self._salvar_gasto)
        self._btn_salvar.pack(fill="x", pady=(14, 0))
        self._btn_cancelar = ttk.Button(corpo, text="Cancelar edição", style="Ghost.TButton",
                                        command=self._sair_edicao)  # só aparece ao editar
        for campo in (self._ent_desc, self._ent_valor, self._ent_data):
            campo.bind("<Return>", lambda _e: self._salvar_gasto())
        self._ent_valor.bind("<KeyRelease>", self._atualizar_dica)

    def _montar_lista(self, pai: tk.Frame) -> None:
        card = self._card(pai)
        card.grid(row=0, column=0, sticky="nsew")
        cab = tk.Frame(card, bg=SUPERFICIE)
        cab.pack(fill="x", padx=16, pady=(12, 8))
        self._titulo(cab, "Gastos do mês").pack(side="left")
        ttk.Button(cab, text="Remover", style="Ghost.TButton",
                   command=self._remover_gasto).pack(side="right")
        ttk.Button(cab, text="Editar", style="Ghost.TButton",
                   command=self._iniciar_edicao).pack(side="right", padx=(0, 8))

        area = tk.Frame(card, bg=SUPERFICIE)
        area.pack(fill="both", expand=True, padx=16, pady=(0, 14))
        area.columnconfigure(0, weight=1)
        area.rowconfigure(0, weight=1)

        colunas = ("data", "categoria", "descricao", "pagamento", "valor")
        self._tree = ttk.Treeview(area, columns=colunas, show="headings",
                                  selectmode="browse", height=5)
        for col, titulo, larg, ancora in (
            ("data", "Data", 70, "center"),
            ("categoria", "Categoria", 120, "w"),
            ("descricao", "Descrição", 220, "w"),
            ("pagamento", "Pagamento", 110, "w"),
            ("valor", "Valor", 110, "e"),
        ):
            self._tree.heading(col, text=titulo, anchor=ancora)
            self._tree.column(col, width=larg, anchor=ancora)
        self._tree.tag_configure("par", background="#F6F9F8")
        self._tree.tag_configure("impar", background=SUPERFICIE)
        scroll = ttk.Scrollbar(area, orient="vertical", command=self._tree.yview)
        self._tree.configure(yscrollcommand=scroll.set)
        self._tree.grid(row=0, column=0, sticky="nsew")
        self._tree.bind("<Double-1>", lambda _e: self._iniciar_edicao())
        scroll.grid(row=0, column=1, sticky="ns")

        self._vazio = tk.Label(
            area, bg=SUPERFICIE, fg=MUDO, font=(FONTE, 10), justify="center",
            text="Nenhum gasto neste mês.\nUse o formulário ao lado para lançar o primeiro.")

    def _montar_graficos(self, pai: tk.Frame) -> None:
        linha = tk.Frame(pai, bg=BG)
        linha.grid(row=1, column=0, sticky="ew", pady=(16, 0))
        linha.columnconfigure(2, weight=1)

        card_rosca = self._card(linha)
        card_rosca.grid(row=0, column=0, sticky="nsew", padx=(0, 16))
        self._titulo(card_rosca, "Para onde foi o dinheiro").pack(anchor="w", padx=16, pady=(12, 0))
        self._cv = tk.Canvas(card_rosca, width=300, height=230, bg=SUPERFICIE,
                             highlightthickness=0)
        self._cv.pack(padx=16, pady=(4, 12))

        self._montar_card_cartao(linha)

        card_lim = self._card(linha)
        card_lim.grid(row=0, column=2, sticky="nsew")
        self._titulo(card_lim, "Limites por categoria").pack(anchor="w", padx=16, pady=(12, 0))
        grade = tk.Frame(card_lim, bg=SUPERFICIE)
        grade.pack(fill="x", padx=16, pady=(8, 10))
        grade.columnconfigure(2, weight=1)

        self._linhas_resumo: dict[Categoria, tuple[ttk.Progressbar, tk.Label]] = {}
        for i, cat in enumerate(Categoria):
            tk.Frame(grade, bg=CORES_CATEGORIA[cat], width=10, height=10).grid(
                row=i, column=0, padx=(0, 8))
            tk.Label(grade, text=cat.value, width=10, anchor="w", bg=SUPERFICIE,
                     fg=TEXTO, font=(FONTE, 10)).grid(row=i, column=1, sticky="w", pady=3)
            barra = ttk.Progressbar(grade, maximum=100, style="Verde.Horizontal.TProgressbar")
            barra.grid(row=i, column=2, sticky="ew", padx=10)
            rotulo = tk.Label(grade, width=22, anchor="e", bg=SUPERFICIE, fg=MUDO,
                              font=(FONTE, 9))
            rotulo.grid(row=i, column=3, sticky="e")
            self._linhas_resumo[cat] = (barra, rotulo)

        tk.Frame(card_lim, bg=BORDA, height=1).pack(fill="x", padx=16)
        definir = tk.Frame(card_lim, bg=SUPERFICIE)
        definir.pack(fill="x", padx=16, pady=(10, 14))
        definir.columnconfigure(1, weight=1)
        tk.Label(definir, text="Definir limite mensal", bg=SUPERFICIE, fg=MUDO,
                 font=(FONTE, 9)).grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 4))
        self._cmb_cat_limite = ttk.Combobox(definir, values=[c.value for c in Categoria],
                                            state="readonly", width=12)
        self._cmb_cat_limite.current(0)
        self._cmb_cat_limite.grid(row=1, column=0)
        self._ent_limite = ttk.Entry(definir, width=10)
        self._ent_limite.grid(row=1, column=1, padx=8, sticky="ew")
        self._ent_limite.bind("<Return>", lambda _e: self._definir_limite())
        ttk.Button(definir, text="Salvar limite", style="Ghost.TButton",
                   command=self._definir_limite).grid(row=1, column=2)

    def _montar_card_cartao(self, pai: tk.Frame) -> None:
        card = self._card(pai)
        card.grid(row=0, column=1, sticky="nsew", padx=(0, 16))
        self._titulo(card, "Cartão x Pix").pack(anchor="w", padx=16, pady=(12, 0))
        self._cv_pag = tk.Canvas(card, width=250, height=88, bg=SUPERFICIE, highlightthickness=0)
        self._cv_pag.pack(padx=16, pady=(8, 0))
        tk.Frame(card, bg=BORDA, height=1).pack(fill="x", padx=16, pady=(2, 8))

        tk.Label(card, text="No cartão de crédito, somando as parcelas", bg=SUPERFICIE,
                 fg=MUDO, font=(FONTE, 9)).pack(anchor="w", padx=16)
        grade = tk.Frame(card, bg=SUPERFICIE)
        grade.pack(fill="x", padx=16, pady=(4, 0))
        grade.columnconfigure(0, weight=1)
        self._lbl_cartao: dict[str, tk.Label] = {}
        for i, (chave, texto, peso) in enumerate((
            ("mes", "Parcelas deste mês", "normal"),
            ("futuro", "Próximos meses", "normal"),
            ("total", "Total comprometido", "bold"),
        )):
            tk.Label(grade, text=texto, bg=SUPERFICIE, fg=TEXTO,
                     font=(FONTE, 10, peso)).grid(row=i, column=0, sticky="w", pady=2)
            valor = tk.Label(grade, bg=SUPERFICIE, fg=TEXTO, font=(FONTE, 10, peso))
            valor.grid(row=i, column=1, sticky="e")
            self._lbl_cartao[chave] = valor

        self._lbl_nivel = tk.Label(card, font=(FONTE, 10, "bold"), padx=10, pady=4)
        self._lbl_nivel.pack(anchor="w", padx=16, pady=(10, 0))
        self._lbl_nivel_sub = tk.Label(card, bg=SUPERFICIE, fg=MUDO, font=(FONTE, 9),
                                       wraplength=250, justify="left")
        self._lbl_nivel_sub.pack(anchor="w", padx=16, pady=(4, 12))

    # -- ações --------------------------------------------------------------
    def _carregar_mes(self, mes: int, ano: int) -> None:
        if self._controle is not None:  # deixa de observar o mês que está saindo
            for obs in self._observadores:
                self._controle.remover_observador(obs)
        self._controle = self._repo.carregar(mes, ano)
        if self._controle.renda is None:  # o salário se repete até ser alterado
            herdada = self._gestor.renda_herdada(mes, ano)
            if herdada is not None:
                self._controle.definir_renda(herdada, notificar=False)
        self._controle.fixar_situacao()
        self._var_mes.set(MESES[mes - 1])  # filtro sempre igual ao mês exibido
        self._var_ano.set(ano)
        for obs in self._observadores:
            self._controle.adicionar_observador(obs)
        self._sair_edicao()
        self._atualizar_tela()

    def _abrir_periodo(self) -> None:
        try:
            mes = MESES.index(self._var_mes.get()) + 1
            ano = int(self._var_ano.get())
        except (ValueError, tk.TclError):
            messagebox.showerror("Período inválido", "Escolha um mês e um ano válidos.")
            return
        self._carregar_mes(mes, ano)

    def _mudar_mes(self, delta: int) -> None:
        """Vai para o mês anterior (-1) ou seguinte (+1), virando o ano se preciso."""
        posicao = self._controle.mes - 1 + delta
        self._carregar_mes(posicao % 12 + 1, self._controle.ano + posicao // 12)

    @staticmethod
    def _ler_valor(texto: str) -> Decimal:
        try:
            return Decimal(texto.strip().replace(",", "."))
        except InvalidOperation:
            raise ValueError("Valor inválido. Exemplo: 49,90") from None

    @staticmethod
    def _categoria_de(nome: str) -> Categoria:
        return next(c for c in Categoria if c.value == nome)

    def _forma_selecionada(self) -> FormaPagamento:
        return next(f for f in FormaPagamento if f.value == self._cmb_pag.get())

    def _ler_parcelas(self) -> int:
        if self._forma_selecionada() is not FormaPagamento.CREDITO:
            return 1
        try:
            return int(self._var_parc.get())
        except (ValueError, tk.TclError):
            raise ValueError("Número de parcelas inválido.") from None

    def _ao_mudar_pagamento(self, _evento=None) -> None:
        credito = self._forma_selecionada() is FormaPagamento.CREDITO
        self._spin_parc.configure(state="normal" if credito else "disabled")
        if not credito:
            self._var_parc.set(1)
        self._atualizar_dica()

    def _atualizar_dica(self, _evento=None) -> None:
        texto = ""
        if self._editando is not None and self._editando.total_parcelas > 1:
            texto = (f"Compra em {self._editando.total_parcelas}x: a alteração vale "
                     "para todas as parcelas.")
        elif self._forma_selecionada() is FormaPagamento.CREDITO:
            try:
                n, valor = self._ler_parcelas(), self._ler_valor(self._ent_valor.get())
                texto = (f"{n}x de {moeda(valor / n)}, lançadas mês a mês." if n > 1
                         else "Crédito à vista, em uma parcela.")
            except ValueError:
                texto = "Informe o valor total; ele será dividido pelas parcelas."
        self._lbl_dica.configure(text=texto)

    def _salvar_gasto(self) -> None:
        try:
            valor = self._ler_valor(self._ent_valor.get())
            try:
                data = datetime.strptime(self._ent_data.get().strip(), "%d/%m/%Y").date()
            except ValueError:
                raise ValueError("Data inválida. Use dd/mm/aaaa.") from None
            compra = Compra(self._ent_desc.get(), valor,
                            self._categoria_de(self._cmb_cat.get()), data,
                            self._forma_selecionada(), self._ler_parcelas())
            c = self._controle
            if self._editando is None:
                if (data.month, data.year) != (c.mes, c.ano):
                    raise ValueError(
                        f"A data {data:%d/%m/%Y} pertence a {MESES[data.month - 1]}/{data.year}, "
                        f"mas o mês exibido é {MESES[c.mes - 1]}/{c.ano}.\n\n"
                        "Troque o mês no topo da tela ou corrija a data.")
                self._gestor.registrar(compra)
            else:
                self._gestor.substituir(self._editando, compra)
        except ValueError as erro:
            messagebox.showerror("Não foi possível salvar", str(erro))
            return
        if self._editando is not None:
            self._sair_edicao()
        else:
            self._ent_desc.delete(0, "end")
            self._ent_valor.delete(0, "end")
            self._atualizar_dica()
        self._ent_desc.focus_set()
        self._atualizar_tela()

    def _gasto_selecionado(self, acao: str) -> Gasto | None:
        selecao = self._tree.selection()
        if not selecao:
            messagebox.showinfo(acao, "Selecione um gasto na lista.")
            return None
        return self._controle.gastos[int(selecao[0])]  # o iid é o índice do gasto

    def _iniciar_edicao(self) -> None:
        gasto = self._gasto_selecionado("Editar")
        if gasto is None:
            return
        compra = self._gestor.compra_de(gasto)  # compra inteira, com o valor total
        self._editando = gasto
        self._lbl_form.configure(text="Editar gasto")
        self._btn_salvar.configure(text="Salvar alterações")
        self._btn_cancelar.pack(fill="x", pady=(8, 0))
        for campo, texto in ((self._ent_desc, compra.descricao),
                             (self._ent_valor, f"{compra.valor_total:.2f}".replace(".", ",")),
                             (self._ent_data, compra.data.strftime("%d/%m/%Y"))):
            campo.delete(0, "end")
            campo.insert(0, texto)
        self._cmb_cat.set(compra.categoria.value)
        self._cmb_pag.set(compra.forma_pagamento.value)
        self._var_parc.set(compra.parcelas)
        self._ao_mudar_pagamento()
        self._ent_desc.focus_set()

    def _sair_edicao(self) -> None:
        """Volta o formulário ao modo 'Novo gasto' com os campos limpos."""
        self._editando = None
        self._lbl_form.configure(text="Novo gasto")
        self._btn_salvar.configure(text="Adicionar gasto")
        self._btn_cancelar.pack_forget()
        self._ent_desc.delete(0, "end")
        self._ent_valor.delete(0, "end")
        self._cmb_pag.current(0)
        self._var_parc.set(1)
        c, hoje = self._controle, date.today()
        padrao = hoje if (hoje.month, hoje.year) == (c.mes, c.ano) else date(c.ano, c.mes, 1)
        self._ent_data.delete(0, "end")
        self._ent_data.insert(0, padrao.strftime("%d/%m/%Y"))
        self._ao_mudar_pagamento()

    def _dialogo_valor(self, titulo: str, mensagem: str, inicial: str = "") -> str | None:
        """Janelinha com um campo de valor. Devolve o texto digitado ou None."""
        jan = tk.Toplevel(self)
        jan.title(titulo)
        jan.configure(bg=SUPERFICIE)
        jan.transient(self)
        jan.resizable(False, False)
        resultado: dict[str, str | None] = {"texto": None}

        def confirmar() -> None:
            resultado["texto"] = campo.get()
            jan.destroy()

        corpo = tk.Frame(jan, bg=SUPERFICIE)
        corpo.pack(padx=22, pady=18)
        tk.Label(corpo, text=mensagem, bg=SUPERFICIE, fg=TEXTO, font=(FONTE, 10),
                 wraplength=320, justify="left").pack(anchor="w")
        campo = ttk.Entry(corpo, width=28)
        campo.pack(fill="x", pady=(10, 0))
        campo.insert(0, inicial)
        botoes = tk.Frame(corpo, bg=SUPERFICIE)
        botoes.pack(fill="x", pady=(16, 0))
        ttk.Button(botoes, text="Salvar", style="Primary.TButton",
                   command=confirmar).pack(side="right")
        ttk.Button(botoes, text="Cancelar", style="Ghost.TButton",
                   command=jan.destroy).pack(side="right", padx=(0, 8))
        campo.bind("<Return>", lambda _e: confirmar())
        jan.bind("<Escape>", lambda _e: jan.destroy())
        jan.update_idletasks()
        x = self.winfo_rootx() + (self.winfo_width() - jan.winfo_width()) // 2
        y = self.winfo_rooty() + (self.winfo_height() - jan.winfo_height()) // 3
        jan.geometry(f"+{max(x, 0)}+{max(y, 0)}")
        campo.focus_set()
        jan.wait_visibility()
        jan.grab_set()
        self.wait_window(jan)
        return resultado["texto"]

    def _definir_ganhos(self) -> None:
        c = self._controle
        inicial = "" if c.renda is None else f"{c.renda:.2f}".replace(".", ",")
        texto = self._dialogo_valor(
            "Ganhos do mês",
            f"Quanto você ganha em {MESES[c.mes - 1]}/{c.ano}? Os meses seguintes "
            "repetem este valor até você alterá-lo.", inicial)
        if texto is None:
            return
        try:
            c.definir_renda(self._ler_valor(texto))
        except ValueError as erro:
            messagebox.showerror("Ganhos inválidos", str(erro))
            return
        self._repo.salvar(c)
        self._atualizar_tela()

    def _definir_limite(self) -> None:
        try:
            valor = self._ler_valor(self._ent_limite.get())
            self._controle.definir_limite(
                self._categoria_de(self._cmb_cat_limite.get()), valor)
        except ValueError as erro:
            messagebox.showerror("Limite inválido", str(erro))
            return
        self._repo.salvar(self._controle)
        self._ent_limite.delete(0, "end")
        self._atualizar_tela()

    def _remover_gasto(self) -> None:
        gasto = self._gasto_selecionado("Remover")
        if gasto is None:
            return
        apenas_esta = True
        if gasto.total_parcelas > 1:
            resposta = messagebox.askyesnocancel(
                "Remover compra parcelada",
                f"'{gasto.descricao}' foi parcelada em {gasto.total_parcelas}x.\n\n"
                f"Sim: remover todas as parcelas\n"
                f"Não: remover só esta ({gasto.parcela}/{gasto.total_parcelas})\n"
                "Cancelar: manter tudo")
            if resposta is None:
                return
            apenas_esta = not resposta
        elif not messagebox.askyesno("Confirmar", f"Remover '{gasto.descricao}'?"):
            return
        self._gestor.remover(gasto, apenas_esta=apenas_esta)
        if self._editando is not None:
            self._sair_edicao()
        self._atualizar_tela()

    # -- atualização visual -------------------------------------------------
    def _atualizar_tela(self) -> None:
        c = self._controle
        self.title(f"Controle de Gastos - {MESES[c.mes - 1]}/{c.ano}")

        self._tree.delete(*self._tree.get_children())
        ordenados = sorted(enumerate(c.gastos), key=lambda par: par[1].data)
        for posicao, (indice, g) in enumerate(ordenados):
            self._tree.insert("", "end", iid=str(indice),
                              tags=("par" if posicao % 2 else "impar",),
                              values=(g.data.strftime("%d/%m"), g.categoria.value, g.titulo,
                                      g.pagamento_resumo, moeda(g.valor)))
        if c.gastos:
            self._vazio.place_forget()
        else:
            self._vazio.place(in_=self._tree, relx=0.5, rely=0.6, anchor="center")

        total, totais, limites = c.total(), c.total_por_categoria(), c.limites
        self._atualizar_kpis(total, totais, limites)
        self._desenhar_rosca(total, totais)
        self._atualizar_cartao()

        for cat, (barra, rotulo) in self._linhas_resumo.items():
            valor, limite = totais[cat], limites.get(cat)
            if limite:
                razao = valor / limite
                barra["value"] = min(float(razao) * 100, 100)
                cor = ("Vermelho" if razao > 1 else
                       "Amarelo" if razao >= LIMIAR_ALERTA else "Verde")
                rotulo.configure(text=f"{moeda(valor)} / {moeda(limite)}",
                                 fg=COR_PERIGO if razao > 1 else MUDO)
            else:
                barra["value"], cor = 0, "Verde"
                rotulo.configure(text=f"{moeda(valor)} (sem limite)", fg=MUDO)
            barra.configure(style=f"{cor}.Horizontal.TProgressbar")

    def _atualizar_kpis(self, total: Decimal, totais: dict, limites: dict) -> None:
        c = self._controle
        renda, n = c.renda, len(c.gastos)
        for valor, _ in self._kpis.values():
            valor.configure(fg=TEXTO)

        valor, sub = self._kpis["ganhos"]
        if renda is None:
            valor.configure(text="—", fg=MUDO)
            sub.configure(text="Informe quanto você ganha")
            self._lnk_ganhos.configure(text="Definir")
        else:
            valor.configure(text=moeda(renda))
            sub.configure(text="Repete nos próximos meses")
            self._lnk_ganhos.configure(text="Editar")

        valor, sub = self._kpis["total"]
        valor.configure(text=moeda(total))
        extra = f", {total / renda * 100:.0f}% dos ganhos" if renda else ""
        sub.configure(text=f"{n} gasto{'' if n == 1 else 's'}{extra}")

        valor, sub = self._kpis["situacao"]
        situacao = c.situacao()
        if situacao is None:
            valor.configure(text="—", fg=MUDO)
            sub.configure(text="Defina seus ganhos")
        else:
            saldo = c.saldo()
            valor.configure(text=situacao.value, fg=COR_SITUACAO[situacao])
            sub.configure(text={
                Situacao.FOLGA: f"Sobram {moeda(saldo)}",
                Situacao.APERTADO: f"Restam {moeda(saldo)}",
                Situacao.ESTOURADO: f"{moeda(-saldo)} acima dos ganhos",
            }[situacao])

        valor, sub = self._kpis["categoria"]
        if total > 0:
            cat = max(totais, key=totais.get)
            valor.configure(text=cat.value)
            sub.configure(text=f"{moeda(totais[cat])}, {totais[cat] / total * 100:.0f}% do total")
        else:
            valor.configure(text="—")
            sub.configure(text="Sem gastos ainda")

        valor, sub = self._kpis["limites"]
        excedidos = [k for k, lim in limites.items() if totais[k] > lim]
        atencao = [k for k, lim in limites.items()
                   if k not in excedidos and totais[k] >= lim * LIMIAR_ALERTA]
        plural = lambda q, palavra: f"{q} {palavra}{'' if q == 1 else 's'}"  # noqa: E731
        if excedidos:
            valor.configure(text=f"{plural(len(excedidos), 'excedido')}", fg=COR_PERIGO)
            sub.configure(text=", ".join(k.value for k in excedidos))
        elif atencao:
            valor.configure(text=f"{len(atencao)} em atenção", fg=COR_ATENCAO)
            sub.configure(text=", ".join(k.value for k in atencao))
        elif limites:
            valor.configure(text="Sob controle", fg=COR_OK)
            sub.configure(text=f"{plural(len(limites), 'limite')} definido{'' if len(limites) == 1 else 's'}")
        else:
            valor.configure(text="Nenhum limite", fg=MUDO)
            sub.configure(text="Defina um limite abaixo")

    def _atualizar_cartao(self) -> None:
        c = self._controle
        por_forma = c.total_por_forma()
        credito, pix = por_forma[FormaPagamento.CREDITO], por_forma[FormaPagamento.PIX]
        total = credito + pix
        futuro = self._gestor.credito_nos_proximos_meses(c.mes, c.ano)

        # gráfico: uma barra dividida entre crédito e Pix, com a legenda embaixo
        cv, largura = self._cv_pag, 250
        cv.delete("all")
        if total == 0:
            cv.create_rectangle(0, 6, largura, 28, fill="#E5EBEA", outline="")
            cv.create_text(0, 52, text="Sem gastos neste mês", anchor="w", fill=MUDO,
                           font=(FONTE, 10))
        else:
            corte = float(credito / total) * largura
            if credito > 0:
                cv.create_rectangle(0, 6, corte, 28, fill=COR_PAGAMENTO[FormaPagamento.CREDITO],
                                    outline="")
            if pix > 0:
                cv.create_rectangle(corte, 6, largura, 28, fill=COR_PAGAMENTO[FormaPagamento.PIX],
                                    outline="")
            for i, (forma, valor) in enumerate(((FormaPagamento.CREDITO, credito),
                                                (FormaPagamento.PIX, pix))):
                y = 48 + i * 22
                cv.create_rectangle(0, y - 5, 10, y + 5, fill=COR_PAGAMENTO[forma], outline="")
                cv.create_text(18, y, text=forma.value, anchor="w", fill=TEXTO, font=(FONTE, 10))
                cv.create_text(190, y, text=moeda(valor), anchor="e", fill=TEXTO, font=(FONTE, 10))
                cv.create_text(250, y, text=f"{valor / total * 100:.0f}%", anchor="e",
                               fill=MUDO, font=(FONTE, 10))

        self._lbl_cartao["mes"].configure(text=moeda(credito))
        self._lbl_cartao["futuro"].configure(text=moeda(futuro))
        self._lbl_cartao["total"].configure(text=moeda(credito + futuro))

        nivel = c.nivel_cartao()
        if nivel is None:
            self._lbl_nivel.configure(text="Cartão: sem avaliação", bg="#E5E7EB", fg=MUDO)
            self._lbl_nivel_sub.configure(text="Defina seus ganhos para avaliar o cartão.")
        else:
            fundo, texto = COR_NIVEL[nivel]
            self._lbl_nivel.configure(text=f"Cartão: {nivel.value}", bg=fundo, fg=texto)
            self._lbl_nivel_sub.configure(text=(
                f"{credito / c.renda * 100:.0f}% dos ganhos vão para o cartão. "
                f"Bom até {LIMIAR_CARTAO_BOM * 100:.0f}%, médio até {LIMIAR_CARTAO_MEDIO * 100:.0f}%."))

    def _desenhar_rosca(self, total: Decimal, totais: dict) -> None:
        cv = self._cv
        cv.delete("all")
        cx, cy, raio, largura = 72, 115, 58, 22
        caixa = (cx - raio, cy - raio, cx + raio, cy + raio)
        fatias = sorted(((c, v) for c, v in totais.items() if v > 0),
                        key=lambda par: par[1], reverse=True)
        if not fatias:
            cv.create_oval(*caixa, outline="#E5EBEA", width=largura)
            cv.create_text(cx, cy, text="Sem gastos", fill=MUDO, font=(FONTE, 10))
            return

        inicio = 90.0  # começa no topo e segue no sentido horário
        for cat, valor in fatias:
            extensao = -359.99 if len(fatias) == 1 else -float(valor / total) * 360
            cv.create_arc(*caixa, start=inicio, extent=extensao, style="arc",
                          width=largura, outline=CORES_CATEGORIA[cat])
            inicio += extensao
        cv.create_text(cx, cy - 9, text="Total", fill=MUDO, font=(FONTE, 9))
        cv.create_text(cx, cy + 9, text=moeda(total), fill=TEXTO, font=(FONTE, 10, "bold"))

        y0 = cy - (len(fatias) - 1) * 13
        for i, (cat, valor) in enumerate(fatias):
            y = y0 + i * 26
            cv.create_rectangle(154, y - 5, 164, y + 5, fill=CORES_CATEGORIA[cat], outline="")
            cv.create_text(172, y, text=cat.value, anchor="w", fill=TEXTO, font=(FONTE, 10))
            cv.create_text(296, y, text=f"{valor / total * 100:.0f}%", anchor="e",
                           fill=MUDO, font=(FONTE, 10))


def main() -> None:
    App().mainloop()


if __name__ == "__main__":
    main()