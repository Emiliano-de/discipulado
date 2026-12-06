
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

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
TEMPLATES_DIR = os.path.join(BASE_DIR, "templates")

app = Flask(__name__, template_folder=TEMPLATES_DIR)
app.secret_key = os.environ.get("SECRET_KEY", "discipulado-caminho-da-fe-2026")


def garantir_templates_base():
    os.makedirs(TEMPLATES_DIR, exist_ok=True)

    login_path = os.path.join(TEMPLATES_DIR, "login.html")
    if not os.path.exists(login_path):
        with open(login_path, "w", encoding="utf-8") as f:
            f.write("""<!DOCTYPE html>
<html lang="pt">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Discipulado — Caminho da Fé</title>
  <style>
    body { font-family: Arial, sans-serif; background: #f4f6f9; margin: 0; padding: 24px; }
    .box { max-width: 420px; margin: 24px auto; background: #fff; padding: 24px; border-radius: 8px; box-shadow: 0 2px 8px rgba(0,0,0,0.08); }
    h2 { margin-top: 0; }
    input { width: 100%; padding: 10px; margin: 8px 0 14px; box-sizing: border-box; }
    button { width: 100%; padding: 10px; background: #1f6feb; color: #fff; border: none; border-radius: 6px; cursor: pointer; font-weight: bold; }
    .msg { padding: 10px; background: #fff3cd; border: 1px solid #ffe69c; border-radius: 6px; margin-bottom: 14px; }
    hr { margin: 24px 0; border: none; border-top: 1px solid #e5e7eb; }
  </style>
</head>
<body>
  <div class="box">
    <h2>Discipulado — Caminho da Fé</h2>
    {% with messages = get_flashed_messages() %}
      {% if messages %}
        {% for msg in messages %}
          <div class="msg">{{ msg }}</div>
        {% endfor %}
      {% endif %}
    {% endwith %}

    <h3>Entrar</h3>
    <form method="POST" action="{{ url_for('login') }}">
      <label>E-mail</label>
      <input type="email" name="email" required>
      <label>Senha</label>
      <input type="password" name="senha" required>
      <button type="submit">ENTRAR</button>
    </form>

    <hr>

    <h3>Criar conta</h3>
    <form method="POST" action="{{ url_for('registar') }}">
      <label>Nome</label>
      <input type="text" name="nome" required>
      <label>E-mail</label>
      <input type="email" name="email" required>
      <label>Senha</label>
      <input type="password" name="senha" required>
      <button type="submit">CRIAR CONTA</button>
    </form>
  </div>
</body>
</html>
""")

    painel_path = os.path.join(TEMPLATES_DIR, "painel.html")
    if not os.path.exists(painel_path):
        with open(painel_path, "w", encoding="utf-8") as f:
            f.write("""<!DOCTYPE html>
<html lang="pt">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Painel — Discipulado</title>
  <style>
    body { font-family: Arial, sans-serif; background: #f4f6f9; margin: 0; padding: 24px; }
    .box { max-width: 560px; margin: 24px auto; background: #fff; padding: 24px; border-radius: 8px; box-shadow: 0 2px 8px rgba(0,0,0,0.08); }
    a { display: inline-block; margin-top: 16px; color: #1f6feb; text-decoration: none; font-weight: bold; }
  </style>
</head>
<body>
  <div class="box">
    <h2>Bem-vindo, {{ nome }}</h2>
    <p><strong>E-mail:</strong> {{ email }}</p>
    <p><strong>Perfil:</strong> {{ perfil }}</p>
    <a href="{{ url_for('logout') }}">Sair</a>
  </div>
</body>
</html>
""")


init_db()
garantir_templates_base()


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "usuario_id" not in session:
            flash("Inicia sessão para continuar.")
            return redirect(url_for("login"))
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
            return render_template("login.html")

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

    return render_template("login.html")


@app.route("/registar", methods=["GET", "POST"])
def registar():
    if request.method == "POST":
        nome = (request.form.get("nome") or "").strip()
        email = (request.form.get("email") or "").strip().lower()
        senha = request.form.get("senha") or ""

        if not nome or not email or not senha:
            flash("Preencha nome, e-mail e senha.")
            return redirect(url_for("login"))

        if len(senha) < 6:
            flash("A senha deve ter pelo menos 6 caracteres.")
            return redirect(url_for("login"))

        conn = get_connection()
        existente = conn.execute("SELECT id FROM usuarios WHERE email = ?", (email,)).fetchone()
        if existente:
            conn.close()
            flash("Já existe uma conta com este e-mail.")
            return redirect(url_for("login"))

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

    return redirect(url_for("login"))


@app.route("/painel")
@login_required
def painel():
    return render_template(
        "painel.html",
        nome=session.get("usuario_nome"),
        email=session.get("usuario_email"),
        perfil=session.get("usuario_perfil"),
    )


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
