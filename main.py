#!/usr/bin/env python3
"""
Suivi gaz — point d'entrée UI CustomTkinter (V6, legacy).

Lancement Windows :
    pip install -r requirements.txt
    python main.py
"""
from __future__ import annotations

import sys
import tkinter as tk
from pathlib import Path
from tkinter import messagebox

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def ensure_db():
    from db import Database

    database = Database()
    if not database.exists():
        # Demander init (si display dispo) sinon auto-init
        try:
            root = tk.Tk()
            root.withdraw()
            ok = messagebox.askyesno(
                "Base absente",
                f"La base {database.path.name} est absente.\n"
                "Initialiser avec le seed de démo (référentiel fluides, sans bouteilles) ?",
            )
            root.destroy()
        except Exception:
            ok = True
        if not ok:
            sys.exit(0)
        database.init_if_missing()
    return database


def main():
    database = ensure_db()
    try:
        import customtkinter  # noqa: F401
    except ImportError:
        print(
            "customtkinter manquant. Installez les dépendances :\n"
            "  pip install -r requirements.txt",
            file=sys.stderr,
        )
        sys.exit(1)

    from app.main_window import MainWindow

    app = MainWindow(database)
    app.mainloop()


if __name__ == "__main__":
    main()
