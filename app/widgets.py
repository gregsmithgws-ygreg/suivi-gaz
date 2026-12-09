"""Widgets / helpers UI communs."""
from __future__ import annotations

import tkinter as tk
from tkinter import messagebox
from typing import Callable, Optional

import customtkinter as ctk


def ask_string(parent, title: str, prompt: str, show: Optional[str] = None) -> Optional[str]:
    """Dialogue simple retour texte ou None."""
    result: dict = {"value": None}

    win = ctk.CTkToplevel(parent)
    win.title(title)
    win.geometry("420x180")
    win.transient(parent)
    win.grab_set()
    win.focus_force()

    ctk.CTkLabel(win, text=prompt, wraplength=380).pack(padx=16, pady=(16, 8), anchor="w")
    entry = ctk.CTkEntry(win, width=360, show=show or "")
    entry.pack(padx=16, pady=4)
    entry.focus_set()

    def ok():
        result["value"] = entry.get()
        win.destroy()

    def cancel():
        result["value"] = None
        win.destroy()

    btns = ctk.CTkFrame(win, fg_color="transparent")
    btns.pack(pady=12)
    ctk.CTkButton(btns, text="OK", width=100, command=ok).pack(side="left", padx=6)
    ctk.CTkButton(btns, text="Annuler", width=100, fg_color="gray", command=cancel).pack(
        side="left", padx=6
    )
    win.bind("<Return>", lambda e: ok())
    win.bind("<Escape>", lambda e: cancel())
    parent.wait_window(win)
    return result["value"]


def show_error(parent, msg: str, title: str = "Erreur") -> None:
    messagebox.showerror(title, msg, parent=parent)


def show_info(parent, msg: str, title: str = "Information") -> None:
    messagebox.showinfo(title, msg, parent=parent)


def show_warning(parent, msg: str, title: str = "Attention") -> None:
    messagebox.showwarning(title, msg, parent=parent)


def confirm(parent, msg: str, title: str = "Confirmer") -> bool:
    return messagebox.askyesno(title, msg, parent=parent)


class ScrollableForm(ctk.CTkScrollableFrame):
    """Frame scrollable pour formulaires longs."""

    pass


def labeled_entry(parent, label: str, **entry_kw) -> tuple[ctk.CTkLabel, ctk.CTkEntry]:
    row = ctk.CTkFrame(parent, fg_color="transparent")
    row.pack(fill="x", pady=4)
    lab = ctk.CTkLabel(row, text=label, width=140, anchor="w")
    lab.pack(side="left")
    ent = ctk.CTkEntry(row, **entry_kw)
    ent.pack(side="left", fill="x", expand=True)
    return lab, ent


class BottlePastille(ctk.CTkFrame):
    """Pastille en forme de bouteille : fluide + kg visibles ; n°/SN au survol."""

    def __init__(
        self,
        master,
        fluide: str,
        masse_kg: float,
        numero: str,
        color: str = "#1f6aa5",
        on_hover: Optional[Callable] = None,
        on_leave: Optional[Callable] = None,
        **kwargs,
    ):
        super().__init__(master, width=100, height=130, fg_color="transparent", **kwargs)
        self.pack_propagate(False)
        self.fluide = fluide
        self.masse_kg = masse_kg
        self.numero = numero
        self.color = color
        self.on_hover = on_hover
        self.on_leave = on_leave

        self.canvas = tk.Canvas(
            self, width=100, height=130, highlightthickness=0, bg=self._bg()
        )
        self.canvas.pack(fill="both", expand=True)
        self._draw()
        for seq in ("<Enter>", "<Motion>"):
            self.canvas.bind(seq, self._on_enter)
        self.canvas.bind("<Leave>", self._on_leave)
        # Recolor if theme changes roughly
        self.bind("<Configure>", lambda e: None)

    def _bg(self) -> str:
        try:
            # Approximate CTk dark/light
            mode = ctk.get_appearance_mode()
            return "#2b2b2b" if mode == "Dark" else "#f0f0f0"
        except Exception:
            return "#2b2b2b"

    def _draw(self):
        c = self.canvas
        c.delete("all")
        c.configure(bg=self._bg())
        # Silhouette bouteille (corps + col + bouchon)
        # Bouchon
        c.create_rectangle(42, 8, 58, 18, fill="#444", outline="#222")
        # Col
        c.create_rectangle(38, 18, 62, 36, fill=self.color, outline="#222")
        # Épaules
        c.create_oval(22, 30, 78, 55, fill=self.color, outline="#222")
        # Corps
        c.create_rectangle(26, 42, 74, 110, fill=self.color, outline="#222")
        # Fond arrondi
        c.create_oval(26, 98, 74, 122, fill=self.color, outline="#222")
        # Texte fluide + kg (contraste)
        c.create_text(
            50, 70, text=self.fluide, fill="white", font=("Segoe UI", 9, "bold")
        )
        c.create_text(
            50,
            88,
            text=f"{self.masse_kg:g} kg",
            fill="white",
            font=("Segoe UI", 9),
        )

    def _on_enter(self, _event=None):
        if self.on_hover:
            self.on_hover(self.canvas, f"N° / SN : {self.numero}")

    def _on_leave(self, _event=None):
        if self.on_leave:
            self.on_leave()
