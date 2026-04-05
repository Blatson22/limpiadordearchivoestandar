#!/usr/bin/env python3
"""
CleanBot — Limpiador de archivos profesional
Compatible con Windows, macOS y Linux.
"""
from __future__ import annotations
import os
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk


# ══════════════════════════════════════════════════════════
#  PALETA DE COLORES
# ══════════════════════════════════════════════════════════

BG      = "#0d0f18"
SB      = "#161929"
SB2     = "#1c2030"
PANEL   = "#11141e"
CARD    = "#1a1d2e"
CARD2   = "#1e2236"
HDR     = "#0f1120"
BORDER  = "#252a3e"
SEL     = "#1e3060"
ACCENT  = "#5b8dee"
ACCENT2 = "#3f6ac8"
DANGER  = "#e05260"
DANGER2 = "#b83f4d"
SUCCESS = "#3ecf8e"
WARN    = "#f5a623"
PURPLE  = "#c084fc"
TEXT    = "#e8eaf2"
SUB     = "#6b7290"
MUTED   = "#3a3f5c"

EXT_COLOR: dict[str, str] = {
    ".temp": WARN,
    ".tmp":  WARN,
    ".log":  SUB,
    ".bak":  PURPLE,
    ".exe":  DANGER,
    "zero":  "#ef4444",
}


# ══════════════════════════════════════════════════════════
#  FUENTES — DETECCIÓN MULTIPLATAFORMA
# ══════════════════════════════════════════════════════════

def _pick_font(candidates: list[str], available: set[str]) -> str:
    for f in candidates:
        if f in available:
            return f
    return "TkDefaultFont"


def _pick_mono(candidates: list[str], available: set[str]) -> str:
    for f in candidates:
        if f in available:
            return f
    return "TkFixedFont"


def _load_fonts() -> tuple[str, str]:
    try:
        import tkinter.font as tkfont
        avail = set(tkfont.families())
    except Exception:
        avail = set()

    ui_candidates = [
        "Segoe UI", "SF Pro Display", "Helvetica Neue",
        "Ubuntu", "Noto Sans", "DejaVu Sans", "Arial",
    ]
    mono_candidates = [
        "Consolas", "SF Mono", "Menlo", "Monaco",
        "Ubuntu Mono", "DejaVu Sans Mono", "Courier New",
    ]
    return _pick_font(ui_candidates, avail), _pick_mono(mono_candidates, avail)


# Se inicializan después de crear la ventana principal
UI_FONT  = "TkDefaultFont"
MONO     = "TkFixedFont"


def _setup_fonts() -> None:
    global UI_FONT, MONO, \
           FONT_H1, FONT_H2, FONT_BODY, FONT_SMALL, FONT_LABEL, FONT_MONO
    UI_FONT, MONO = _load_fonts()
    FONT_H1    = (UI_FONT, 15, "bold")
    FONT_H2    = (UI_FONT, 10, "bold")
    FONT_BODY  = (UI_FONT, 9)
    FONT_SMALL = (UI_FONT, 8)
    FONT_LABEL = (UI_FONT, 7, "bold")
    FONT_MONO  = (MONO,    9)


# Valores por defecto hasta que _setup_fonts() se llame
FONT_H1    = (UI_FONT, 15, "bold")
FONT_H2    = (UI_FONT, 10, "bold")
FONT_BODY  = (UI_FONT, 9)
FONT_SMALL = (UI_FONT, 8)
FONT_LABEL = (UI_FONT, 7, "bold")
FONT_MONO  = (MONO,    9)


# ══════════════════════════════════════════════════════════
#  UTILIDADES
# ══════════════════════════════════════════════════════════

def fmt_size(b: int) -> str:
    if b == 0:
        return "0 B"
    for unit in ("B", "KB", "MB", "GB"):
        if b < 1024:
            return f"{b:.1f} {unit}"
        b /= 1024
    return f"{b:.1f} TB"


def ext_tag(nombre: str, tam: int) -> str:
    if tam == 0:
        return "zero"
    ext = os.path.splitext(nombre)[1].lower()
    return {".exe": "exe", ".bak": "bak", ".log": "log",
            ".temp": "temp", ".tmp": "temp"}.get(ext, "")


# ══════════════════════════════════════════════════════════
#  TOOLTIP
# ══════════════════════════════════════════════════════════

