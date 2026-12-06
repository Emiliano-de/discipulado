import os
from datetime import datetime, timedelta
from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from db import get_connection, init_db, BASE_DIR

app = Flask(__name__)
app.secret_key = "chave-secreta-discipulado-caminho-da-fe"

UPLOAD_FOLDER = os.path.join(BASE_DIR, "static", "uploads")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["MAX_CONTENT_LENGTH"] = 200 * 1024 * 1024

EXTENSOES_VIDEO = {"mp4", "webm", "ogg", "mov"}
EXTENSOES_AUDIO = {"mp3", "wav", "ogg", "m4a"}
EXTENSOES_IMAGEM = {"png", "jpg", "jpeg", "webp", "gif"}


def extensao_permitida(filename, tipo):
    if "." not in filename:
        return False
    ext = filename.rsplit(".", 1)[1].lower()
    if tipo in ("video", "pregacao"):
        return ext in (EXTENSOES_VIDEO | EXTENSOES_AUDIO)
    if tipo == "audio":
        return ext in EXTENSOES_AUDIO
    if tipo == "imagem":
        return ext in EXTENSOES_IMAGEM
    return False


def get_usuario_atual():
    uid = session.get("usuario_id")
    if not uid:
        return None
    conn = get_connection()
    user = conn.execute("SELECT * FROM usuarios WHERE id = ?", (uid,)).fetchone()
    conn.close()
    if not user:
        session.pop("usuario_id", None)
        return None
    return user


def iniciais_nome(nome):
    partes = [p[0].upper() for p in nome.split() if p]
    return "".join(partes[:2]) if partes else "JS"


def normalizar_url_video(url):
    url = url.strip()
    if "watch?v=" in url:
        video_id = url.split("watch?v=")[-1].split("&")[0]
        return f"https://www.youtube.com/embed/{video_id}"
    if "youtu.be/" in url:
        video_id = url.split("youtu.be/")[-1].split("?")[0]
        return f"https://www.youtube.com/embed/{video_id}"
    return url


def resolver_origem_recurso(url):
    if url.startswith("local:"):
        nome_ficheiro = url.replace("local:", "", 1)
        return url_for("static", filename=f"uploads/{nome_ficheiro}")
    return url


def verificar_aviso_checkin(ultimo_checkin_row):
    if not ultimo_checkin_row or not ultimo_checkin_row["criado_em"]:
        return True
    try:
        data_registo = datetime.strptime(str(ultimo_checkin_row["criado_em"])[:19], "%Y-%m-%d %H:%M:%S")
        return datetime.now() - data_registo >= timedelta(days=2)
    except ValueError:
        return False


