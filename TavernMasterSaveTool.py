"""Tavern Master Savegame Tool – grafische Oberfläche.

Start über TavernMasterSaveTool.bat im Verzeichnis
...\\AppData\\LocalLow\\Untitled Studio\\Tavern Master\\CustomSave
"""

import sys

sys.dont_write_bytecode = True  # keine __pycache__-Ordner im Savegame-Verzeichnis

import os
import queue
import threading
import time
import traceback
from pathlib import Path

import tkinter as tk
from tkinter import font as tkfont
from tkinter import messagebox, ttk

import tm_savegame as tm

TOOL_DIR = Path(__file__).resolve().parent
WATCH_INTERVAL_MS = 1500
POLL_INTERVAL_MS = 40

C = {
    "bg": "#16171b",
    "panel": "#1d1f24",
    "card": "#25282f",
    "card_hi": "#30343c",
    "inset": "#2c2f37",
    "border": "#3a3f48",
    "text": "#ece7de",
    "muted": "#9aa0a8",
    "accent": "#d9a441",
    "accent_hi": "#ebb957",
    "accent_fg": "#1d1404",
    "select": "#4a3c20",
    "ok": "#93c47d",
    "warn": "#e8c26f",
    "err": "#ec7a7a",
    "disabled": "#5b6069",
}


def pick_font_family(root):
    families = set(tkfont.families(root))
    for name in ("Segoe UI", "Segoe UI Variable Text", "Inter", "Noto Sans", "DejaVu Sans"):
        if name in families:
            return name
    return tkfont.nametofont("TkDefaultFont").actual("family")


class Accordion(ttk.Frame):
    """Ein- und ausklappbarer Bereich."""

    def __init__(self, master, title, subtitle="", expanded=True, fill=False):
        super().__init__(master, style="Card.TFrame")
        self.fill = fill
        self.expanded = expanded
        self.header = ttk.Frame(self, style="AccHeader.TFrame", padding=(14, 10), cursor="hand2")
        self.header.pack(fill="x")
        self.arrow = ttk.Label(self.header, style="AccArrow.TLabel", width=2)
        self.arrow.pack(side="left")
        self.title = ttk.Label(self.header, text=title, style="AccTitle.TLabel")
        self.title.pack(side="left")
        self.subtitle = ttk.Label(self.header, text=subtitle, style="AccSub.TLabel")
        self.subtitle.pack(side="left", padx=(12, 0))
        for widget in (self.header, self.arrow, self.title, self.subtitle):
            widget.bind("<Button-1>", self.toggle)
        self.body = ttk.Frame(self, style="Card.TFrame", padding=(18, 6, 18, 16))
        self._render()

    def _render(self):
        self.arrow.configure(text="▾" if self.expanded else "▸")
        if self.expanded:
            self.body.pack(fill="both" if self.fill else "x", expand=self.fill)
        else:
            self.body.pack_forget()
        if self.winfo_manager() == "pack":
            self.pack_configure(expand=self.fill and self.expanded)

    def toggle(self, _event=None):
        self.expanded = not self.expanded
        self._render()