class Tooltip:
    _DELAY = 500

    def __init__(self, widget: tk.Widget, text: str) -> None:
        self._w    = widget
        self._text = text
        self._win: tk.Toplevel | None = None
        self._job: str | None = None
        widget.bind("<Enter>", self._schedule)
        widget.bind("<Leave>", self._cancel)

    def _schedule(self, _=None) -> None:
        self._cancel()
        self._job = self._w.after(self._DELAY, self._show)

    def _cancel(self, _=None) -> None:
        if self._job:
            self._w.after_cancel(self._job)
            self._job = None
        if self._win:
            self._win.destroy()
            self._win = None

    def _show(self) -> None:
        x = self._w.winfo_rootx() + 14
        y = self._w.winfo_rooty() + self._w.winfo_height() + 4
        self._win = tw = tk.Toplevel(self._w)
        tw.wm_overrideredirect(True)
        tw.wm_geometry(f"+{x}+{y}")
        tw.attributes("-alpha", 0.95)
        tk.Label(
            tw, text=f"  {self._text}  ",
            font=FONT_SMALL, bg="#1e2540", fg=TEXT,
            pady=5, relief="flat",
        ).pack()


# ══════════════════════════════════════════════════════════
#  APLICACIÓN
# ══════════════════════════════════════════════════════════