def construir_notificacoes(conn, user):
    notificacoes = []

    if user["perfil"] == "discipulo":
        ultimo_checkin = conn.execute(
            "SELECT * FROM checkins_espirituais WHERE usuario_id = ? ORDER BY id DESC LIMIT 1",
            (user["id"],),
        ).fetchone()
        if verificar_aviso_checkin(ultimo_checkin):
            notificacoes.append({
                "tipo": "alerta",
                "titulo": "Check-in pendente (2 dias ou mais)",
                "texto": "Partilha como estás hoje para manter o teu acompanhamento espiritual atualizado.",
                "link": url_for("painel"),
            })

        total_recursos = conn.execute("SELECT COUNT(*) AS total FROM recursos_fe").fetchone()["total"]
        if total_recursos > 0:
            ultimo_recurso = conn.execute("SELECT titulo, tipo FROM recursos_fe ORDER BY id DESC LIMIT 1").fetchone()
            notificacoes.append({
                "tipo": "info",
                "titulo": f"Conteúdo pastoral disponível ({ultimo_recurso['tipo']})",
                "texto": f"Acede a '{ultimo_recurso['titulo']}' para ouvir, ver ou meditar.",
                "link": url_for("trilhas"),
            })

        respostas_pastor = conn.execute(
            "SELECT mensagem FROM mensagens_anonimas WHERE remetente LIKE 'Pastor%' ORDER BY id DESC LIMIT 1"
        ).fetchone()
        if respostas_pastor:
            notificacoes.append({
                "tipo": "sucesso",
                "titulo": "Resposta na conversa anónima",
                "texto": respostas_pastor["mensagem"],
                "link": url_for("ajuda", chat="1"),
            })
    else:
        msgs_anonimas = conn.execute(
            "SELECT mensagem FROM mensagens_anonimas WHERE remetente = 'Anónimo' ORDER BY id DESC LIMIT 1"
        ).fetchone()
        if msgs_anonimas:
            notificacoes.append({
                "tipo": "alerta",
                "titulo": "Nova mensagem anónima de membro",
                "texto": msgs_anonimas["mensagem"],
                "link": url_for("admin"),
            })

        ultimos_checkins = conn.execute("""
            SELECT c.estado, u.nome
            FROM checkins_espirituais c
            JOIN usuarios u ON c.usuario_id = u.id
            ORDER BY c.id DESC LIMIT 1
        """).fetchone()
        if ultimos_checkins:
            notificacoes.append({
                "tipo": "info",
                "titulo": f"Check-in recente de {ultimos_checkins['nome']}",
                "texto": f"Estado partilhado: {ultimos_checkins['estado']}.",
                "link": url_for("admin"),
            })

        total_membros = conn.execute(
            "SELECT COUNT(*) AS total FROM usuarios WHERE perfil = 'discipulo'"
        ).fetchone()["total"]
        notificacoes.append({
            "tipo": "sucesso",
            "titulo": "Visão pastoral ativa",
            "texto": f"{total_membros} membro(s) registado(s) no acompanhamento.",
            "link": url_for("admin"),
        })

    return notificacoes


app.jinja_env.globals["resolver_origem_recurso"] = resolver_origem_recurso


@app.route("/")
def entrada():
    return render_template("entrada.html")


@app.route("/login", methods=["POST"])
def login():
    email = request.form.get("email", "").strip().lower()
    senha = request.form.get("senha", "")

    conn = get_connection()
    user = conn.execute("SELECT * FROM usuarios WHERE email = ?", (email,)).fetchone()
    conn.close()

    if user and check_password_hash(user["senha_hash"], senha):
        session.clear()
        session["usuario_id"] = user["id"]
        flash(f"Bem-vindo(a), {user['nome']}. Acesso iniciado com sucesso.", "sucesso")
        if user["perfil"] == "admin":
            return redirect(url_for("admin"))
        return redirect(url_for("painel"))

    flash("E-mail ou senha inválidos.", "erro")
    return redirect(url_for("entrada"))


@app.route("/registar", methods=["POST"])
def registar():
    nome = request.form.get("nome", "").strip()
    email = request.form.get("email", "").strip().lower()
    senha = request.form.get("senha", "")
    confirmar = request.form.get("confirmar_senha", "")

    if not nome or not email or len(senha) < 6 or senha != confirmar:
        flash("Preenche todos os campos corretamente (senha mínima de 6 caracteres).", "erro")
        return redirect(url_for("entrada"))

    conn = get_connection()
    existente = conn.execute("SELECT id FROM usuarios WHERE email = ?", (email,)).fetchone()
    if existente:
        conn.close()
        flash("Este e-mail já está registado.", "erro")
        return redirect(url_for("entrada"))

    cur = conn.cursor()
    cur.execute(
        "INSERT INTO usuarios (nome, email, senha_hash, perfil) VALUES (?, ?, ?, ?)",
        (nome, email, generate_password_hash(senha), "discipulo"),
    )
    conn.commit()
    session.clear()
    session["usuario_id"] = cur.lastrowid
    conn.close()
    flash(f"Conta criada com sucesso. Bem-vindo(a), {nome}.", "sucesso")
    return redirect(url_for("painel"))


@app.route("/sair")
def sair():
    session.clear()
    return redirect(url_for("entrada"))