class ScrollFrame(ttk.Frame):
    """Rahmen mit vertikalem und horizontalem Scrollen."""

    def __init__(self, master, style="Card.TFrame"):
        super().__init__(master, style=style)
        self.canvas = tk.Canvas(self, background=C["card"], highlightthickness=0, borderwidth=0)
        self.vbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.hbar = ttk.Scrollbar(self, orient="horizontal", command=self.canvas.xview)
        self.canvas.configure(yscrollcommand=self.vbar.set, xscrollcommand=self.hbar.set)
        self.inner = ttk.Frame(self.canvas, style=style)
        self._window = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.canvas.grid(row=0, column=0, sticky="nsew")
        self.vbar.grid(row=0, column=1, sticky="ns")
        self.hbar.grid(row=1, column=0, sticky="ew")
        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)
        self.inner.bind("<Configure>", self._on_inner)
        self.canvas.bind("<Configure>", self._on_canvas)
        self.canvas.bind("<Enter>", self._bind_wheel)
        self.canvas.bind("<Leave>", self._unbind_wheel)

    def _on_inner(self, _event=None):
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _on_canvas(self, event):
        needed = self.inner.winfo_reqwidth()
        self.canvas.itemconfigure(self._window, width=max(event.width, needed))

    def _bind_wheel(self, _event=None):
        self.canvas.bind_all("<MouseWheel>", self._on_wheel)
        self.canvas.bind_all("<Shift-MouseWheel>", self._on_shift_wheel)
        self.canvas.bind_all("<Button-4>", lambda e: self.canvas.yview_scroll(-3, "units"))
        self.canvas.bind_all("<Button-5>", lambda e: self.canvas.yview_scroll(3, "units"))

    def _unbind_wheel(self, _event=None):
        for seq in ("<MouseWheel>", "<Shift-MouseWheel>", "<Button-4>", "<Button-5>"):
            self.canvas.unbind_all(seq)

    def _on_wheel(self, event):
        if self.inner.winfo_reqheight() > self.canvas.winfo_height():
            self.canvas.yview_scroll(int(-event.delta / 120) * 3, "units")

    def _on_shift_wheel(self, event):
        self.canvas.xview_scroll(int(-event.delta / 120) * 3, "units")

    def scroll_top(self):
        self.canvas.yview_moveto(0)
        self.canvas.xview_moveto(0)


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Tavern Master – Savegame Tool {}".format(tm.VERSION))
        self.configure(background=C["bg"])
        self.minsize(1120, 700)
        self._center(1320, 820)

        self.folder = tm.resolve_save_folder(TOOL_DIR)
        self.saves = []
        self.dir_signature = ()
        self.selected_path = None
        self.view_state = None
        self.busy = False
        self.trait_dirty = False
        self.clear_other_traits = False
        self.trait_rows = []
        self.action_buttons = []

        self.family = pick_font_family(self)
        self._setup_style()
        self._build_ui()
        self.report_callback_exception = self._on_callback_error

        self.rescan(initial=True)
        self.after(WATCH_INTERVAL_MS, self._watch)

    # ------------------------------------------------------------------ Layout
    def _center(self, width, height):
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        width, height = min(width, sw - 40), min(height, sh - 80)
        self.geometry("{}x{}+{}+{}".format(width, height, max((sw - width) // 2, 0), max((sh - height) // 3, 0)))

    def _font(self, size=10, weight="normal"):
        return (self.family, size, weight)

    def _setup_style(self):
        s = ttk.Style(self)
        s.theme_use("clam")
        s.configure(".", background=C["bg"], foreground=C["text"], fieldbackground=C["card_hi"],
                    bordercolor=C["border"], lightcolor=C["card"], darkcolor=C["card"],
                    troughcolor=C["panel"], focuscolor=C["accent"], font=self._font(10))
        s.configure("TFrame", background=C["bg"])
        s.configure("Panel.TFrame", background=C["panel"])
        s.configure("Card.TFrame", background=C["card"])
        s.configure("AccHeader.TFrame", background=C["card_hi"])
        s.configure("Inset.TFrame", background=C["inset"])
        s.configure("InsetTitle.TLabel", background=C["inset"], foreground=C["text"], font=self._font(10, "bold"))
        s.configure("InsetMuted.TLabel", background=C["inset"], foreground=C["muted"], font=self._font(9))
        s.configure("TLabel", background=C["bg"], foreground=C["text"])
        s.configure("Title.TLabel", background=C["bg"], font=self._font(17, "bold"))
        s.configure("Version.TLabel", background=C["bg"], foreground=C["accent"], font=self._font(10, "bold"))
        s.configure("Path.TLabel", background=C["bg"], foreground=C["muted"], font=self._font(9))
        s.configure("Panel.TLabel", background=C["panel"], foreground=C["text"])
        s.configure("PanelTitle.TLabel", background=C["panel"], font=self._font(12, "bold"))
        s.configure("PanelMuted.TLabel", background=C["panel"], foreground=C["muted"], font=self._font(9))
        s.configure("Count.TLabel", background=C["panel"], foreground=C["accent"], font=self._font(10, "bold"))
        s.configure("Card.TLabel", background=C["card"], foreground=C["text"])
        s.configure("CardTitle.TLabel", background=C["card"], font=self._font(12, "bold"))
        s.configure("CardMuted.TLabel", background=C["card"], foreground=C["muted"], font=self._font(9))
        s.configure("CardKey.TLabel", background=C["card"], foreground=C["muted"])
        s.configure("CardValue.TLabel", background=C["card"], foreground=C["text"], font=self._font(10, "bold"))
        s.configure("Big.TLabel", background=C["card"], foreground=C["accent"], font=self._font(22, "bold"))
        s.configure("Group.TLabel", background=C["card"], foreground=C["accent"], font=self._font(11, "bold"))
        s.configure("ColHead.TLabel", background=C["card"], foreground=C["muted"], font=self._font(8, "bold"))
        s.configure("Name.TLabel", background=C["card"], foreground=C["text"], font=self._font(10, "bold"))
        s.configure("Note.TLabel", background=C["card"], foreground=C["warn"], font=self._font(9))
        s.configure("AccArrow.TLabel", background=C["card_hi"], foreground=C["accent"], font=self._font(11, "bold"))
        s.configure("AccTitle.TLabel", background=C["card_hi"], font=self._font(11, "bold"))
        s.configure("AccSub.TLabel", background=C["card_hi"], foreground=C["muted"], font=self._font(9))
        for kind, color in (("", C["muted"]), ("Ok", C["ok"]), ("Warn", C["warn"]), ("Err", C["err"])):
            s.configure("Status{}.TLabel".format(kind), background=C["panel"], foreground=color, font=self._font(10))

        s.configure("Accent.TButton", background=C["accent"], foreground=C["accent_fg"], borderwidth=0,
                    focusthickness=0, padding=(16, 8), font=self._font(10, "bold"))
        s.map("Accent.TButton",
              background=[("disabled", C["card_hi"]), ("pressed", C["accent"]), ("active", C["accent_hi"])],
              foreground=[("disabled", C["disabled"])])
        s.configure("Ghost.TButton", background=C["card_hi"], foreground=C["text"], borderwidth=0,
                    focusthickness=0, padding=(14, 7))
        s.map("Ghost.TButton", background=[("disabled", C["card"]), ("active", C["border"])],
              foreground=[("disabled", C["disabled"])])

        s.configure("TEntry", fieldbackground=C["card_hi"], foreground=C["text"], insertcolor=C["text"],
                    bordercolor=C["border"], padding=6)
        s.map("TEntry", bordercolor=[("focus", C["accent"])])
        s.configure("TCombobox", fieldbackground=C["card_hi"], background=C["card_hi"],
                    foreground=C["text"], arrowcolor=C["accent"], bordercolor=C["border"], padding=6)
        s.map("TCombobox", fieldbackground=[("readonly", C["card_hi"])],
              foreground=[("readonly", C["text"]), ("disabled", C["disabled"])])

        s.configure("TCheckbutton", background=C["card"], foreground=C["text"], indicatorbackground=C["card_hi"],
                    indicatorforeground=C["accent_fg"], indicatorrelief="flat", indicatormargin=(2, 2, 2, 2),
                    focusthickness=0, padding=2)
        s.map("TCheckbutton", background=[("active", C["card"])],
              indicatorbackground=[("selected", C["accent"]), ("active", C["border"])])

        s.configure("TNotebook", background=C["bg"], borderwidth=0, tabmargins=(0, 0, 0, 0))
        s.configure("TNotebook", bordercolor=C["card"], lightcolor=C["card"], darkcolor=C["card"])
        s.configure("TNotebook.Tab", background=C["panel"], foreground=C["muted"], padding=(18, 9),
                    borderwidth=0, bordercolor=C["bg"], lightcolor=C["panel"], darkcolor=C["panel"],
                    font=self._font(10, "bold"))
        s.map("TNotebook.Tab", background=[("selected", C["card"]), ("active", C["card_hi"])],
              foreground=[("selected", C["accent"]), ("active", C["text"])],
              lightcolor=[("selected", C["card"])], darkcolor=[("selected", C["card"])],
              padding=[("selected", (18, 9))], expand=[("selected", (0, 0, 0, 0))])

        s.configure("Treeview", background=C["card"], fieldbackground=C["card"], foreground=C["text"],
                    rowheight=26, borderwidth=0)
        s.map("Treeview", background=[("selected", C["select"])], foreground=[("selected", C["text"])])
        s.configure("Treeview.Heading", background=C["card_hi"], foreground=C["muted"], relief="flat",
                    padding=(8, 6), font=self._font(9, "bold"))
        s.map("Treeview.Heading", background=[("active", C["border"])])
        s.configure("Vertical.TScrollbar", background=C["card_hi"], troughcolor=C["card"], arrowcolor=C["muted"],
                    bordercolor=C["card"])
        s.configure("Horizontal.TScrollbar", background=C["card_hi"], troughcolor=C["card"], arrowcolor=C["muted"],
                    bordercolor=C["card"])
        for orient in ("Vertical", "Horizontal"):
            s.map("{}.TScrollbar".format(orient),
                  background=[("disabled", C["card"]), ("pressed", C["border"]), ("active", C["border"])],
                  arrowcolor=[("disabled", C["card_hi"])])
        s.configure("Horizontal.TProgressbar", background=C["accent"], troughcolor=C["card"], bordercolor=C["panel"])

    def _build_ui(self):
        header = ttk.Frame(self, padding=(22, 16, 22, 10))
        header.pack(fill="x")
        title_row = ttk.Frame(header)
        title_row.pack(fill="x")
        ttk.Label(title_row, text="Tavern Master · Savegame Tool", style="Title.TLabel").pack(side="left")
        ttk.Label(title_row, text="v" + tm.VERSION, style="Version.TLabel").pack(side="left", padx=(10, 0), pady=(6, 0))
        self.path_label = ttk.Label(header, style="Path.TLabel")
        self.path_label.pack(fill="x", pady=(4, 0))

        statusbar = ttk.Frame(self, style="Panel.TFrame", padding=(22, 8))
        statusbar.pack(side="bottom", fill="x")
        self.progress = ttk.Progressbar(statusbar, mode="indeterminate", length=120)
        self.status_label = ttk.Label(statusbar, style="Status.TLabel", anchor="w", justify="left")
        self.status_label.pack(side="left", fill="x", expand=True)

        body = ttk.Frame(self, padding=(22, 0, 22, 14))
        body.pack(fill="both", expand=True)
        body.columnconfigure(1, weight=1)
        body.rowconfigure(0, weight=1)

        self._build_sidebar(body)
        self.notebook = ttk.Notebook(body)
        self.notebook.grid(row=0, column=1, sticky="nsew", padx=(16, 0))
        self._build_money_tab()
        self._build_staff_tab()
        self._build_barrel_tab()
        self._build_crate_tab()
        self._build_food_tab()

    def _build_sidebar(self, parent):
        side = ttk.Frame(parent, style="Panel.TFrame", padding=14, width=330)
        side.grid(row=0, column=0, sticky="nsw")
        side.grid_propagate(False)
        side.columnconfigure(0, weight=1)
        side.rowconfigure(2, weight=1)

        top = ttk.Frame(side, style="Panel.TFrame")
        top.grid(row=0, column=0, sticky="ew")
        ttk.Label(top, text="Savegames", style="PanelTitle.TLabel").pack(side="left")
        self.count_label = ttk.Label(top, style="Count.TLabel")
        self.count_label.pack(side="right")
        ttk.Label(side, text="Savegame auswählen, das bearbeitet werden soll:",
                  style="PanelMuted.TLabel").grid(row=1, column=0, sticky="w", pady=(6, 6))

        list_frame = ttk.Frame(side, style="Card.TFrame")
        list_frame.grid(row=2, column=0, sticky="nsew")
        list_frame.rowconfigure(0, weight=1)
        list_frame.columnconfigure(0, weight=1)
        self.save_tree = ttk.Treeview(list_frame, columns=("name", "modified"), show="headings",
                                      selectmode="browse", height=8)
        self.save_tree.heading("name", text="Datei")
        self.save_tree.heading("modified", text="Geändert")
        self.save_tree.column("name", width=150, anchor="w")
        self.save_tree.column("modified", width=128, anchor="w", stretch=False)
        self.save_tree.grid(row=0, column=0, sticky="nsew")
        sb = ttk.Scrollbar(list_frame, orient="vertical", command=self.save_tree.yview)
        sb.grid(row=0, column=1, sticky="ns")
        self.save_tree.configure(yscrollcommand=sb.set)
        self.save_tree.bind("<<TreeviewSelect>>", self.on_save_selected)

        self.rescan_button = ttk.Button(side, text="Ordner neu scannen", style="Ghost.TButton",
                                        command=lambda: self.rescan(initial=False))
        self.rescan_button.grid(row=3, column=0, sticky="ew", pady=(8, 12))

        card = ttk.Frame(side, style="Card.TFrame", padding=(14, 12))
        card.grid(row=4, column=0, sticky="ew")
        card.columnconfigure(1, weight=1)
        ttk.Label(card, text="Übersicht", style="CardTitle.TLabel").grid(row=0, column=0, columnspan=2,
                                                                       sticky="w", pady=(0, 6))
        self.summary_labels = {}
        rows = (("tavern", "Taverne"), ("money", "Geld"), ("staff", "Mitarbeiter"), ("guards", "Wachen"),
                ("barrels", "Getränkefässer"), ("crates", "Warenkisten"), ("foods", "Speisen max."),
                ("version", "Savegame-Version"), ("loaded", "Zuletzt geladen"))
        for i, (key, label) in enumerate(rows, start=1):
            ttk.Label(card, text=label, style="CardKey.TLabel").grid(row=i, column=0, sticky="w", pady=1)
            value = ttk.Label(card, text="–", style="CardValue.TLabel", anchor="e")
            value.grid(row=i, column=1, sticky="e", pady=1)
            self.summary_labels[key] = value

        ttk.Label(side, wraplength=300, justify="left", style="PanelMuted.TLabel",
                  text="Hinweis: Den Spielstand am besten im Hauptmenü bearbeiten. Ein im Spiel "
                       "geladener Spielstand wird beim nächsten Speichern vom Spiel überschrieben."
                  ).grid(row=5, column=0, sticky="ew", pady=(12, 0))

    def _tab(self, title):
        frame = ttk.Frame(self.notebook, style="Card.TFrame", padding=18)
        self.notebook.add(frame, text=title)
        return frame

    def _action(self, parent, text, command, style="Accent.TButton"):
        button = ttk.Button(parent, text=text, style=style, command=command, state="disabled")
        self.action_buttons.append(button)
        return button

    def _tree(self, parent, columns):
        frame = ttk.Frame(parent, style="Card.TFrame")
        tree = ttk.Treeview(frame, columns=[c[0] for c in columns], show="headings", selectmode="none")
        for key, title, width, anchor in columns:
            tree.heading(key, text=title)
            tree.column(key, width=width, anchor=anchor)
        sb = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=sb.set)
        tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        return frame, tree

    def _build_money_tab(self):
        tab = self._tab("Geld")
        ttk.Label(tab, text="Geldcheat", style="CardTitle.TLabel").pack(anchor="w")
        ttk.Label(tab, text="Setzt den Geldstand des gewählten Savegames auf {}.".format(
            tm.fmt_int(tm.MONEY_CHEAT)), style="CardMuted.TLabel").pack(anchor="w", pady=(2, 18))
        ttk.Label(tab, text="Aktueller Geldstand", style="CardKey.TLabel").pack(anchor="w")
        self.money_label = ttk.Label(tab, text="–", style="Big.TLabel")
        self.money_label.pack(anchor="w", pady=(0, 18))
        self._action(tab, "Geld auf {} setzen".format(tm.fmt_int(tm.MONEY_CHEAT)),
                     lambda: self.run_operation("Geldcheat", tm.op_money)).pack(anchor="w")

    def _build_staff_tab(self):
        tab = self._tab("Mitarbeiter")
        tab.configure(padding=(10, 12))

        quick = Accordion(tab, "Optionen 1 – 3", "Level, Skills und Gehalt für alle Mitarbeiter auf einmal")
        quick.pack(fill="x", pady=(0, 8))
        grid = ttk.Frame(quick.body, style="Card.TFrame")
        grid.pack(fill="x")
        for col in range(3):
            grid.columnconfigure(col, weight=1, uniform="quick")

        def option_card(col, title, text):
            card = ttk.Frame(grid, style="Inset.TFrame", padding=(14, 12))
            card.grid(row=0, column=col, sticky="nsew", padx=(0 if col == 0 else 6, 0 if col == 2 else 6))
            ttk.Label(card, text=title, style="InsetTitle.TLabel").pack(anchor="w")
            ttk.Label(card, text=text, style="InsetMuted.TLabel", wraplength=235,
                      justify="left").pack(anchor="w", fill="x", pady=(4, 10))
            return card

        card1 = option_card(0, "Option 1 – Mitarbeiterlevel",
                            "Stufe 10: wie beim Aufstieg im Spiel, je Stufe +1 Skillpunkt und +{} Gehalt, "
                            "auf Stufe 10 eine Zusatzfähigkeit. Stufe 1: Level und XP zurücksetzen; "
                            "andere Werte bleiben erhalten.".format(tm.LEVEL_UP_SALARY))
        self._action(card1, "Auf Stufe 1 setzen",
                     lambda: self.run_operation("Mitarbeiterlevel", tm.op_staff_min_level)).pack(
                         anchor="w", side="bottom", pady=(6, 0))
        self._action(card1, "Auf Stufe 10 setzen",
                     lambda: self.run_operation("Mitarbeiterlevel", tm.op_staff_max_level)).pack(anchor="w", side="bottom")

        card2 = option_card(1, "Option 2 – Mitarbeiter-Skills",
                            "Jeder Skill aller Mitarbeiter auf sein Maximum, z. B. Tempo 7/7, Treppen 4/4, "
                            "Trinkgeld 3/3, Getränke 5/5 bzw. 8/8 mit „Trägt 8 Getränke“.")
        self._action(card2, "Skills auf Maximum setzen",
                     lambda: self.run_operation("Mitarbeiter-Skills", tm.op_staff_max_skills)).pack(anchor="w", side="bottom")

        card3 = option_card(2, "Option 3 – Mitarbeitergehalt",
                            "Ein Gehalt pro Tag für alle Mitarbeiter einschließlich Wachen ({} – {}).".format(
                                tm.fmt_int(tm.SALARY_MIN), tm.fmt_int(tm.SALARY_MAX)))
        self._action(card3, "Gehalt speichern", self.save_salary).pack(anchor="w", side="bottom")
        vcmd = (self.register(lambda v: v == "" or (v.isdigit() and len(v) <= 7)), "%P")
        self.salary_var = tk.StringVar()
        self.salary_entry = ttk.Entry(card3, textvariable=self.salary_var, width=12, validate="key",
                                      validatecommand=vcmd, font=self._font(11))
        self.salary_entry.pack(anchor="w", side="bottom", pady=(0, 8))
        self.salary_entry.bind("<Return>", lambda e: self.save_salary())

        acc4 = Accordion(tab, "Option 4 – Fähigkeiten anpassen", "je Mitarbeiter festlegen", fill=True)
        acc4.pack(fill="both", expand=True)
        bar = ttk.Frame(acc4.body, style="Card.TFrame")
        bar.pack(fill="x", pady=(0, 8))
        controls = ttk.Frame(bar, style="Card.TFrame")
        controls.pack(fill="x")
        self._action(controls, "Fähigkeiten speichern", self.save_traits).pack(side="left")
        self._action(controls, "Alle auswählen", lambda: self.select_all_traits(True),
                     style="Ghost.TButton").pack(side="left", padx=(10, 0))
        self._action(controls, "Alle abwählen", lambda: self.select_all_traits(False),
                     style="Ghost.TButton").pack(side="left", padx=(10, 0))
        self._action(controls, "Liste neu laden", self.reload_traits,
                     style="Ghost.TButton").pack(side="left", padx=(10, 0))
        self.trait_note = ttk.Label(bar, style="Note.TLabel", wraplength=820)
        self.trait_note.pack(anchor="w", fill="x", pady=(6, 0))
        ttk.Label(acc4.body, style="CardMuted.TLabel", wraplength=820, justify="left",
                  text="Angeboten werden nur die Fähigkeiten, die das Spiel für den jeweiligen Mitarbeitertyp "
                       "vorsieht. Alle auswählen/abwählen gilt für sämtliche Mitarbeiter. "
                       "Übernommen wird die Auswahl mit „Fähigkeiten speichern“.").pack(anchor="w", pady=(0, 8))
        self.trait_scroll = ScrollFrame(acc4.body)
        self.trait_scroll.pack(fill="both", expand=True)

    def _build_barrel_tab(self):
        tab = self._tab("Getränkefässer")
        ttk.Label(tab, text="Option 1 – Auffüllen", style="CardTitle.TLabel").pack(anchor="w")
        ttk.Label(tab, text="Erhöht das Volumen aller Fässer auf {} und füllt sie gleichzeitig vollständig auf.".format(
            tm.fmt_int(tm.BARREL_VOLUME)), style="CardMuted.TLabel").pack(anchor="w", pady=(2, 8))
        self._action(tab, "Alle Fässer auf {} erweitern und auffüllen".format(tm.fmt_int(tm.BARREL_VOLUME)),
                     lambda: self.run_operation("Fässer auffüllen", tm.op_barrels_fill)).pack(anchor="w")
        ttk.Label(tab, text="Option 2 – Leeren", style="CardTitle.TLabel").pack(anchor="w", pady=(18, 0))
        ttk.Label(tab, text="Entnimmt aus jedem Fass die gewählte Menge (nicht unter 0). Das Fassvolumen bleibt erhalten.",
                  style="CardMuted.TLabel").pack(anchor="w", pady=(2, 8))
        row = ttk.Frame(tab, style="Card.TFrame")
        row.pack(anchor="w")
        for i, amount in enumerate(tm.DRAIN_OPTIONS, start=1):
            self._action(row, "Option {}: alle um {} leeren".format(i, tm.fmt_int(amount)),
                         lambda a=amount: self.run_operation("Fässer leeren", tm.op_barrels_drain, a),
                         style="Ghost.TButton").pack(side="left", padx=(0 if i == 1 else 10, 0))
        frame, self.barrel_tree = self._tree(tab, (("bar", "Theke", 90, "center"), ("drink", "Getränk", 200, "w"),
                                                   ("amount", "Füllstand", 140, "e"), ("capacity", "Volumen", 140, "e")))
        frame.pack(fill="both", expand=True, pady=(18, 0))

    def _build_crate_tab(self):
        tab = self._tab("Warenkisten")
        ttk.Label(tab, text="Option 1 – Warenkisten auffüllen", style="CardTitle.TLabel").pack(anchor="w")
        ttk.Label(tab, text="Setzt das Volumen aller Warenfächer jeder Kiste auf {} und füllt alle Waren vollständig auf.".format(
            tm.fmt_int(tm.CRATE_VOLUME)), style="CardMuted.TLabel").pack(anchor="w", pady=(2, 8))
        self._action(tab, "Alle Warenkisten auf {} erweitern und auffüllen".format(tm.fmt_int(tm.CRATE_VOLUME)),
                     lambda: self.run_operation("Warenkisten", tm.op_crates_fill)).pack(anchor="w")
        ttk.Label(tab, text="Option 2 – Warenkisten leeren", style="CardTitle.TLabel").pack(anchor="w", pady=(18, 0))
        ttk.Label(tab, text="Entnimmt aus jedem Warenfach bis zu {} Stück (nicht unter 0). "
                  "Das Volumen bleibt erhalten.".format(tm.fmt_int(tm.CRATE_DRAIN_AMOUNT)),
                  style="CardMuted.TLabel").pack(anchor="w", pady=(2, 8))
        self._action(tab, "Jedes Produkt um {} leeren".format(tm.fmt_int(tm.CRATE_DRAIN_AMOUNT)),
                     lambda: self.run_operation("Warenkisten leeren", tm.op_crates_drain),
                     style="Ghost.TButton").pack(anchor="w")
        frame, self.crate_tree = self._tree(tab, (("crate", "Kiste", 90, "center"), ("item", "Ware", 200, "w"),
                                                  ("amount", "Bestand", 140, "e"), ("max", "Volumen", 140, "e")))
        frame.pack(fill="both", expand=True, pady=(18, 0))

    def _build_food_tab(self):
        tab = self._tab("Speisen")
        ttk.Label(tab, text="Speisenfortschritt", style="CardTitle.TLabel").pack(anchor="w")
        ttk.Label(tab, text="Wählt für alle Speisen 1 bis {} Sterne. Der bisherige Fortschritt (XP) wird "
                  "auf 0 gesetzt.".format(tm.MAX_FOOD_LEVEL),
                  style="CardMuted.TLabel").pack(anchor="w", pady=(2, 8))
        row = ttk.Frame(tab, style="Card.TFrame")
        row.pack(anchor="w", pady=(0, 10))
        ttk.Label(row, text="Sternzahl:", style="Card.TLabel").pack(side="left", padx=(0, 10))
        self.food_level_var = tk.StringVar(value=str(tm.MAX_FOOD_LEVEL))
        self.food_level_combo = ttk.Combobox(
            row, textvariable=self.food_level_var,
            values=tuple(str(level) for level in range(tm.MIN_FOOD_LEVEL, tm.MAX_FOOD_LEVEL + 1)),
            state="disabled", width=5, justify="center")
        self.food_level_combo.pack(side="left")
        self._action(tab, "Alle Speisen auf gewählte Sternzahl setzen", self.save_food_level).pack(anchor="w")
        frame, self.food_tree = self._tree(tab, (("name", "Speise", 240, "w"), ("stars", "Sterne", 140, "center"),
                                                 ("xp", "Fortschritt", 120, "e")))
        frame.pack(fill="both", expand=True, pady=(18, 0))

    # -------------------------------------------------------------- Zustände
    def set_status(self, text, kind=""):
        style = {"ok": "StatusOk.TLabel", "warn": "StatusWarn.TLabel", "err": "StatusErr.TLabel"}.get(kind, "Status.TLabel")
        self.status_label.configure(text=text, style=style)

    def update_buttons(self):
        state = "normal" if (self.selected_path is not None and not self.busy) else "disabled"
        for button in self.action_buttons:
            button.configure(state=state)
        self.rescan_button.configure(state="disabled" if self.busy else "normal")
        self.food_level_combo.configure(state="readonly" if state == "normal" else "disabled")

    def set_busy(self, busy, text=""):
        self.busy = busy
        if busy:
            self.progress.pack(side="right", before=self.status_label)
            self.progress.start(12)
            self.set_status(text)
            self.configure(cursor="watch")
        else:
            self.progress.stop()
            self.progress.pack_forget()
            self.configure(cursor="")
        self.update_buttons()

    def run_task(self, busy_text, task, on_done):
        """Führt Dateizugriffe im Hintergrund aus, damit die Oberfläche reagiert."""
        if self.busy:
            return
        self.set_busy(True, busy_text)
        results = queue.Queue()

        def worker():
            try:
                results.put(("ok", task()))
            except tm.SaveGameError as exc:
                results.put(("error", str(exc)))
            except Exception:  # unerwarteter Fehler – vollständig melden
                results.put(("crash", traceback.format_exc()))

        threading.Thread(target=worker, daemon=True).start()
        self.after(POLL_INTERVAL_MS, self._poll_task, results, on_done)

    def _poll_task(self, results, on_done):
        try:
            kind, payload = results.get_nowait()
        except queue.Empty:
            self.after(POLL_INTERVAL_MS, self._poll_task, results, on_done)
            return
        self.set_busy(False)
        if kind == "ok":
            on_done(payload)
        elif kind == "error":
            self.set_status(payload.splitlines()[0], "err")
            messagebox.showerror("Fehler", payload, parent=self)
        else:
            self.set_status("Unerwarteter Fehler – Details im Dialog.", "err")
            messagebox.showerror("Unerwarteter Fehler", payload, parent=self)

    def _on_callback_error(self, exc, value, tb):
        details = "".join(traceback.format_exception(exc, value, tb))
        self.set_status("Unerwarteter Fehler – Details im Dialog.", "err")
        messagebox.showerror("Unerwarteter Fehler", details, parent=self)

    # ------------------------------------------------------- Savegame-Liste
    def rescan(self, initial=False, silent=False):
        self.saves = tm.find_savegames(self.folder)
        self.dir_signature = tm.json_file_signature(self.folder)
        self.path_label.configure(text="Verzeichnis: {}".format(self.folder))
        count = len(self.saves)
        self.count_label.configure(text="{} gefunden".format(count))

        previous = self.selected_path
        self.save_tree.delete(*self.save_tree.get_children())
        for path in self.saves:
            try:
                modified = time.strftime("%d.%m.%Y %H:%M", time.localtime(path.stat().st_mtime))
            except OSError:
                modified = "?"
            self.save_tree.insert("", "end", iid=str(path), values=(path.name, modified))

        if previous is not None and previous in self.saves:
            self.save_tree.selection_set(str(previous))
            self.save_tree.see(str(previous))
        elif previous is not None:
            self.clear_selection()
            self.set_status("Das gewählte Savegame „{}“ ist nicht mehr vorhanden.".format(previous.name), "warn")
            return

        if silent:
            self.set_status("Savegame-Verzeichnis aktualisiert: {} Savegame(s) gefunden.".format(count))
        elif count == 0:
            self.set_status("Keine Savegames gefunden in: {}".format(self.folder), "warn")
        elif previous is None:
            self.set_status("{} Savegame(s) gefunden – bitte das zu bearbeitende Savegame auswählen.".format(count))
        elif not initial:
            self.set_status("{} Savegame(s) gefunden.".format(count))

    def clear_selection(self):
        self.selected_path = None
        self.view_state = None
        self.trait_dirty = False
        self.clear_other_traits = False
        self.apply_view(None)
        self.update_buttons()

    def on_save_selected(self, _event=None):
        selection = self.save_tree.selection()
        if not selection:
            return
        path = Path(selection[0])
        if path == self.selected_path:
            return
        if self.busy:
            if self.selected_path is not None:
                self.save_tree.selection_set(str(self.selected_path))
            else:
                self.save_tree.selection_remove(*selection)
            return
        if self.trait_dirty and not messagebox.askyesno(
                "Ungespeicherte Änderungen",
                "Die Fähigkeiten-Änderungen wurden noch nicht gespeichert.\nTrotzdem anderes Savegame laden?",
                parent=self):
            self.save_tree.selection_set(str(self.selected_path))
            return
        self.selected_path = path
        self.trait_dirty = False
        self.load_selected("Savegame „{}“ geladen.".format(path.name))

    def load_selected(self, done_text, kind="ok"):
        path = self.selected_path
        if path is None:
            return

        def task():
            return tm.build_view(tm.load_document(path))

        def done(view):
            if path != self.selected_path:
                return
            self.apply_view(view)
            self.set_status(done_text, kind)

        self.run_task("Lade „{}“ …".format(path.name), task, done)

    # ------------------------------------------------------------ Ansichten
    def apply_view(self, view, rebuild_traits=None):
        if view is None:
            for label in self.summary_labels.values():
                label.configure(text="–")
            self.money_label.configure(text="–")
            for tree in (self.barrel_tree, self.crate_tree, self.food_tree):
                tree.delete(*tree.get_children())
            self.build_trait_grid([])
            self.trait_note.configure(text="")
            return

        self.view_state = view["state"]
        summary = view["summary"]
        foods_text = "{}/{}".format(summary["foods_max"], summary["foods_total"])
        values = {
            "tavern": summary["tavern"] or "–",
            "money": tm.fmt_int(summary["money"]),
            "staff": str(summary["staff"]),
            "guards": str(summary["guards"]),
            "barrels": str(summary["barrels"]),
            "crates": str(summary["crates"]),
            "foods": foods_text,
            "version": str(summary["version"]),
            "loaded": time.strftime("%H:%M:%S"),
        }
        for key, text in values.items():
            self.summary_labels[key].configure(text=text)
        self.money_label.configure(text=tm.fmt_int(summary["money"]))

        self.barrel_tree.delete(*self.barrel_tree.get_children())
        for row in view["barrels"]:
            self.barrel_tree.insert("", "end", values=(row["bar"], row["drink"], tm.fmt_int(row["amount"]),
                                                       tm.fmt_int(row["capacity"])))
        self.crate_tree.delete(*self.crate_tree.get_children())
        for row in view["crates"]:
            self.crate_tree.insert("", "end", values=(row["crate"], row["item"], tm.fmt_int(row["amount"]),
                                                      tm.fmt_int(row["max"])))
        self.food_tree.delete(*self.food_tree.get_children())
        for row in view["foods"]:
            level = max(0, min(row["level"], tm.MAX_FOOD_LEVEL))
            stars = "★" * level + "☆" * (tm.MAX_FOOD_LEVEL - level)
            progress = "Maximum" if row["level"] >= tm.MAX_FOOD_LEVEL else "{} XP".format(row["xp"])
            self.food_tree.insert("", "end", values=(row["name"], stars, progress))

        if rebuild_traits is None:
            rebuild_traits = not self.trait_dirty
        if rebuild_traits:
            self.trait_dirty = False
            self.build_trait_grid(view["staff"])
            self.trait_note.configure(text="")
        else:
            self.trait_note.configure(
                text="Spielstand wurde neu geladen – ungespeicherte Auswahl bleibt erhalten und "
                     "wird beim Speichern mit dem aktuellen Stand abgeglichen.")

    def build_trait_grid(self, rows):
        inner = self.trait_scroll.inner
        for child in inner.winfo_children():
            child.destroy()
        self.trait_rows = []
        self.clear_other_traits = False
        if not rows:
            ttk.Label(inner, text="Keine Mitarbeiter vorhanden." if self.selected_path else
                      "Bitte zuerst ein Savegame auswählen.", style="CardMuted.TLabel").pack(anchor="w", padx=4, pady=4)
            return
        groups = []
        for row in rows:
            if not groups or groups[-1][0] != row["type"]:
                groups.append((row["type"], []))
            groups[-1][1].append(row)

        for index, (type_id, members) in enumerate(groups):
            valid = tm.TRAITS_BY_TYPE.get(type_id, ())
            block = ttk.Frame(inner, style="Card.TFrame")
            block.pack(fill="x", anchor="w", pady=(0 if index == 0 else 14, 0), padx=4)
            block.columnconfigure(0, minsize=150)
            block.columnconfigure(1, minsize=50)
            block.columnconfigure(2, minsize=64)
            for j in range(len(valid)):
                block.columnconfigure(3 + j, minsize=94)
            ttk.Label(block, text="{} ({})".format(tm.staff_type_name(type_id), len(members)),
                      style="Group.TLabel").grid(row=0, column=0, columnspan=3 + max(len(valid), 1),
                                                 sticky="w", pady=(0, 6))
            for col, text in enumerate(("Name", "Stufe", "Skills")):
                ttk.Label(block, text=text, style="ColHead.TLabel").grid(row=1, column=col, sticky="sw", pady=(0, 4))
            for j, trait in enumerate(valid):
                ttk.Label(block, text=tm.trait_name(trait), style="ColHead.TLabel", wraplength=86,
                          justify="center", anchor="center").grid(row=1, column=3 + j, sticky="s", padx=3, pady=(0, 4))
            if not valid:
                ttk.Label(block, text="Für diesen Typ sieht das Spiel keine Fähigkeiten vor.",
                          style="CardMuted.TLabel").grid(row=1, column=3, sticky="w")
            for r, member in enumerate(members, start=2):
                ttk.Label(block, text=member["name"], style="Name.TLabel").grid(row=r, column=0, sticky="w", pady=2)
                ttk.Label(block, text=str(member["level"]), style="Card.TLabel").grid(row=r, column=1, sticky="w")
                ttk.Label(block, text=member["skills"], style="Card.TLabel").grid(row=r, column=2, sticky="w")
                variables = {}
                for j, trait in enumerate(valid):
                    var = tk.BooleanVar(value=trait in member["traits"])
                    ttk.Checkbutton(block, variable=var, command=self.on_trait_toggle).grid(row=r, column=3 + j)
                    variables[trait] = var
                if member["other"]:
                    ttk.Label(block, text="weitere: " + ", ".join(tm.trait_name(t) for t in member["other"]),
                              style="CardMuted.TLabel").grid(row=r, column=3 + len(valid), sticky="w", padx=(8, 0))
                self.trait_rows.append((member, variables))
        self.trait_scroll.scroll_top()

    def on_trait_toggle(self):
        self.trait_dirty = True
        self.trait_note.configure(text="Ungespeicherte Änderungen – zum Übernehmen „Fähigkeiten speichern“ klicken.")

    def select_all_traits(self, selected):
        if self.selected_path is None or self.busy or not self.trait_rows:
            return
        for _member, variables in self.trait_rows:
            for var in variables.values():
                var.set(selected)
        self.clear_other_traits = not selected
        self.on_trait_toggle()
        if not selected:
            self.trait_note.configure(text="Alle Fähigkeiten abgewählt – beim Speichern werden auch "
                                           "vorhandene, nicht auswählbare Altfähigkeiten entfernt.")

    # ------------------------------------------------------------ Aktionen
    def run_operation(self, label, operation, *args, rebuild_traits=None):
        path = self.selected_path
        if path is None:
            return

        def task():
            message, doc = tm.apply_operation(path, operation, *args)
            return message, tm.build_view(doc)

        def done(result):
            message, view = result
            if path == self.selected_path:
                self.apply_view(view, rebuild_traits=rebuild_traits)
            self.set_status("{}: {}".format(label, message.splitlines()[0]), "ok")
            if len(message.splitlines()) > 1:
                messagebox.showinfo(label, message, parent=self)

        self.run_task("{} wird ausgeführt …".format(label), task, done)

    def save_salary(self):
        if self.selected_path is None or self.busy:
            return
        try:
            salary = tm.parse_salary(self.salary_var.get())
        except tm.SaveGameError as exc:
            self.set_status(str(exc), "err")
            self.salary_entry.focus_set()
            return
        self.run_operation("Mitarbeitergehalt", tm.op_staff_salary, salary)

    def save_food_level(self):
        if self.selected_path is None or self.busy:
            return
        try:
            stars = int(self.food_level_var.get())
        except (TypeError, ValueError):
            stars = None
        if stars is None or not tm.MIN_FOOD_LEVEL <= stars <= tm.MAX_FOOD_LEVEL:
            self.set_status("Bitte eine Sternzahl zwischen 1 und 5 auswählen.", "err")
            return
        self.run_operation("Speisen", tm.op_foods_set_level, stars)

    def save_traits(self):
        if self.selected_path is None or self.busy:
            return
        selections = []
        for member, variables in self.trait_rows:
            chosen = {trait for trait, var in variables.items() if var.get()}
            selections.append((member["id"], member["type"], member["name"], chosen))
        if not selections:
            self.set_status("Keine Mitarbeiter zum Speichern vorhanden.", "warn")
            return
        self.run_operation("Fähigkeiten", tm.op_staff_traits, selections, self.clear_other_traits,
                           rebuild_traits=True)

    def reload_traits(self):
        if self.selected_path is None or self.busy:
            return
        if self.trait_dirty and not messagebox.askyesno(
                "Ungespeicherte Änderungen", "Ungespeicherte Fähigkeiten-Änderungen verwerfen und neu laden?",
                parent=self):
            return
        self.trait_dirty = False
        self.load_selected("Savegame neu geladen.")

    # ---------------------------------------------------- Automatische Prüfung
    def _watch(self):
        try:
            if not self.busy:
                signature = tm.json_file_signature(self.folder)
                if signature != self.dir_signature:
                    self.rescan(silent=True)
                elif self.selected_path is not None and self.view_state is not None:
                    state = tm.file_state(self.selected_path)
                    if state is not None and state != self.view_state:
                        self.load_selected("Savegame wurde extern geändert und automatisch neu geladen.", "warn")
        finally:
            self.after(WATCH_INTERVAL_MS, self._watch)


def enable_windows_dpi_awareness():
    if sys.platform != "win32":
        return
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass


def main():
    enable_windows_dpi_awareness()
    app = App()
    app.mainloop()


if __name__ == "__main__":
    main()
