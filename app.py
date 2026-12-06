import os
from functools import wraps
from flask import (
    Flask,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash
from db import get_connection, init_db

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "discipulado-caminho-da-fe-2026")

# Inicializa a base de dados em /tmp/discipulado.db ao arrancar
init_db()


@app.context_processor
def utilitarios_template():
    def rota_segura(nome_rota, fallback="login", **valores):
        if nome_rota in app.view_functions:
            return url_for(nome_rota, **valores)
        if fallback in app.view_functions:
            return url_for(fallback, **valores)
        return "#"

    return {"rota_segura": rota_segura}


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "usuario_id" not in session:
            flash("Inicia sessão para continuar.")
            return redirect(url_for("login"))
        return f(*args, **kwargs)

    return decorated


def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "usuario_id" not in session:
            flash("Inicia sessão para continuar.")
            return redirect(url_for("login"))
        if session.get("usuario_perfil") != "admin":
            flash("Acesso restrito a administradores.")
            return redirect(url_for("painel"))
        return f(*args, **kwargs)

    return decorated


@app.route("/")
def index():
    if "usuario_id" in session:
        return redirect(url_for("painel"))
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = (request.form.get("email") or "").strip().lower()
        senha = request.form.get("senha") or ""

        if not email or not senha:
            flash("Preencha o e-mail e a senha.")
            return render_template("entrada.html")

        conn = get_connection()
        user = conn.execute("SELECT * FROM usuarios WHERE email = ?", (email,)).fetchone()
        conn.close()

        if user and check_password_hash(user["senha_hash"], senha):
            session["usuario_id"] = user["id"]
            session["usuario_nome"] = user["nome"]
            session["usuario_email"] = user["email"]
            session["usuario_perfil"] = user["perfil"]
            return redirect(url_for("painel"))

        flash("E-mail ou senha inválidos.")

    return render_template("entrada.html")


@app.route("/entrada", methods=["GET", "POST"])
def entrada():
    if request.method == "POST":
        email = (request.form.get("email") or "").strip().lower()
        if email:
            flash("Se este e-mail estiver registado, contacta o suporte ou administrador.")
        else:
            flash("Introduza o seu e-mail.")
    return render_template("entrada.html")


@app.route("/registar", methods=["GET", "POST"])
@app.route("/cadastro", methods=["GET", "POST"])
def registar():
    if request.method == "POST":
        nome = (request.form.get("nome") or "").strip()
        email = (request.form.get("email") or "").strip().lower()
        senha = request.form.get("senha") or ""
        confirmar = request.form.get("confirmar_senha") or ""

        if not nome or not email or not senha:
            flash("Preencha nome, e-mail e senha.")
            return render_template("entrada.html")

        if len(senha) < 6:
            flash("A senha deve ter pelo menos 6 caracteres.")
            return render_template("entrada.html")

        if confirmar and senha != confirmar:
            flash("As senhas não coincidem.")
            return render_template("entrada.html")

        conn = get_connection()
        existente = conn.execute("SELECT id FROM usuarios WHERE email = ?", (email,)).fetchone()
        if existente:
            conn.close()
            flash("Já existe uma conta com este e-mail.")
            return render_template("entrada.html")

        senha_hash = generate_password_hash(senha)
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO usuarios (nome, email, senha_hash, perfil) VALUES (?, ?, ?, ?)",
            (nome, email, senha_hash, "discipulo"),
        )
        conn.commit()
        novo_id = cur.lastrowid
        conn.close()

        session["usuario_id"] = novo_id
        session["usuario_nome"] = nome
        session["usuario_email"] = email
        session["usuario_perfil"] = "discipulo"
        return redirect(url_for("painel"))

    return render_template("entrada.html")


@app.route("/painel")
@login_required
def painel():
    return render_template(
        "painel.html",
        nome=session.get("usuario_nome"),
        email=session.get("usuario_email"),
        perfil=session.get("usuario_perfil"),
    )


@app.route("/trilhas")
@login_required
def trilhas():
    return render_template("trilhas.html", trilhas=[])


@app.route("/oracao", methods=["GET", "POST"])
@login_required
def oracao():
    if request.method == "POST":
        flash("Pedido de oração enviado.")
    return render_template("oracao.html", oracoes=[])


@app.route("/ajuda")
@login_required
def ajuda():
    return render_template("ajuda.html")


@app.route("/admin")
@admin_required
def admin():
    conn = get_connection()
    usuarios = conn.execute("SELECT id, nome, email, perfil FROM usuarios ORDER BY id ASC").fetchall()
    conn.close()
    return render_template("admin.html", usuarios=usuarios)


@app.route("/logout")
@app.route("/sair")
def logout():
    session.clear()
    return redirect(url_for("login"))


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