@app.route("/painel")
def painel():
    user = get_usuario_atual()
    if not user:
        return redirect(url_for("entrada"))

    conn = get_connection()
    trilhas = conn.execute("SELECT * FROM trilhas ORDER BY id ASC").fetchall()
    ultima_nota = conn.execute(
        "SELECT * FROM diario WHERE usuario_id = ? ORDER BY id DESC LIMIT 1", (user["id"],)
    ).fetchone()
    pedidos = conn.execute(
        "SELECT * FROM pedidos_oracao WHERE usuario_id = ? ORDER BY id DESC LIMIT 6", (user["id"],)
    ).fetchall()
    propositos = conn.execute("SELECT * FROM proposito_itens ORDER BY id ASC").fetchall()
    palavra = conn.execute("SELECT * FROM palavra_semana ORDER BY id DESC LIMIT 1").fetchone()
    acompanhamentos = conn.execute(
        "SELECT * FROM acompanhamento_pastoral WHERE usuario_id = ? OR usuario_id IS NULL ORDER BY id DESC LIMIT 5",
        (user["id"],),
    ).fetchall()
    checkins = conn.execute(
        "SELECT * FROM checkins_espirituais WHERE usuario_id = ? ORDER BY id DESC LIMIT 5",
        (user["id"],),
    ).fetchall()
    recursos = conn.execute("SELECT * FROM recursos_fe ORDER BY id DESC LIMIT 6").fetchall()
    notificacoes = construir_notificacoes(conn, user)
    conn.close()

    aviso_checkin = verificar_aviso_checkin(checkins[0] if checkins else None)

    return render_template(
        "painel.html",
        pagina="painel",
        titulo_topo="PAINEL DO MEMBRO",
        usuario=user,
        iniciais=iniciais_nome(user["nome"]),
        trilhas=trilhas,
        ultima_nota=ultima_nota["texto"] if ultima_nota else "",
        pedidos=pedidos,
        propositos=propositos,
        palavra=palavra,
        acompanhamentos=acompanhamentos,
        checkins=checkins,
        aviso_checkin=aviso_checkin,
        recursos=recursos,
        notificacoes=notificacoes,
    )


@app.route("/trilhas")
def trilhas():
    user = get_usuario_atual()
    if not user:
        return redirect(url_for("entrada"))

    conn = get_connection()
    lista_trilhas = conn.execute("SELECT * FROM trilhas ORDER BY id ASC").fetchall()
    recursos = conn.execute("SELECT * FROM recursos_fe ORDER BY id DESC").fetchall()
    notificacoes = construir_notificacoes(conn, user)
    conn.close()

    return render_template(
        "trilhas.html",
        pagina="trilhas",
        titulo_topo="CONTEÚDO PASTORAL — ÁUDIOS, FOTOS E VÍDEOS",
        usuario=user,
        iniciais=iniciais_nome(user["nome"]),
        trilhas=lista_trilhas,
        recursos=recursos,
        notificacoes=notificacoes,
    )


@app.route("/oracao")
def oracao():
    user = get_usuario_atual()
    if not user:
        return redirect(url_for("entrada"))

    conn = get_connection()
    oracoes_oficiais = conn.execute("SELECT * FROM oracoes_admin ORDER BY id DESC").fetchall()
    pedidos = conn.execute(
        "SELECT * FROM pedidos_oracao WHERE usuario_id = ? ORDER BY id DESC LIMIT 15", (user["id"],)
    ).fetchall()
    notificacoes = construir_notificacoes(conn, user)
    conn.close()

    return render_template(
        "oracao.html",
        pagina="oracao",
        titulo_topo="ORAÇÃO",
        usuario=user,
        iniciais=iniciais_nome(user["nome"]),
        oracoes_oficiais=oracoes_oficiais,
        pedidos=pedidos,
        notificacoes=notificacoes,
    )


