import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent / "adega.db"

def get_conn():
    return sqlite3.connect(DB_PATH)

def init_db():
    with get_conn() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS leituras (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                criado_em DATETIME DEFAULT CURRENT_TIMESTAMP,
                temperatura REAL NOT NULL,
                umidade REAL NOT NULL
            )
        """)
        conn.commit()

def inserir_leitura(temperatura, umidade):
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO leituras (temperatura, umidade) VALUES (?, ?)",
            (temperatura, umidade)
        )
        conn.commit()

def ultima_leitura():
    with get_conn() as conn:
        conn.row_factory = sqlite3.Row
        return conn.execute("""
            SELECT * FROM leituras
            ORDER BY criado_em DESC
            LIMIT 1
        """).fetchone()

def buscar_leituras(inicio=None, fim=None):
    query = "SELECT * FROM leituras WHERE 1=1"
    params = []

    if inicio:
        query += " AND criado_em >= ?"
        params.append(inicio)

    if fim:
        query += " AND criado_em <= ?"
        params.append(fim)

    query += " ORDER BY criado_em ASC"

    with get_conn() as conn:
        conn.row_factory = sqlite3.Row
        return conn.execute(query, params).fetchall()

def resetar_historico():
    with get_conn() as conn:
        conn.execute("DELETE FROM leituras")
        conn.commit()