class CleanBot:

    FILTROS: list[tuple[str, list[str], str]] = [
        (".temp / .tmp", [".temp", ".tmp"], "Archivos temporales del sistema"),
        ("0 bytes",      ["zero"],          "Archivos completamente vacíos"),
        (".log",         [".log"],          "Registros y logs del sistema"),
        (".bak",         [".bak"],          "Copias de seguridad antiguas"),
        (".exe",         [".exe"],          "Ejecutables de Windows"),
    ]

    # ── Init ──────────────────────────────────────────────

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("CleanBot")
        self.root.geometry("1120x700")
        self.root.minsize(920, 560)
        self.root.configure(bg=BG)

        # Estado
        self._carpetas: list[str]             = []
        self._archivos: list[tuple[str, str]] = []
        self._iid_map:  dict[str, int]        = {}
        self._scanning  = False
        self._sort_rev: dict[str, bool]       = {}
        self._hidden:   set[str]              = set()

        # Variables de UI
        self._filtro_vars = [tk.BooleanVar(value=(i == 0))
                             for i in range(len(self.FILTROS))]
        self._busq_var = tk.StringVar()
        self._busq_var.trace_add("write", self._on_busqueda)

        self._build_styles()
        self._build_ui()
        self._bind_keys()

    # ── Estilos ───────────────────────────────────────────

    def _build_styles(self) -> None:
        s = ttk.Style(self.root)
        s.theme_use("clam")
        s.configure(".", background=BG, foreground=TEXT,
                    font=FONT_BODY, borderwidth=0, relief="flat")

        s.configure("CB.Treeview",
                    background=CARD, foreground=TEXT,
                    fieldbackground=CARD, rowheight=28,
                    borderwidth=0, font=FONT_MONO)
        s.configure("CB.Treeview.Heading",
                    background=CARD2, foreground=SUB,
                    font=FONT_H2, relief="flat", borderwidth=0)
        s.map("CB.Treeview",
              background=[("selected", SEL)],
              foreground=[("selected", TEXT)])
        s.map("CB.Treeview.Heading",
              background=[("active", BORDER)])

        s.configure("CB.Vertical.TScrollbar",
                    background=CARD2, troughcolor=CARD,
                    arrowcolor=SUB, borderwidth=0, width=8)
        s.map("CB.Vertical.TScrollbar",
              background=[("active", BORDER)])

        s.configure("CB.Horizontal.TProgressbar",
                    troughcolor=CARD2, background=ACCENT,
                    borderwidth=0, thickness=3)

        s.configure("CB.TCheckbutton",
                    background=SB, foreground=TEXT,
                    font=FONT_BODY, focuscolor=SB)
        s.map("CB.TCheckbutton",
              background=[("active", SB)],
              foreground=[("active", ACCENT)])

        s.configure("Folder.Treeview",
                    background=SB2, foreground=TEXT,
                    fieldbackground=SB2, rowheight=24,
                    borderwidth=0, font=FONT_SMALL)
        s.map("Folder.Treeview",
              background=[("selected", ACCENT2)],
              foreground=[("selected", TEXT)])

    # ── Build UI ──────────────────────────────────────────

    def _build_ui(self) -> None:
        self._mk_header()
        self._sep(self.root)

        body = tk.Frame(self.root, bg=BG)
        body.pack(fill=tk.BOTH, expand=True)

        sb = tk.Frame(body, bg=SB, width=272)
        sb.pack(side=tk.LEFT, fill=tk.Y)
        sb.pack_propagate(False)
        self._mk_sidebar(sb)

        tk.Frame(body, bg=BORDER, width=1).pack(side=tk.LEFT, fill=tk.Y)

        main = tk.Frame(body, bg=PANEL)
        main.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self._mk_main(main)

        self._mk_statusbar()

    # ── Header ────────────────────────────────────────────

    def _mk_header(self) -> None:
        h = tk.Frame(self.root, bg=HDR, height=56)
        h.pack(fill=tk.X)
        h.pack_propagate(False)

        tk.Label(h, text="⚙", font=(UI_FONT, 18),
                 bg=HDR, fg=ACCENT).pack(side=tk.LEFT, padx=(18, 6), pady=8)

        tk.Label(h, text="CleanBot", font=FONT_H1,
                 bg=HDR, fg=TEXT).pack(side=tk.LEFT)

        tk.Label(h, text=" · Limpiador de archivos",
                 font=FONT_BODY, bg=HDR, fg=SUB).pack(side=tk.LEFT, pady=6)

        # Atajos de teclado
        right = tk.Frame(h, bg=HDR)
        right.pack(side=tk.RIGHT, padx=18)
        atajos = [("F5", "Escanear"), ("Del", "Eliminar"),
                  ("Ctrl+A", "Seleccionar todo"), ("Esc", "Deseleccionar")]
        for tecla, tip in atajos:
            lbl = tk.Label(right, text=f" {tecla} ", font=FONT_LABEL,
                           bg=MUTED, fg=SUB, padx=5, pady=3)
            lbl.pack(side=tk.LEFT, padx=3)
            Tooltip(lbl, tip)

    # ── Sidebar ───────────────────────────────────────────

    def _mk_sidebar(self, sb: tk.Frame) -> None:

        # ─── Carpetas ───
        self._section_title(sb, "CARPETAS")

        row = tk.Frame(sb, bg=SB)
        row.pack(fill=tk.X, padx=12, pady=(4, 0))
        btn_add = self._btn(row, "+ Añadir", ACCENT, ACCENT2, self._add_folder)
        btn_add.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 4))
        btn_clr = self._btn(row, "✕ Limpiar", MUTED, BORDER,
                            self._clear_folders, fg=SUB)
        btn_clr.pack(side=tk.LEFT, fill=tk.X, expand=True)
        Tooltip(btn_add, "Añadir carpeta al escaneo")
        Tooltip(btn_clr, "Vaciar lista de carpetas")

        fwrap = tk.Frame(sb, bg=SB2,
                         highlightthickness=1, highlightbackground=BORDER)
        fwrap.pack(fill=tk.X, padx=12, pady=6)

        self._folder_lb = tk.Listbox(
            fwrap, bg=SB2, fg=TEXT, selectbackground=ACCENT2,
            selectforeground=TEXT, font=FONT_SMALL, bd=0, relief="flat",
            highlightthickness=0, height=5, activestyle="none",
            exportselection=False,
        )
        self._folder_lb.pack(side=tk.LEFT, fill=tk.X, expand=True,
                              padx=4, pady=4)

        sb_fl = tk.Scrollbar(fwrap, bg=SB2, troughcolor=SB2,
                             bd=0, relief="flat", width=5)
        sb_fl.pack(side=tk.RIGHT, fill=tk.Y)
        self._folder_lb.configure(yscrollcommand=sb_fl.set)
        sb_fl.configure(command=self._folder_lb.yview)
        self._folder_lb.bind("<Double-1>", self._remove_selected_folder)

        btn_rem = self._btn(sb, "− Quitar seleccionada", MUTED, BORDER,
                            self._remove_selected_folder, fg=SUB)
        btn_rem.pack(fill=tk.X, padx=12, pady=(0, 4))
        Tooltip(btn_rem, "Doble clic en la lista también funciona")

        self._div(sb)

        # ─── Búsqueda ───
        self._section_title(sb, "BUSCAR EN RESULTADOS")
        bwrap = tk.Frame(sb, bg=SB2,
                         highlightthickness=1, highlightbackground=BORDER)
        bwrap.pack(fill=tk.X, padx=12, pady=4)

        tk.Label(bwrap, text="⌕", bg=SB2, fg=SUB,
                 font=(UI_FONT, 11)).pack(side=tk.LEFT, padx=(8, 2))

        self._busq_entry = tk.Entry(
            bwrap, textvariable=self._busq_var,
            bg=SB2, fg=TEXT, insertbackground=ACCENT,
            font=FONT_BODY, bd=0, relief="flat", highlightthickness=0,
        )
        self._busq_entry.pack(side=tk.LEFT, fill=tk.X, expand=True,
                               padx=4, pady=7)

        self._btn_clear_search = tk.Label(
            bwrap, text="×", bg=SB2, fg=SUB,
            font=(UI_FONT, 12), cursor="hand2", padx=6,
        )
        self._btn_clear_search.pack(side=tk.RIGHT)
        self._btn_clear_search.bind("<Button-1>", lambda _: self._busq_var.set(""))

        self._div(sb)

        # ─── Tipos de archivo ───
        self._section_title(sb, "TIPOS DE ARCHIVO")
        for i, (label, tipos, tip) in enumerate(self.FILTROS):
            row2 = tk.Frame(sb, bg=SB)
            row2.pack(fill=tk.X, padx=8, pady=2)
            color = EXT_COLOR.get(tipos[0], SUB)
            tk.Label(row2, text="●", font=FONT_LABEL,
                     bg=SB, fg=color).pack(side=tk.LEFT, padx=(8, 4))
            cb = ttk.Checkbutton(row2, text=label,
                                 variable=self._filtro_vars[i],
                                 style="CB.TCheckbutton")
            cb.pack(side=tk.LEFT, anchor=tk.W)
            Tooltip(cb, tip)

        self._div(sb)

        # ─── Acciones ───
        self._section_title(sb, "ACCIONES")

        self._btn_scan = self._btn(
            sb, "⊙  Escanear  [F5]", ACCENT, ACCENT2, self.iniciar_escaneo)
        self._btn_scan.pack(fill=tk.X, padx=12, pady=(4, 2))

        self._btn(sb, "◉  Seleccionar todo  [Ctrl+A]",
                  MUTED, BORDER, self.sel_todo, fg=TEXT,
                  ).pack(fill=tk.X, padx=12, pady=2)

        self._btn(sb, "○  Deseleccionar todo  [Esc]",
                  MUTED, BORDER, self.desel_todo, fg=TEXT,
                  ).pack(fill=tk.X, padx=12, pady=2)

        # Espacio flexible + separador + botón eliminar
        tk.Frame(sb, bg=SB).pack(fill=tk.BOTH, expand=True)
        self._div(sb, padx=8, pady=4)

        self._btn(sb, "🗑  Eliminar seleccionados  [Del]",
                  DANGER, DANGER2, self.eliminar_archivos,
                  ).pack(fill=tk.X, padx=12, pady=(4, 12))

    # ── Panel principal ───────────────────────────────────

    def _mk_main(self, parent: tk.Frame) -> None:
        # Barra superior
        toolbar = tk.Frame(parent, bg=PANEL)
        toolbar.pack(fill=tk.X, padx=16, pady=(14, 6))

        tk.Label(toolbar, text="Resultados del escaneo",
                 font=FONT_H2, bg=PANEL, fg=TEXT).pack(side=tk.LEFT)

        self._lbl_badge = tk.Label(
            toolbar, text="", font=FONT_LABEL,
            bg=ACCENT, fg="white", padx=8, pady=2,
        )

        self._lbl_count = tk.Label(
            toolbar, text="", font=FONT_SMALL, bg=PANEL, fg=SUB)
        self._lbl_count.pack(side=tk.RIGHT)

        # Barra de progreso
        self._pbar = ttk.Progressbar(
            parent, mode="indeterminate",
            style="CB.Horizontal.TProgressbar")
        self._pbar.pack(fill=tk.X, padx=16, pady=(0, 8))

        # Treeview
        wrap = tk.Frame(parent, bg=CARD,
                        highlightthickness=1, highlightbackground=BORDER)
        wrap.pack(fill=tk.BOTH, expand=True, padx=16, pady=(0, 14))

        cols   = ("nombre", "tipo", "tam", "carpeta")
        hdrs   = ["Nombre de archivo", "Tipo", "Tamaño", "Ubicación"]
        widths = [240, 72, 90, 500]
        mins   = [130, 52, 64, 200]
        ancs   = [tk.W, tk.W, tk.CENTER, tk.W]
        strs   = [False, False, False, True]

        self._tree = ttk.Treeview(
            wrap, columns=cols, show="headings",
            style="CB.Treeview", selectmode="extended")

        for c, h, a, w, m, st in zip(cols, hdrs, ancs, widths, mins, strs):
            self._tree.heading(c, text=h, anchor=a,
                               command=lambda col=c: self._sort(col))
            self._tree.column(c, width=w, minwidth=m, stretch=st)

        sy = ttk.Scrollbar(wrap, orient=tk.VERTICAL,
                           command=self._tree.yview,
                           style="CB.Vertical.TScrollbar")
        sx = tk.Scrollbar(wrap, orient=tk.HORIZONTAL,
                          command=self._tree.xview,
                          bg=CARD2, troughcolor=CARD,
                          bd=0, relief="flat", width=6)
        self._tree.configure(yscrollcommand=sy.set, xscrollcommand=sx.set)
        self._tree.bind("<<TreeviewSelect>>", self._on_sel)

        sy.pack(side=tk.RIGHT, fill=tk.Y)
        sx.pack(side=tk.BOTTOM, fill=tk.X)
        self._tree.pack(fill=tk.BOTH, expand=True)

        # Tags de color por tipo
        self._tree.tag_configure("zero", foreground="#ef4444", background=CARD)
        self._tree.tag_configure("exe",  foreground=DANGER,    background=CARD)
        self._tree.tag_configure("bak",  foreground=PURPLE,    background=CARD)
        self._tree.tag_configure("log",  foreground=SUB,       background=CARD)
        self._tree.tag_configure("temp", foreground=WARN,      background=CARD)
        self._tree.tag_configure("row0", background=CARD)
        self._tree.tag_configure("row1", background=CARD2)

        # Estado vacío — instrucciones de inicio
        self._lbl_empty = tk.Label(
            parent,
            text=(
                "  1. Añade una carpeta usando el panel izquierdo\n"
                "  2. Activa los tipos de archivo que deseas detectar\n"
                "  3. Pulsa  Escanear  o la tecla  F5  para comenzar"
            ),
            font=FONT_BODY, bg=PANEL, fg=SUB,
            justify=tk.LEFT,
        )
        self._lbl_empty.place(relx=0.5, rely=0.5, anchor=tk.CENTER)

    # ── Status bar ────────────────────────────────────────

    def _mk_statusbar(self) -> None:
        self._sep(self.root)
        bar = tk.Frame(self.root, bg=HDR, height=26)
        bar.pack(fill=tk.X)
        bar.pack_propagate(False)

        dot = tk.Label(bar, text="●", font=FONT_LABEL,
                       bg=HDR, fg=SUCCESS)
        dot.pack(side=tk.LEFT, padx=(12, 4))
        self._status_dot = dot

        self._lbl_status = tk.Label(
            bar, text="Listo  ·  añade carpetas para comenzar",
            font=FONT_SMALL, bg=HDR, fg=SUB)
        self._lbl_status.pack(side=tk.LEFT)

        self._lbl_space = tk.Label(
            bar, text="", font=FONT_SMALL, bg=HDR, fg=SUB)
        self._lbl_space.pack(side=tk.RIGHT, padx=14)

    # ── Helpers de widgets ────────────────────────────────

    def _btn(self, parent: tk.Widget, text: str, bg: str, hover: str,
             cmd, fg: str = "white") -> tk.Button:
        b = tk.Button(
            parent, text=text, command=cmd,
            bg=bg, fg=fg, activebackground=hover, activeforeground=fg,
            font=FONT_BODY, bd=0, relief="flat",
            cursor="hand2", padx=10, pady=7, anchor=tk.W,
        )
        b.bind("<Enter>", lambda _: b.configure(bg=hover))
        b.bind("<Leave>", lambda _: b.configure(bg=bg))
        return b

    def _section_title(self, parent: tk.Widget, text: str) -> None:
        tk.Label(parent, text=text, font=FONT_LABEL,
                 bg=SB, fg=MUTED).pack(anchor=tk.W, padx=14, pady=(10, 2))

    def _div(self, parent: tk.Widget, padx: int = 10, pady: int = 6) -> None:
        tk.Frame(parent, bg=BORDER, height=1).pack(
            fill=tk.X, padx=padx, pady=pady)

    def _sep(self, parent: tk.Widget) -> None:
        tk.Frame(parent, bg=BORDER, height=1).pack(fill=tk.X)

    def _set_status(self, msg: str, color: str = "") -> None:
        self._lbl_status.configure(text=msg, fg=color or SUB)
        self._status_dot.configure(fg=color or SUCCESS)

    def _bind_keys(self) -> None:
        self.root.bind("<F5>",        lambda _: self.iniciar_escaneo())
        self.root.bind("<Delete>",    lambda _: self.eliminar_archivos())
        self.root.bind("<Control-a>", lambda _: self.sel_todo())
        self.root.bind("<Escape>",    lambda _: self.desel_todo())

    # ══════════════════════════════════════════════════════
    #  GESTIÓN DE CARPETAS
    # ══════════════════════════════════════════════════════

    def _add_folder(self) -> None:
        ruta = filedialog.askdirectory(title="Seleccionar carpeta")
        if not ruta:
            return
        ruta = os.path.normpath(ruta)
        if ruta in self._carpetas:
            messagebox.showinfo("Duplicado", "Esa carpeta ya está en la lista.")
            return
        self._carpetas.append(ruta)
        nombre = os.path.basename(ruta) or ruta
        self._folder_lb.insert(tk.END, f"  {nombre}")
        self._folder_lb.itemconfig(tk.END, fg=TEXT)
        self._set_status(f"Carpeta añadida: {nombre}")

    def _remove_selected_folder(self, _event=None) -> None:
        sel = self._folder_lb.curselection()
        if not sel:
            return
        idx = sel[0]
        self._folder_lb.delete(idx)
        removed = self._carpetas.pop(idx)
        self._set_status(f"Carpeta quitada: {os.path.basename(removed) or removed}")

    def _clear_folders(self) -> None:
        if not self._carpetas:
            return
        if messagebox.askyesno("Limpiar lista",
                               "¿Eliminar todas las carpetas de la lista?"):
            self._carpetas.clear()
            self._folder_lb.delete(0, tk.END)
            self._set_status("Lista de carpetas vaciada.")

    # ══════════════════════════════════════════════════════
    #  ESCANEO
    # ══════════════════════════════════════════════════════

    def iniciar_escaneo(self) -> None:
        if self._scanning:
            return
        if not self._carpetas:
            messagebox.showerror("Sin carpetas",
                                 "Añade al menos una carpeta antes de escanear.")
            return

        tipos: set[str] = set()
        for var, (_, exts, _) in zip(self._filtro_vars, self.FILTROS):
            if var.get():
                tipos.update(exts)
        if not tipos:
            messagebox.showwarning("Sin filtros",
                                   "Activa al menos un tipo de archivo.")
            return

        self._scanning = True
        self._lbl_empty.place_forget()
        self._pbar.start(10)
        self._set_status("Escaneando…", WARN)
        self._lbl_count.configure(text="")
        self._lbl_space.configure(text="")
        self._btn_scan.configure(state=tk.DISABLED)

        threading.Thread(
            target=self._scan_worker,
            args=(list(self._carpetas), tipos),
            daemon=True,
        ).start()

    def _scan_worker(self, carpetas: list[str], tipos: set[str]) -> None:
        resultados: list[tuple[str, str, int]] = []
        visto: set[str] = set()

        for carpeta in carpetas:
            if not os.path.isdir(carpeta):
                continue
            for raiz, dirs, archivos in os.walk(carpeta):
                dirs[:] = [d for d in dirs if not d.startswith(".")]
                for arch in archivos:
                    ruta = os.path.join(raiz, arch)
                    if ruta in visto:
                        continue
                    try:
                        tam = os.path.getsize(ruta)
                        ext = os.path.splitext(arch)[1].lower()
                        if ext in tipos or ("zero" in tipos and tam == 0):
                            resultados.append((arch, ruta, tam))
                            visto.add(ruta)
                    except (PermissionError, OSError):
                        continue

        self.root.after(0, self._populate, resultados)

    def _populate(self, resultados: list[tuple[str, str, int]]) -> None:
        self._pbar.stop()
        self._scanning = False
        self._btn_scan.configure(state=tk.NORMAL)

        self._tree.delete(*self._tree.get_children())
        self._archivos.clear()
        self._iid_map.clear()
        self._hidden.clear()

        if not resultados:
            self._lbl_empty.configure(
                text="✓  Sin resultados — no se encontraron archivos con esos filtros",
                fg=SUCCESS,
            )
            self._lbl_empty.place(relx=0.5, rely=0.5, anchor=tk.CENTER)
            self._set_status("Escaneo completado — nada que limpiar.", SUCCESS)
            return

        total_bytes = 0
        batch: list[tuple] = []
        for i, (nombre, ruta, tam) in enumerate(resultados):
            ext  = os.path.splitext(nombre)[1].lower()
            tipo = ext.upper() if ext else "—"
            tag  = ext_tag(nombre, tam) or ("row0" if i % 2 == 0 else "row1")
            batch.append((nombre, tipo, fmt_size(tam),
                          os.path.dirname(ruta), tag, ruta))
            total_bytes += tam
            if len(batch) == 200:
                self._insert_batch(batch)
                batch.clear()

        if batch:
            self._insert_batch(batch)

        self._tree.selection_set(self._tree.get_children())

        n = len(resultados)
        plural = "s" if n != 1 else ""
        self._lbl_count.configure(
            text=f"{n} archivo{plural} encontrado{plural}")
        self._lbl_space.configure(
            text=f"Espacio recuperable: {fmt_size(total_bytes)}")
        self._set_status(
            f"Escaneo completado — {n} archivo{plural} en "
            f"{len(self._carpetas)} carpeta{'s' if len(self._carpetas) != 1 else ''}.",
            SUCCESS,
        )
        self._on_sel()

    def _insert_batch(self, batch: list[tuple]) -> None:
        for nombre, tipo, tam_str, carpeta, tag, ruta in batch:
            idx = len(self._archivos)
            iid = self._tree.insert(
                "", tk.END,
                values=(nombre, tipo, tam_str, carpeta),
                tags=(tag,),
            )
            self._archivos.append((nombre, ruta))
            self._iid_map[iid] = idx

    # ══════════════════════════════════════════════════════
    #  BÚSQUEDA EN VIVO
    # ══════════════════════════════════════════════════════

    def _on_busqueda(self, *_) -> None:
        q = self._busq_var.get().strip().lower()
        all_iids = list(self._tree.get_children()) + list(self._hidden)

        for iid in all_iids:
            if iid in self._hidden:
                try:
                    self._tree.reattach(iid, "", tk.END)
                    self._hidden.discard(iid)
                except tk.TclError:
                    continue
            try:
                vals = self._tree.item(iid, "values")
            except tk.TclError:
                continue

            if not vals:
                continue

            if q and q not in f"{vals[0]} {vals[3]}".lower():
                self._tree.detach(iid)
                self._hidden.add(iid)

    # ══════════════════════════════════════════════════════
    #  ORDENAR COLUMNAS
    # ══════════════════════════════════════════════════════

    def _sort(self, col: str) -> None:
        rev   = self._sort_rev.get(col, False)
        items = [(self._tree.set(k, col), k) for k in self._tree.get_children()]

        def key(pair: tuple) -> float | str:
            val = pair[0]
            if col == "tam":
                try:
                    num, unit = val.split()
                    mult = {"B": 1, "KB": 1024, "MB": 1024**2,
                            "GB": 1024**3, "TB": 1024**4}
                    return float(num) * mult.get(unit, 1)
                except Exception:
                    return 0.0
            return val.lower()

        items.sort(key=key, reverse=rev)
        for pos, (_, iid) in enumerate(items):
            self._tree.move(iid, "", pos)
        self._sort_rev[col] = not rev

        arrow = " ▲" if not rev else " ▼"
        all_cols = ("nombre", "tipo", "tam", "carpeta")
        for c in all_cols:
            base = self._tree.heading(c, "text").rstrip(" ▲▼")
            self._tree.heading(c, text=base + (arrow if c == col else ""))

    # ══════════════════════════════════════════════════════
    #  SELECCIÓN & BADGE
    # ══════════════════════════════════════════════════════

    def _on_sel(self, _=None) -> None:
        sel   = len(self._tree.selection())
        total = len(self._tree.get_children())
        if sel and total:
            self._lbl_badge.configure(text=f"  {sel} / {total}  ")
            self._lbl_badge.pack(side=tk.LEFT, padx=8)
        else:
            self._lbl_badge.pack_forget()

    def sel_todo(self) -> None:
        self._tree.selection_set(self._tree.get_children())

    def desel_todo(self) -> None:
        self._tree.selection_remove(self._tree.selection())

    # ══════════════════════════════════════════════════════
    #  ELIMINACIÓN
    # ══════════════════════════════════════════════════════

    def eliminar_archivos(self) -> None:
        seleccionados = self._tree.selection()
        if not seleccionados:
            messagebox.showwarning("Sin selección",
                                   "Selecciona al menos un archivo.")
            return

        n = len(seleccionados)
        if not messagebox.askyesno(
            "Confirmar eliminación",
            f"¿Eliminar {n} archivo{'s' if n != 1 else ''} de forma permanente?\n\n"
            "Esta acción no se puede deshacer.",
        ):
            return

        ok, errores = 0, []
        for iid in seleccionados:
            idx = self._iid_map.get(iid)
            if idx is None:
                continue
            nombre, ruta = self._archivos[idx]
            try:
                os.remove(ruta)
                self._tree.delete(iid)
                ok += 1
            except PermissionError:
                errores.append(f"• {nombre}  [sin permisos]")
            except FileNotFoundError:
                self._tree.delete(iid)
                ok += 1
            except Exception as exc:
                errores.append(f"• {nombre}  [{exc}]")

        self._rebuild_maps()
        self._on_sel()

        restantes = len(self._tree.get_children())
        self._lbl_count.configure(
            text=f"{restantes} archivo{'s' if restantes != 1 else ''} restante{'s' if restantes != 1 else ''}"
            if restantes else "")

        if restantes == 0:
            self._lbl_empty.configure(
                text="✓  Limpieza completa", fg=SUCCESS)
            self._lbl_empty.place(relx=0.5, rely=0.5, anchor=tk.CENTER)
            self._lbl_space.configure(text="")

        color = SUCCESS if not errores else WARN
        msg   = f"{ok} archivo{'s' if ok != 1 else ''} eliminado{'s' if ok != 1 else ''}"
        if errores:
            msg += f"  ·  {len(errores)} error{'es' if len(errores) != 1 else ''}"
        self._set_status(msg, color)

        if errores:
            messagebox.showwarning(
                "Completado con errores",
                f"{ok} archivo(s) eliminado(s).\n\n"
                "No se pudo eliminar:\n" + "\n".join(errores[:15]),
            )
        else:
            messagebox.showinfo(
                "Limpieza completa",
                f"{ok} archivo{'s' if ok != 1 else ''} eliminado{'s' if ok != 1 else ''} correctamente.",
            )

    def _rebuild_maps(self) -> None:
        nuevos:    list[tuple[str, str]] = []
        nuevo_map: dict[str, int]        = {}
        for iid in self._tree.get_children():
            old_idx = self._iid_map.get(iid)
            if old_idx is not None and old_idx < len(self._archivos):
                nuevo_map[iid] = len(nuevos)
                nuevos.append(self._archivos[old_idx])
        self._archivos = nuevos
        self._iid_map  = nuevo_map


# ══════════════════════════════════════════════════════════
#  ENTRY POINT
# ══════════════════════════════════════════════════════════

def main() -> None:
    root = tk.Tk()

    # Escala DPI para pantallas de alta resolución
    try:
        if sys.platform == "win32":
            from ctypes import windll
            windll.shcore.SetProcessDpiAwareness(1)
        root.tk.call("tk", "scaling", 1.25)
    except Exception:
        pass

    # Detectar fuentes disponibles en el sistema
    _setup_fonts()

    # Icono de ventana (solo en sistemas que lo soporten)
    try:
        root.iconbitmap(default="")
    except Exception:
        pass

    CleanBot(root)
    root.mainloop()


if __name__ == "__main__":
    main()