@app.route("/diario/salvar", methods=["POST"])
def salvar_diario():
    user = get_usuario_atual()
    if not user:
        return redirect(url_for("entrada"))

    texto = request.form.get("texto", "").strip()
    if texto:
        conn = get_connection()
        conn.execute("INSERT INTO diario (usuario_id, texto) VALUES (?, ?)", (user["id"], texto))
        conn.commit()
        conn.close()
        flash("Diário espiritual guardado com sucesso.", "sucesso")

    return redirect(url_for("painel"))


@app.route("/oracao/novo", methods=["POST"])
def novo_pedido_oracao():
    user = get_usuario_atual()
    if not user:
        return redirect(url_for("entrada"))

    pedido = request.form.get("pedido", "").strip()
    destino = request.form.get("destino", "painel")
    if pedido:
        conn = get_connection()
        conn.execute("INSERT INTO pedidos_oracao (usuario_id, pedido) VALUES (?, ?)", (user["id"], pedido))
        conn.commit()
        conn.close()
        flash("Pedido de oração enviado.", "sucesso")

    if destino == "oracao":
        return redirect(url_for("oracao"))
    return redirect(url_for("painel"))


@app.route("/checkin/registrar", methods=["POST"])
def registrar_checkin():
    user = get_usuario_atual()
    if not user:
        return redirect(url_for("entrada"))

    estado = request.form.get("estado", "Firme e em paz").strip()
    nota = request.form.get("nota", "").strip()

    if estado and nota:
        conn = get_connection()
        conn.execute(
            "INSERT INTO checkins_espirituais (usuario_id, estado, nota) VALUES (?, ?, ?)",
            (user["id"], estado, nota),
        )
        conn.commit()
        conn.close()
        flash("Check-in espiritual registado.", "sucesso")

    return redirect(url_for("painel"))


@app.route("/ajuda")
def ajuda():
    user = get_usuario_atual()
    if not user:
        return redirect(url_for("entrada"))

    slug_ativo = request.args.get("tema", "")
    conn = get_connection()
    artigos = conn.execute("SELECT * FROM artigos_ajuda ORDER BY id ASC").fetchall()
    artigo_selecionado = None
    if slug_ativo:
        artigo_selecionado = conn.execute(
            "SELECT * FROM artigos_ajuda WHERE slug = ?", (slug_ativo,)
        ).fetchone()
    mensagens = conn.execute("SELECT * FROM mensagens_anonimas ORDER BY id ASC LIMIT 40").fetchall()
    notificacoes = construir_notificacoes(conn, user)
    conn.close()

    lutas = [a for a in artigos if a["categoria"] == "lutas"]
    direcao = [a for a in artigos if a["categoria"] == "direcao"]
    explicacao = [a for a in artigos if a["categoria"] == "explicacao"]

    return render_template(
        "ajuda.html",
        pagina="ajuda",
        titulo_topo="ORIENTAÇÃO E CONVERSA ANÓNIMA COM O PASTOR",
        usuario=user,
        iniciais=iniciais_nome(user["nome"]),
        lutas=lutas,
        direcao=direcao,
        explicacao=explicacao,
        artigo_selecionado=artigo_selecionado,
        mensagens=mensagens,
        chat_aberto=request.args.get("chat") == "1",
        notificacoes=notificacoes,
    )


@app.route("/ajuda/chat", methods=["POST"])
def enviar_chat_anonimo():
    user = get_usuario_atual()
    if not user:
        return redirect(url_for("entrada"))

    mensagem = request.form.get("mensagem", "").strip()
    if mensagem:
        conn = get_connection()
        conn.execute(
            "INSERT INTO mensagens_anonimas (remetente, mensagem) VALUES (?, ?)",
            ("Anónimo", mensagem),
        )
        conn.commit()
        conn.close()
        flash("Mensagem enviada anonimamente ao pastor.", "sucesso")

    return redirect(url_for("ajuda", chat="1"))


