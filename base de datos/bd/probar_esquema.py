import sqlite3
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
BD = RAIZ / "datos" / "stock.db"
ESQUEMA = RAIZ / "bd" / "esquema.sql"

BD.parent.mkdir(exist_ok=True)
BD.unlink(missing_ok=True)

with sqlite3.connect(BD) as con:
    con.execute("PRAGMA foreign_keys = ON")
    con.executescript(ESQUEMA.read_text(encoding="utf-8"))
    con.executescript((RAIZ / "bd" / "datos_ejemplo.sql").read_text(encoding="utf-8"))
    tablas = con.execute(
        "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
    ).fetchall()

print(f"{len(tablas)} tablas creadas:")
for (nombre,) in tablas:
    print(" -", nombre)