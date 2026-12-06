import os
import sqlite3
from werkzeug.security import generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_NAME = os.path.join(BASE_DIR, "discipulado.db")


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
            codigo TEXT NOT NULL,
            titulo TEXT NOT NULL,
            descricao TEXT NOT NULL,
            progresso INTEGER NOT NULL DEFAULT 0
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS diario (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            usuario_id INTEGER NOT NULL,
            texto TEXT NOT NULL,
            criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (usuario_id) REFERENCES usuarios (id)
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS pedidos_oracao (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            usuario_id INTEGER NOT NULL,
            pedido TEXT NOT NULL,
            criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (usuario_id) REFERENCES usuarios (id)
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS oracoes_admin (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            titulo TEXT NOT NULL,
            texto TEXT NOT NULL,
            criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS artigos_ajuda (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            categoria TEXT NOT NULL,
            slug TEXT UNIQUE NOT NULL,
            titulo TEXT NOT NULL,
            conteudo TEXT NOT NULL
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS proposito_itens (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            periodo TEXT NOT NULL DEFAULT 'Semanal',
            titulo TEXT NOT NULL,
            descricao TEXT NOT NULL
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS mensagens_anonimas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            remetente TEXT NOT NULL,
            mensagem TEXT NOT NULL,
            criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS recursos_fe (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tipo TEXT NOT NULL,
            titulo TEXT NOT NULL,
            descricao TEXT NOT NULL,
            url TEXT NOT NULL,
            criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS acompanhamento_pastoral (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            usuario_id INTEGER,
            progressao TEXT NOT NULL DEFAULT 'Crescimento e Comunidade',
            observacao TEXT NOT NULL,
            criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS palavra_semana (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            titulo TEXT NOT NULL,
            mensagem TEXT NOT NULL,
            atualizado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS checkins_espirituais (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            usuario_id INTEGER NOT NULL,
            estado TEXT NOT NULL,
            nota TEXT NOT NULL,
            criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (usuario_id) REFERENCES usuarios (id)
        )
    """)

    cur.execute("SELECT id FROM usuarios WHERE email = ?", ("joao@discipulado.local",))
    if not cur.fetchone():
        cur.execute(
            "INSERT INTO usuarios (nome, email, senha_hash, perfil) VALUES (?, ?, ?, ?)",
            ("João S.", "joao@discipulado.local", generate_password_hash("123456"), "discipulo"),
        )

    cur.execute("SELECT id FROM usuarios WHERE email = ?", ("admin@discipulado.local",))
    if not cur.fetchone():
        cur.execute(
            "INSERT INTO usuarios (nome, email, senha_hash, perfil) VALUES (?, ?, ?, ?)",
            ("Pastor Responsável", "admin@discipulado.local", generate_password_hash("123456"), "admin"),
        )

    cur.execute("SELECT COUNT(*) AS total FROM trilhas")
    if cur.fetchone()["total"] == 0:
        trilhas_iniciais = [
            ("T1", "BÁSICOS DA FÉ (T1)", "Fundamentos e práticas", 29),
            ("T2", "CRESCIMENTO ESPIRITUAL (T2)", "Presença e espiritualidade", 38),
            ("T3", "VIDA EM COMUNIDADE (T3)", "Comunhão e mentoria", 38),
        ]
        cur.executemany(
            "INSERT INTO trilhas (codigo, titulo, descricao, progresso) VALUES (?, ?, ?, ?)",
            trilhas_iniciais,
        )

    cur.execute("SELECT COUNT(*) AS total FROM artigos_ajuda")
    if cur.fetchone()["total"] == 0:
        artigos = [
            ("lutas", "imoralidade-sexual", "Como vencer a imoralidade sexual",
             "Guardar o coração e os olhos, evitar ambientes de risco, buscar prestação de contas pastoral e cultivar uma vida diária de oração."),
            ("lutas", "batalhas-espirituais", "Batalhas espirituais",
             "Firmar-se na verdade, na fé e na oração constante, resistindo ao desânimo com apoio espiritual e leitura bíblica."),
            ("lutas", "libertacao", "Libertação",
             "Buscar transformação genuína, abandonar práticas antigas, confessar com sinceridade e caminhar acompanhado pela comunidade de fé."),
            ("lutas", "cura", "Cura",
             "Apresentar as feridas interiores e físicas em oração, praticar o perdão e confiar no cuidado restaurador de Deus."),
            ("direcao", "como-caminhar", "Como caminhar",
             "Manter constância na leitura da Palavra, na oração diária, na comunhão com irmãos e na prática do amor."),
            ("direcao", "qual-igreja-buscar", "Qual igreja buscar",
             "Procurar uma igreja local onde haja ensino fiel, acolhimento genuíno, cuidado pastoral e espaço para discipulado."),
            ("explicacao", "como-meditar", "Como meditar",
             "Separar alguns minutos calmos, ler um trecho com atenção, refletir sobre o ensino central e aplicar um passo prático no dia."),
            ("explicacao", "como-orar", "Como orar",
             "Conversar com Deus com honestidade e simplicidade: agradecer, pedir perdão, apresentar necessidades e interceder pelos outros."),
            ("explicacao", "o-que-fazer", "O que fazer",
             "Avançar um passo de cada vez: acompanhar as trilhas e pregações, escrever no diário e partilhar dúvidas com o pastor."),
        ]
        cur.executemany(
            "INSERT INTO artigos_ajuda (categoria, slug, titulo, conteudo) VALUES (?, ?, ?, ?)",
            artigos,
        )

    cur.execute("SELECT COUNT(*) AS total FROM proposito_itens")
    if cur.fetchone()["total"] == 0:
        propositos = [
            ("Semanal", "Conhecer e Amar a Deus", "Crescer na intimidade com Deus por meio da Palavra, da oração e da obediência diária."),
            ("Semanal", "Viver em Comunhão", "Caminhar junto com outros discípulos e receber orientação pastoral sem isolamento."),
            ("Mensal", "Servir com Propósito", "Colocar os dons e a vida à disposição do próximo com amor, humildade e constância."),
        ]
        cur.executemany(
            "INSERT INTO proposito_itens (periodo, titulo, descricao) VALUES (?, ?, ?)",
            propositos,
        )

    cur.execute("SELECT COUNT(*) AS total FROM oracoes_admin")
    if cur.fetchone()["total"] == 0:
        cur.execute(
            "INSERT INTO oracoes_admin (titulo, texto) VALUES (?, ?)",
            ("Oração por Sabedoria e Firmeza", "Senhor, concede discernimento, paz interior e firmeza na fé para cada passo desta caminhada."),
        )

    cur.execute("SELECT COUNT(*) AS total FROM palavra_semana")
    if cur.fetchone()["total"] == 0:
        cur.execute(
            "INSERT INTO palavra_semana (titulo, mensagem) VALUES (?, ?)",
            ("Foco da Semana: Constância", "Faz o teu check-in diário ou a cada 2 dias, medita na Palavra e partilha com o pastor o que precisares."),
        )

    cur.execute("SELECT COUNT(*) AS total FROM recursos_fe")
    if cur.fetchone()["total"] == 0:
        cur.execute(
            "INSERT INTO recursos_fe (tipo, titulo, descricao, url) VALUES (?, ?, ?, ?)",
            ("audio", "Pregação e Devocional — Caminhando na Luz", "Mensagem em áudio para fortalecer a confiança e a direção diária.", "https://www.soundhelix.com/examples/mp3/SoundHelix-Song-1.mp3"),
        )

    conn.commit()
    conn.close()


if __name__ == "__main__":
    init_db()
    print("Base de dados inicializada com sucesso em:", DB_NAME)