@app.route("/admin")
def admin():
    user = get_usuario_atual()
    if not user:
        return redirect(url_for("entrada"))

    if user["perfil"] != "admin":
        flash("Esta área é exclusiva do Pastor.", "erro")
        return redirect(url_for("painel"))

    conn = get_connection()
    trilhas = conn.execute("SELECT * FROM trilhas ORDER BY id ASC").fetchall()
    orientacoes = conn.execute("SELECT * FROM artigos_ajuda ORDER BY id ASC").fetchall()
    propositos = conn.execute("SELECT * FROM proposito_itens ORDER BY id ASC").fetchall()
    oracoes_oficiais = conn.execute("SELECT * FROM oracoes_admin ORDER BY id DESC").fetchall()
    mensagens = conn.execute("SELECT * FROM mensagens_anonimas ORDER BY id ASC LIMIT 50").fetchall()
    recursos = conn.execute("SELECT * FROM recursos_fe ORDER BY id DESC").fetchall()
    discipulos = conn.execute("SELECT id, nome, email FROM usuarios WHERE perfil = 'discipulo' ORDER BY nome ASC").fetchall()
    usuarios_lista = conn.execute("SELECT id, nome, email, perfil FROM usuarios ORDER BY id DESC").fetchall()
    acompanhamentos = conn.execute("""
        SELECT a.id, a.progressao, a.observacao, a.criado_em, u.nome AS discipulo_nome
        FROM acompanhamento_pastoral a
        LEFT JOIN usuarios u ON a.usuario_id = u.id
        ORDER BY a.id DESC LIMIT 20
    """).fetchall()
    checkins = conn.execute("""
        SELECT c.id, c.estado, c.nota, c.criado_em, u.nome AS discipulo_nome
        FROM checkins_espirituais c
        JOIN usuarios u ON c.usuario_id = u.id
        ORDER BY c.id DESC LIMIT 20
    """).fetchall()
    palavra = conn.execute("SELECT * FROM palavra_semana ORDER BY id DESC LIMIT 1").fetchone()
    notificacoes = construir_notificacoes(conn, user)
    conn.close()

    return render_template(
        "admin.html",
        pagina="admin",
        titulo_topo="GESTÃO PASTORAL (PASTOR)",
        usuario=user,
        iniciais=iniciais_nome(user["nome"]),
        trilhas=trilhas,
        orientacoes=orientacoes,
        propositos=propositos,
        oracoes_oficiais=oracoes_oficiais,
        mensagens=mensagens,
        recursos=recursos,
        discipulos=discipulos,
        usuarios_lista=usuarios_lista,
        acompanhamentos=acompanhamentos,
        checkins=checkins,
        palavra=palavra,
        notificacoes=notificacoes,
    )


@app.route("/admin/usuario/novo", methods=["POST"])
def admin_novo_usuario():
    user = get_usuario_atual()
    if not user or user["perfil"] != "admin":
        return redirect(url_for("painel"))

    nome = request.form.get("nome", "").strip()
    email = request.form.get("email", "").strip().lower()
    senha = request.form.get("senha", "")
    perfil = request.form.get("perfil", "discipulo").strip().lower()

    if perfil not in ("discipulo", "admin"):
        perfil = "discipulo"

    if not nome or not email or len(senha) < 6:
        flash("Preenche nome, e-mail e uma senha com pelo menos 6 caracteres.", "erro")
        return redirect(url_for("admin"))

    conn = get_connection()
    existente = conn.execute("SELECT id FROM usuarios WHERE email = ?", (email,)).fetchone()
    if existente:
        conn.close()
        flash("Já existe um utilizador com este e-mail.", "erro")
        return redirect(url_for("admin"))

    conn.execute(
        "INSERT INTO usuarios (nome, email, senha_hash, perfil) VALUES (?, ?, ?, ?)",
        (nome, email, generate_password_hash(senha), perfil),
    )
    conn.commit()
    conn.close()
    flash(f"Novo registo criado para {nome} ({perfil}).", "sucesso")
    return redirect(url_for("admin"))


