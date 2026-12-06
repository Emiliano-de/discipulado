import os
import sqlite3
from werkzeug.security import generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_DB = "/tmp/discipulado.db" if os.path.isdir("/tmp") else os.path.join(BASE_DIR, "discipulado.db")
DB_NAME = os.environ.get("DB_PATH", DEFAULT_DB)


def get_connection():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS usuarios (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            senha_hash TEXT NOT NULL,
            perfil TEXT NOT NULL DEFAULT 'discipulo'
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS trilhas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            titulo TEXT NOT NULL,
            descricao TEXT,
            criado_por INTEGER
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS oracoes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            usuario_id INTEGER,
            pedido TEXT NOT NULL,
            criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Cria utilizador administrador inicial se ainda não existir
    admin_email = "admin@discipulado.local"
    existente = cur.execute("SELECT id FROM usuarios WHERE email = ?", (admin_email,)).fetchone()
    if not existente:
        cur.execute(
            "INSERT INTO usuarios (nome, email, senha_hash, perfil) VALUES (?, ?, ?, ?)",
            (
                "Administrador",
                admin_email,
                generate_password_hash("Admin123!"),
                "admin",
            ),
        )

    conn.commit()
    conn.close()