@app.route("/admin/trilha/progresso", methods=["POST"])
def admin_progresso_trilha():
    user = get_usuario_atual()
    if not user or user["perfil"] != "admin":
        return redirect(url_for("painel"))

    trilha_id = request.form.get("trilha_id")
    progresso = request.form.get("progresso", "0")
    if trilha_id and progresso.isdigit():
        valor = max(0, min(100, int(progresso)))
        conn = get_connection()
        conn.execute("UPDATE trilhas SET progresso = ? WHERE id = ?", (valor, trilha_id))
        conn.commit()
        conn.close()
        flash("Progressão da trilha atualizada pelo pastor.", "sucesso")

    return redirect(url_for("admin"))


@app.route("/admin/orientacao/editar", methods=["POST"])
def admin_editar_orientacao():
    user = get_usuario_atual()
    if not user or user["perfil"] != "admin":
        return redirect(url_for("painel"))

    artigo_id = request.form.get("artigo_id")
    titulo = request.form.get("titulo", "").strip()
    conteudo = request.form.get("conteudo", "").strip()

    if artigo_id and titulo and conteudo:
        conn = get_connection()
        conn.execute(
            "UPDATE artigos_ajuda SET titulo = ?, conteudo = ? WHERE id = ?",
            (titulo, conteudo, artigo_id),
        )
        conn.commit()
        conn.close()
        flash("Orientação / explicação atualizada.", "sucesso")

    return redirect(url_for("admin"))


@app.route("/admin/proposito/editar", methods=["POST"])
def admin_editar_proposito():
    user = get_usuario_atual()
    if not user or user["perfil"] != "admin":
        return redirect(url_for("painel"))

    proposito_id = request.form.get("proposito_id")
    periodo = request.form.get("periodo", "Semanal").strip()
    titulo = request.form.get("titulo", "").strip()
    descricao = request.form.get("descricao", "").strip()

    if proposito_id and titulo and descricao:
        conn = get_connection()
        conn.execute(
            "UPDATE proposito_itens SET periodo = ?, titulo = ?, descricao = ? WHERE id = ?",
            (periodo, titulo, descricao, proposito_id),
        )
        conn.commit()
        conn.close()
        flash("Propósito semanal/mensal atualizado.", "sucesso")

    return redirect(url_for("admin"))


@app.route("/admin/oracao/nova", methods=["POST"])
def admin_nova_oracao():
    user = get_usuario_atual()
    if not user or user["perfil"] != "admin":
        return redirect(url_for("painel"))

    titulo = request.form.get("titulo", "").strip()
    texto = request.form.get("texto", "").strip()

    if titulo and texto:
        conn = get_connection()
        conn.execute("INSERT INTO oracoes_admin (titulo, texto) VALUES (?, ?)", (titulo, texto))
        conn.commit()
        conn.close()
        flash("Oração publicada.", "sucesso")

    return redirect(url_for("admin"))


@app.route("/admin/oracao/excluir/<int:oracao_id>", methods=["POST"])
def admin_excluir_oracao(oracao_id):
    user = get_usuario_atual()
    if not user or user["perfil"] != "admin":
        return redirect(url_for("painel"))

    conn = get_connection()
    conn.execute("DELETE FROM oracoes_admin WHERE id = ?", (oracao_id,))
    conn.commit()
    conn.close()
    flash("Oração removida.", "sucesso")

    return redirect(url_for("admin"))


@app.route("/admin/chat/responder", methods=["POST"])
def admin_responder_chat():
    user = get_usuario_atual()
    if not user or user["perfil"] != "admin":
        return redirect(url_for("painel"))

    resposta = request.form.get("resposta", "").strip()
    if resposta:
        conn = get_connection()
        conn.execute(
            "INSERT INTO mensagens_anonimas (remetente, mensagem) VALUES (?, ?)",
            ("Pastor (Apoio Anónimo)", resposta),
        )
        conn.commit()
        conn.close()
        flash("Resposta enviada à conversa anónima.", "sucesso")

    return redirect(url_for("admin"))


@app.route("/admin/acompanhamento/novo", methods=["POST"])
def admin_novo_acompanhamento():
    user = get_usuario_atual()
    if not user or user["perfil"] != "admin":
        return redirect(url_for("painel"))

    discipulo_id = request.form.get("discipulo_id")
    progressao = request.form.get("progressao", "Crescimento e Vida em Comunidade").strip()
    observacao = request.form.get("observacao", "").strip()
    alvo_id = int(discipulo_id) if discipulo_id and discipulo_id.isdigit() else None

    if observacao:
        conn = get_connection()
        conn.execute(
            "INSERT INTO acompanhamento_pastoral (usuario_id, progressao, observacao) VALUES (?, ?, ?)",
            (alvo_id, progressao, observacao),
        )
        conn.commit()
        conn.close()
        flash("Acompanhamento de progressão e comunidade registado.", "sucesso")

    return redirect(url_for("admin"))


@app.route("/admin/palavra-semana", methods=["POST"])
def admin_palavra_semana():
    user = get_usuario_atual()
    if not user or user["perfil"] != "admin":
        return redirect(url_for("painel"))

    titulo = request.form.get("titulo", "").strip()
    mensagem = request.form.get("mensagem", "").strip()

    if titulo and mensagem:
        conn = get_connection()
        conn.execute("INSERT INTO palavra_semana (titulo, mensagem) VALUES (?, ?)", (titulo, mensagem))
        conn.commit()
        conn.close()
        flash("Direção de check-in / palavra da semana atualizada.", "sucesso")

    return redirect(url_for("admin"))


@app.route("/admin/recurso/novo", methods=["POST"])
def admin_novo_recurso():
    user = get_usuario_atual()
    if not user or user["perfil"] != "admin":
        return redirect(url_for("painel"))

    tipo = request.form.get("tipo", "video").strip().lower()
    titulo = request.form.get("titulo", "").strip()
    descricao = request.form.get("descricao", "").strip()
    url = request.form.get("url", "").strip()
    ficheiro = request.files.get("ficheiro")

    destino = ""

    if ficheiro and ficheiro.filename:
        if not extensao_permitida(ficheiro.filename, tipo):
            flash("Formato de ficheiro inválido para o tipo selecionado.", "erro")
            return redirect(url_for("admin"))
        nome_seguro = secure_filename(ficheiro.filename)
        caminho_guardado = os.path.join(app.config["UPLOAD_FOLDER"], nome_seguro)
        ficheiro.save(caminho_guardado)
        destino = f"local:{nome_seguro}"
    elif url:
        destino = normalizar_url_video(url) if tipo in ("video", "pregacao") else url

    if tipo in ("video", "audio", "pregacao", "imagem") and titulo and destino:
        conn = get_connection()
        conn.execute(
            "INSERT INTO recursos_fe (tipo, titulo, descricao, url) VALUES (?, ?, ?, ?)",
            (tipo, titulo, descricao, destino),
        )
        conn.commit()
        conn.close()
        flash("Conteúdo multimédia disponibilizado pelo pastor.", "sucesso")
    else:
        flash("Preenche o título e escolhe um ficheiro ou link.", "erro")

    return redirect(url_for("admin"))


@app.route("/admin/recurso/excluir/<int:recurso_id>", methods=["POST"])
def admin_excluir_recurso(recurso_id):
    user = get_usuario_atual()
    if not user or user["perfil"] != "admin":
        return redirect(url_for("painel"))

    conn = get_connection()
    recurso = conn.execute("SELECT url FROM recursos_fe WHERE id = ?", (recurso_id,)).fetchone()
    if recurso and recurso["url"].startswith("local:"):
        nome_ficheiro = recurso["url"].replace("local:", "", 1)
        caminho_ficheiro = os.path.join(app.config["UPLOAD_FOLDER"], nome_ficheiro)
        if os.path.exists(caminho_ficheiro):
            os.remove(caminho_ficheiro)

    conn.execute("DELETE FROM recursos_fe WHERE id = ?", (recurso_id,))
    conn.commit()
    conn.close()
    flash("Recurso removido.", "sucesso")

    return redirect(url_for("admin"))


if __name__ == "__main__":
    init_db()
    app.run(debug=True, host="0.0.0.0", port=5000)