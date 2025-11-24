# app.py - LeoDesk 
import sqlite3
import hashlib
import os
from datetime import datetime
from flask_weasyprint import HTML, render_pdf
from flask import (
    Flask, render_template, request, redirect, url_for,
    session, g, flash, send_from_directory, jsonify
)
from werkzeug.utils import secure_filename
from functools import wraps

# ================= CONFIG =================
app = Flask(__name__)
app.secret_key = 'sua_chave_secreta_muito_segura_aqui'
DATABASE = 'sistema.db'

# Upload
UPLOAD_FOLDER = os.path.join('static', 'uploads')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
ALLOWED_EXT = {'png', 'jpg', 'jpeg', 'gif', 'pdf', 'txt', 'log', 'zip'}
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16 MB

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXT

# ================= AUTH / HELPERS =================
def login_required(f):
    """Decorator simples que verifica se 'usuario' está na sessão."""
    @wraps(f)
    def decorated(*args, **kwargs):
        if "usuario" not in session:
            flash("Você precisa estar logado para acessar essa página.", "error")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated

# ================= DB HELPERS =================
def get_db():
    db = getattr(g, '_database', None)
    if db is None:
        # permite uso cross-thread se algum dev tool precisar (safe aqui)
        db = g._database = sqlite3.connect(DATABASE, check_same_thread=False)
        db.row_factory = sqlite3.Row
    return db

def query_db(query, args=(), one=False):
    cur = get_db().execute(query, args)
    rv = cur.fetchall()
    cur.close()
    return (rv[0] if rv else None) if one else rv

def execute_db(query, args=()):
    db = get_db()
    cur = db.execute(query, args)
    db.commit()
    lastrowid = cur.lastrowid
    cur.close()
    return lastrowid

@app.teardown_appcontext
def close_connection(exception):
    db = getattr(g, '_database', None)
    if db is not None:
        db.close()

# ================= INIT DB =================
# ================= INIT DB =================
def init_db():
    db = get_db()
    
    # Criação das tabelas
    db.executescript("""
        CREATE TABLE IF NOT EXISTS usuarios (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            usuario TEXT NOT NULL UNIQUE,
            senha TEXT NOT NULL,
            tipo TEXT,
            status TEXT,
            empresa TEXT,
            data_criacao TEXT
        );

        CREATE TABLE IF NOT EXISTS empresas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT,
            data_criacao TEXT,
            cnpj TEXT,
            telefone TEXT,
            email TEXT,
            endereco TEXT,
            status TEXT
        );

        CREATE TABLE IF NOT EXISTS chamados (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            titulo TEXT,
            descricao TEXT,
            cliente TEXT,
            status TEXT,
            data_abertura DATE DEFAULT CURRENT_DATE
        );

        CREATE TABLE IF NOT EXISTS anexos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chamado_id INTEGER,
            nome_arquivo TEXT,
            caminho TEXT,
            data_enviado DATE DEFAULT CURRENT_DATE
        );

        CREATE TABLE IF NOT EXISTS historico_chamados (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chamado_id INTEGER,
            usuario TEXT,
            acao TEXT,
            detalhes TEXT,
            data_registro TEXT DEFAULT CURRENT_TIMESTAMP
        );
    """)
    db.commit()

    # Garantir coluna data_ultima_atualizacao (sem erro se já existir)
    try:
        db.execute("ALTER TABLE chamados ADD COLUMN data_ultima_atualizacao TEXT")
        db.commit()
    except:
        pass

    # Garantir colunas novas na tabela historico_chamados
    try:
        db.execute("ALTER TABLE historico_chamados ADD COLUMN acao TEXT")
    except:
        pass

    try:
        db.execute("ALTER TABLE historico_chamados ADD COLUMN detalhes TEXT")
    except:
        pass

    try:
        db.execute("ALTER TABLE historico_chamados ADD COLUMN data_registro TEXT DEFAULT CURRENT_TIMESTAMP")
    except:
        pass

    # Criar usuário admin padrão se não existir
    admin = query_db("SELECT * FROM usuarios WHERE usuario = 'admin'", one=True)
    if admin is None:
        execute_db(
            "INSERT INTO usuarios (usuario, senha, tipo, status, data_criacao) VALUES (?, ?, ?, ?, ?)",
            ('admin', hashlib.sha256('admin'.encode()).hexdigest(), 'admin', 'ativo', datetime.now().isoformat())
        )


# Inicializa o DB na importação (garante tabelas)
with app.app_context():
    init_db()

# ================= UTIL =================
def hash_senha(txt):
    return hashlib.sha256(txt.encode()).hexdigest()

# ================= HELPERS DE PERMISSÃO (para Python) =================
def is_admin():
    return session.get("usuario_tipo") == "admin"

def is_operador():
    return session.get("usuario_tipo") == "operador"

def is_cliente():
    return session.get("usuario_tipo") == "cliente"

# ================= CONTEXT PROCESSOR (para Jinja2) =================
@app.context_processor
def inject_user_roles():
    """Injeta as funções de checagem de permissão nos templates Jinja2."""
    return {
        'is_admin': is_admin,
        'is_operador': is_operador,
        'is_cliente': is_cliente
    }

# ================= CONTEXT GLOBAL (corrige templates faltando variaveis) =================
@app.context_processor
def inject_globals():
    """
    Insere variáveis globais úteis nos templates:
    - usuario : dicionário do usuário logado (ou None)
    - empresas_global : lista de dicionários com as empresas
    """
    user_record = None
    try:
        if "usuario" in session:
            u = query_db("SELECT * FROM usuarios WHERE usuario=? COLLATE NOCASE", (session["usuario"],), one=True)
            if u:
                user_record = dict(u)
    except Exception:
        user_record = None

    empresas_list = []
    try:
        rows = query_db("SELECT * FROM empresas ORDER BY nome")
        empresas_list = [dict(r) for r in rows] if rows else []
    except Exception:
        empresas_list = []

    return dict(usuario=user_record, current_user=user_record, empresas_global=empresas_list)

# ================= MIDDLEWARE =================
@app.before_request
def check_login():
    # permite None endpoint (requests estáticos às vezes tem None)
    if request.endpoint is None:
        return None

    # rotas públicas
    rotas_livres = (
        "login", "static", "test_db",
        "api_charts_chamados"
    )
    if request.endpoint not in rotas_livres and "usuario" not in session:
        return redirect(url_for("login"))

# ================= LOGIN =================
@app.route("/", methods=["GET", "POST"])
def login():
    # Se já estiver logado, redireciona conforme o tipo
    if "usuario" in session:
        if session.get("usuario_tipo") == "cliente":
            return redirect(url_for("chamados"))
        else:
            return redirect(url_for("dashboard"))

    if request.method == "POST":
        usuario = request.form.get("usuario", "").strip()
        senha = request.form.get("senha", "").strip()
        senha_hash = hash_senha(senha)

        user = query_db(
            "SELECT * FROM usuarios WHERE usuario = ? COLLATE NOCASE",
            (usuario,),
            one=True
        )

        if user and user["senha"] == senha_hash:

            # Salva dados de sessão
            session["usuario"] = user["usuario"]
            session["usuario_tipo"] = user["tipo"] if user["tipo"] else "usuario"
            session["empresa"] = user["empresa"]

            # Redirecionamento correto por tipo
            if user["tipo"] == "cliente":
                return redirect(url_for("chamados"))
            else:
                return redirect(url_for("dashboard"))

        return render_template("login.html", erro="Usuário ou senha incorretos!")

    return render_template("login.html")



@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

# ================= DASHBOARD =================
@app.route("/dashboard")
def dashboard():

    # Agrupa ignorando diferenças de maiúsculas/minúsculas/acentos/espaços
    rows = query_db("""
        SELECT 
            LOWER(TRIM(status)) AS status_normalizado,
            COUNT(*) AS total
        FROM chamados
        GROUP BY LOWER(TRIM(status))
    """)

    # Variáveis finais
    abertos = 0
    andamento = 0
    fechados = 0

    for r in rows:
        st = r["status_normalizado"]
        qt = r["total"]

        if st == "aberto":
            abertos = qt
        elif st in ("em andamento", "em_andamento", "andamento"):
            andamento = qt
        elif st == "fechado":
            fechados = qt

    # timeline dos últimos dias
    datas = query_db("""
        SELECT data_abertura, COUNT(*) total
        FROM chamados
        GROUP BY data_abertura
        ORDER BY data_abertura DESC LIMIT 7
    """)
    datas = list(reversed([dict(x) for x in datas]))

    return render_template(
        "dashboard.html",
        abertos=abertos,
        andamento=andamento,
        fechados=fechados,
        datas_chart=datas
    )


# ================= CHAMADOS =================
@app.route("/chamados")
def chamados():
    """
    Rota de listagem de chamados com filtros:
    - id_chamado: busca por id exato (se numérico) ou por título (LIKE)
    - status: filtra por status
    - cliente: filtra por cliente/empresa (apenas para admin/operador)
    """
    id_chamado = request.args.get("id_chamado", "").strip()
    status = request.args.get("status", "").strip()
    cliente = request.args.get("cliente", "").strip()

    filtros = []
    params = []

    # Se for cliente, força filtro para o próprio usuário
    if is_cliente():
        filtros.append("cliente = ?")
        params.append(session["usuario"])
    else:
        if cliente:
            filtros.append("cliente = ?")
            params.append(cliente)

    # ID ou Título
    if id_chamado:
        if id_chamado.isdigit():
            filtros.append("id = ?")
            params.append(int(id_chamado))
        else:
            filtros.append("titulo LIKE ?")
            params.append(f"%{id_chamado}%")

    # Status
    if status:
        filtros.append("status = ?")
        params.append(status)

    consulta = "SELECT * FROM chamados"
    if filtros:
        consulta += " WHERE " + " AND ".join(filtros)
    consulta += " ORDER BY id DESC"

    lista = query_db(consulta, tuple(params))

    # Prepara lista de empresas para o filtro (apenas nomes)
    empresas = [e['nome'] for e in query_db("SELECT nome FROM empresas ORDER BY nome")]

    return render_template(
        "chamados.html",
        chamados=lista,
        current_id=id_chamado,
        current_status=status,
        current_cliente=cliente,
        empresas=empresas
    )

@app.route("/novo_chamado", methods=["GET", "POST"])
def novo_chamado():
    if request.method == "POST":
        titulo = request.form["titulo"]
        desc = request.form["descricao"]
        cliente = session["usuario"] if is_cliente() else request.form.get("cliente", "").strip() or None

        db = get_db()
        cur = db.execute("""
            INSERT INTO chamados (titulo, descricao, cliente, status, data_abertura, data_ultima_atualizacao)
            VALUES (?, ?, ?, 'Aberto', DATE('now'), ?)
        """, (titulo, desc, cliente, datetime.now().isoformat()))
        db.commit()
        chamado_id = cur.lastrowid

        # upload
        if "anexo" in request.files:
            file = request.files["anexo"]
            if file and file.filename != '' and allowed_file(file.filename):
                nome = secure_filename(file.filename)
                caminho = os.path.join(app.config['UPLOAD_FOLDER'], f"{chamado_id}_{nome}")
                file.save(caminho)
                db.execute("INSERT INTO anexos (chamado_id, nome_arquivo, caminho) VALUES (?,?,?)",
                           (chamado_id, nome, caminho))
                db.commit()

        # opcional: registrar criação no histórico
        execute_db(
            "INSERT INTO historico_chamados (chamado_id, usuario, acao, detalhes) VALUES (?, ?, ?, ?)",
            (chamado_id, session.get("usuario"), "Criado", f"Título: {titulo}")
        )

        return redirect(url_for("chamados"))

    empresas = [e['nome'] for e in query_db("SELECT nome FROM empresas ORDER BY nome")]
    return render_template("novo_chamado.html", usuario_tipo=session.get("usuario_tipo"), usuario_atual=session.get("usuario"), empresas=empresas)


@app.route("/editar/<int:chamado_id>", methods=["GET", "POST"])
def editar_chamado(chamado_id):

    # Buscar chamado
    chamado_row = query_db("SELECT * FROM chamados WHERE id=?", (chamado_id,), one=True)
    if not chamado_row:
        flash("Chamado não encontrado.", "error")
        return redirect(url_for("chamados"))

    chamado = dict(chamado_row)

    # ===============================
    #   BLOQUEIO PARA CLIENTE
    # ===============================
    if is_cliente():

        if chamado["cliente"] != session.get("usuario"):
            flash("Você não tem permissão para ver este chamado.", "error")
            return redirect(url_for("chamados"))

        anexos = [dict(a) for a in query_db(
            "SELECT * FROM anexos WHERE chamado_id=?", (chamado_id,)
        )]

        historico = [dict(h) for h in query_db(
            "SELECT * FROM historico_chamados WHERE chamado_id=? ORDER BY id DESC",
            (chamado_id,)
        )]

        return render_template(
            "editar_chamado_cliente.html",
            chamado=chamado,
            anexos=anexos,
            historico=historico
        )

    # ===============================
    #    OPERADOR / ADMIN (POST)
    # ===============================
    if request.method == "POST":

        novo_titulo = request.form.get("titulo", "").strip()
        nova_descricao = request.form.get("descricao", "").strip()
        novo_status = request.form.get("status", "").strip()
        acao_exec = request.form.get("acao_realizada", "").strip()  # <<< AQUI ENTRA O CAMPO NOVO !!

        # ----- Histórico: ação executada -----
        if acao_exec:
            execute_db("""
                INSERT INTO historico_chamados (chamado_id, usuario, acao, detalhes)
                VALUES (?, ?, ?, ?)
            """, (chamado_id, session["usuario"], "Ação Executada", acao_exec))

        # ----- Histórico: título -----
        if novo_titulo != chamado["titulo"]:
            execute_db("""
                INSERT INTO historico_chamados (chamado_id, usuario, acao, detalhes)
                VALUES (?, ?, ?, ?)
            """, (chamado_id, session["usuario"], "Atualização",
                  f"Título alterado:\nANTES: {chamado['titulo']}\nDEPOIS: {novo_titulo}"))

        # ----- Histórico: descrição -----
        if nova_descricao != chamado["descricao"]:
            execute_db("""
                INSERT INTO historico_chamados (chamado_id, usuario, acao, detalhes)
                VALUES (?, ?, ?, ?)
            """, (chamado_id, session["usuario"], "Atualização",
                  f"Descrição alterada:\nANTES:\n{chamado['descricao']}\n\nDEPOIS:\n{nova_descricao}"))

        # ----- Histórico: status -----
        if novo_status != chamado["status"]:
            execute_db("""
                INSERT INTO historico_chamados (chamado_id, usuario, acao, detalhes)
                VALUES (?, ?, ?, ?)
            """, (chamado_id, session["usuario"], "Atualização",
                  f"Status alterado de '{chamado['status']}' para '{novo_status}'"))

        # Atualiza o chamado
        execute_db("""
            UPDATE chamados
            SET titulo=?, descricao=?, status=?, data_ultima_atualizacao=?
            WHERE id=?
        """, (novo_titulo, nova_descricao, novo_status, datetime.now().isoformat(), chamado_id))

        # Upload de anexo
        if "anexo" in request.files:
            file = request.files["anexo"]
            if file and allowed_file(file.filename):
                filename = secure_filename(file.filename)
                caminho = os.path.join(app.config["UPLOAD_FOLDER"], f"{chamado_id}_{filename}")
                file.save(caminho)

                execute_db("""
                    INSERT INTO anexos (chamado_id, nome_arquivo, caminho)
                    VALUES (?, ?, ?)
                """, (chamado_id, filename, caminho))

        flash("Chamado atualizado com sucesso!", "success")
        return redirect(url_for("editar_chamado", chamado_id=chamado_id))

    # ===============================
    #       GET — Tela normal
    # ===============================

    anexos = [dict(a) for a in query_db(
        "SELECT * FROM anexos WHERE chamado_id=?", (chamado_id,)
    )]

    historico = [dict(h) for h in query_db(
        "SELECT * FROM historico_chamados WHERE chamado_id=? ORDER BY id DESC",
        (chamado_id,)
    )]

    return render_template(
        "editar_chamado.html",
        chamado=chamado,
        anexos=anexos,
        historico=historico
    )
@app.route("/comentar/<int:chamado_id>", methods=["POST"])
def comentar(chamado_id):
    if not is_cliente():
        return "Acesso negado", 403

    comentario = request.form.get("comentario", "").strip()
    if not comentario:
        flash("Digite um comentário antes de enviar.", "error")
        return redirect(url_for("editar_chamado", chamado_id=chamado_id))

    execute_db("""
        INSERT INTO historico_chamados (chamado_id, usuario, acao, detalhes)
        VALUES (?, ?, ?, ?)
    """, (chamado_id, session.get("usuario"), "Comentário do Cliente", comentario))

    flash("Comentário enviado com sucesso!", "success")
    return redirect(url_for("editar_chamado", chamado_id=chamado_id))


    # ============================
    #  OPERADOR / ADMIN: EDITA
    # ============================
    if request.method == "POST":

        novo_titulo = request.form["titulo"]
        nova_descricao = request.form["descricao"]
        novo_status = request.form["status"]

        titulo_antigo = chamado["titulo"]
        descricao_antiga = chamado["descricao"]
        status_antigo = chamado["status"]

        # Histórico — título
        if novo_titulo != titulo_antigo:
            execute_db(
                "INSERT INTO historico_chamados (chamado_id, usuario, acao, detalhes) VALUES (?, ?, ?, ?)",
                (chamado_id, session["usuario"], "Atualização",
                 f"Título alterado:\nANTES: {titulo_antigo}\nDEPOIS: {novo_titulo}")
            )

        # Histórico — descrição
        if nova_descricao != descricao_antiga:
            execute_db(
                "INSERT INTO historico_chamados (chamado_id, usuario, acao, detalhes) VALUES (?, ?, ?, ?)",
                (chamado_id, session["usuario"], "Atualização",
                 f"Descrição alterada:\n\nANTES:\n{descricao_antiga}\n\nDEPOIS:\n{nova_descricao}")
            )

        # Histórico — status
        if novo_status != status_antigo:
            execute_db(
                "INSERT INTO historico_chamados (chamado_id, usuario, acao, detalhes) VALUES (?, ?, ?, ?)",
                (chamado_id, session["usuario"], "Atualização",
                 f"Status alterado de '{status_antigo}' para '{novo_status}'")
            )

        # Atualiza chamado
        execute_db(
            "UPDATE chamados SET titulo=?, descricao=?, status=?, data_ultima_atualizacao=? WHERE id=?",
            (novo_titulo, nova_descricao, novo_status, datetime.now().isoformat(), chamado_id)
        )

        # Upload de anexo
        if "anexo" in request.files:
            file = request.files["anexo"]
            if file and allowed_file(file.filename):
                filename = secure_filename(file.filename)
                caminho = os.path.join(app.config['UPLOAD_FOLDER'], f"{chamado_id}_{filename}")
                file.save(caminho)
                execute_db(
                    "INSERT INTO anexos (chamado_id, nome_arquivo, caminho) VALUES (?, ?, ?)",
                    (chamado_id, filename, caminho)
                )

        flash("Chamado atualizado com sucesso!", "success")
        return redirect(url_for("editar_chamado", chamado_id=chamado_id))

    # GET Padrão
    anexos = [dict(a) for a in query_db("SELECT * FROM anexos WHERE chamado_id=?", (chamado_id,))]
    historico = [dict(h) for h in query_db(
        "SELECT * FROM historico_chamados WHERE chamado_id=? ORDER BY id DESC", (chamado_id,)
    )]

    return render_template(
        "editar_chamado.html",
        chamado=chamado,
        anexos=anexos,
        historico=historico
    )


    # =====================================================
    # ======= ÁREA NORMAL DE EDIÇÃO (ADMIN / OPERADOR) =====
    # =====================================================

    if request.method == "POST":

        novo_titulo = request.form["titulo"]
        nova_descricao = request.form["descricao"]
        novo_status = request.form["status"]

        titulo_antigo = chamado["titulo"]
        descricao_antiga = chamado["descricao"]
        status_antigo = chamado["status"]

        # Histórico — título
        if novo_titulo != titulo_antigo:
            execute_db(
                "INSERT INTO historico_chamados (chamado_id, usuario, acao, detalhes) VALUES (?, ?, ?, ?)",
                (chamado_id, session["usuario"], "Atualização",
                 f"Título alterado:\nANTES: {titulo_antigo}\nDEPOIS: {novo_titulo}")
            )

        # Histórico — descrição
        if nova_descricao != descricao_antiga:
            execute_db(
                "INSERT INTO historico_chamados (chamado_id, usuario, acao, detalhes) VALUES (?, ?, ?, ?)",
                (chamado_id, session["usuario"], "Atualização",
                 f"Descrição alterada:\n\nANTES:\n{descricao_antiga}\n\nDEPOIS:\n{nova_descricao}")
            )

        # Histórico — status
        if novo_status != status_antigo:
            execute_db(
                "INSERT INTO historico_chamados (chamado_id, usuario, acao, detalhes) VALUES (?, ?, ?, ?)",
                (chamado_id, session["usuario"], "Atualização",
                 f"Status alterado de '{status_antigo}' para '{novo_status}'")
            )

        # Atualização do chamado
        execute_db(
            "UPDATE chamados SET titulo=?, descricao=?, status=?, data_ultima_atualizacao=? WHERE id=?",
            (novo_titulo, nova_descricao, novo_status, datetime.now().isoformat(), chamado_id)
        )

        # Upload de anexo
        if "anexo" in request.files:
            file = request.files["anexo"]
            if file and allowed_file(file.filename):
                filename = secure_filename(file.filename)
                caminho = os.path.join(app.config['UPLOAD_FOLDER'], f"{chamado_id}_{filename}")
                file.save(caminho)
                execute_db(
                    "INSERT INTO anexos (chamado_id, nome_arquivo, caminho) VALUES (?, ?, ?)",
                    (chamado_id, filename, caminho)
                )

        flash("Chamado atualizado com sucesso!", "success")
        return redirect(url_for("editar_chamado", chamado_id=chamado_id))

    # GET — renderização normal
    anexos = [dict(a) for a in query_db("SELECT * FROM anexos WHERE chamado_id=?", (chamado_id,))]
    historico = [dict(h) for h in query_db(
        "SELECT * FROM historico_chamados WHERE chamado_id=? ORDER BY id DESC", (chamado_id,)
    )]

    return render_template("editar_chamado.html",
                           chamado=chamado,
                           anexos=anexos,
                           historico=historico)


    # =========================================
    # --------------- GET (TELA) --------------
    # =========================================

    anexos = [dict(a) for a in query_db("SELECT * FROM anexos WHERE chamado_id=?", (chamado_id,))]
    historico = [dict(h) for h in query_db(
        "SELECT * FROM historico_chamados WHERE chamado_id=? ORDER BY id DESC", (chamado_id,)
    )]

    return render_template("editar_chamado.html",
                           chamado=chamado,
                           anexos=anexos,
                           historico=historico)



@app.route("/download_anexo/<int:anexo_id>")
def download_anexo(anexo_id):
    anexo = query_db("SELECT * FROM anexos WHERE id = ?", (anexo_id,), one=True)
    if not anexo:
        flash("Anexo não encontrado.", "error")
        return redirect(url_for('chamados'))

    # Verifica permissão do chamado relacionado
    chamado = query_db("SELECT cliente FROM chamados WHERE id = ?", (anexo['chamado_id'],), one=True)
    if is_cliente() and chamado and chamado['cliente'] != session.get('usuario'):
        flash("Acesso negado ao anexo.", "error")
        return redirect(url_for('chamados'))

    # Extrai nome único do caminho
    unique_filename = os.path.basename(anexo['caminho'])
    try:
        return send_from_directory(app.config['UPLOAD_FOLDER'], unique_filename, as_attachment=True, download_name=anexo['nome_arquivo'])
    except FileNotFoundError:
        flash("Arquivo de anexo não encontrado no servidor.", "error")
        return redirect(url_for('editar_chamado', chamado_id=anexo['chamado_id']))


# ================= EMPRESAS =================
@app.route("/empresas")
def empresas():
    lista = query_db("SELECT * FROM empresas ORDER BY id DESC")
    return render_template("empresas.html", empresas=lista)

@app.route("/nova_empresa", methods=["GET", "POST"])
def nova_empresa():
    if request.method == "POST":
        nome = request.form.get("nome", "").strip()
        cnpj = request.form.get("cnpj", "").strip()
        status = request.form.get("status", "ativa").strip()
        execute_db("INSERT INTO empresas (nome, data_criacao, cnpj, status) VALUES (?, ?, ?, ?)",
                   (nome, datetime.now().isoformat(), cnpj or None, status))
        flash("Empresa criada com sucesso.", "success")
        return redirect(url_for("empresas"))
    return render_template("nova_empresa.html")

@app.route("/editar_empresa/<int:empresa_id>", methods=["GET", "POST"])
def editar_empresa(empresa_id):
    empresa = query_db("SELECT * FROM empresas WHERE id=?", (empresa_id,), one=True)
    if not empresa:
        flash("Empresa não encontrada.", "error")
        return redirect(url_for("empresas"))
    if request.method == "POST":
        nome = request.form.get("nome", "").strip()
        cnpj = request.form.get("cnpj", "").strip()
        status = request.form.get("status", empresa["status"]).strip()
        # Atualiza empresa
        execute_db("UPDATE empresas SET nome=?, cnpj=?, status=? WHERE id=?", (nome, cnpj or None, status, empresa_id))
        flash("Empresa atualizada.", "success")
        return redirect(url_for("empresas"))
    return render_template("editar_empresa.html", empresa=empresa)


# ================= USUÁRIOS (com empresa) =================
@app.route("/usuarios")
def usuarios():
    lista = query_db("SELECT * FROM usuarios ORDER BY id DESC")
    return render_template("usuarios.html", usuarios=lista)

@app.route("/novo_usuario", methods=["GET", "POST"])
def novo_usuario():
    empresas = [e['nome'] for e in query_db("SELECT nome FROM empresas ORDER BY nome")]
    if request.method == "POST":
        usuario = request.form.get("usuario", "").strip()
        senha = request.form.get("senha", "").strip()
        tipo = request.form.get("tipo", "").strip()
        status = request.form.get("status", "").strip()
        empresa = request.form.get("empresa", "").strip() or None

        if not usuario or not senha:
            flash("Usuário e senha obrigatórios.", "error")
            return redirect(url_for("novo_usuario"))

        senha_hash = hash_senha(senha)
        try:
            execute_db("INSERT INTO usuarios (usuario, senha, tipo, status, empresa, data_criacao) VALUES (?, ?, ?, ?, ?, ?)",
                       (usuario, senha_hash, tipo, status, empresa, datetime.now().isoformat()))
            flash("Usuário criado.", "success")
            return redirect(url_for("usuarios"))
        except sqlite3.IntegrityError:
            flash("Nome de usuário já existe.", "error")
            return redirect(url_for("novo_usuario"))
    return render_template("novo_usuario.html", empresas=empresas)

@app.route("/editar_usuario/<int:user_id>", methods=["GET", "POST"])
def editar_usuario(user_id):
    usuario = query_db("SELECT * FROM usuarios WHERE id=?", (user_id,), one=True)
    if not usuario:
        flash("Usuário não encontrado.", "error")
        return redirect(url_for("usuarios"))
    empresas = [e['nome'] for e in query_db("SELECT nome FROM empresas ORDER BY nome")]
    if request.method == "POST":
        novo = request.form.get("usuario", "").strip()
        tipo = request.form.get("tipo", "").strip()
        status = request.form.get("status", "").strip()
        empresa = request.form.get("empresa", "").strip() or None
        nova_senha = request.form.get("senha", "").strip()

        try:
            if nova_senha:
                senha_hash = hash_senha(nova_senha)
                execute_db("UPDATE usuarios SET usuario=?, tipo=?, status=?, empresa=?, senha=? WHERE id=?",
                           (novo, tipo, status, empresa, senha_hash, user_id))
            else:
                execute_db("UPDATE usuarios SET usuario=?, tipo=?, status=?, empresa=? WHERE id=?",
                           (novo, tipo, status, empresa, user_id))
            flash("Usuário atualizado.", "success")
            # Atualiza sessão se foi o próprio usuário
            if usuario['usuario'] == session.get('usuario'):
                session['usuario'] = novo
                session['usuario_tipo'] = tipo
                session['empresa'] = empresa
            return redirect(url_for("usuarios"))
        except sqlite3.IntegrityError:
            flash("Nome de usuário já em uso.", "error")
            return redirect(url_for("editar_usuario", user_id=user_id))
    return render_template("editar_usuario.html", usuario=usuario, empresas=empresas)


# ================= PERFIL E TROCAR SENHA =================
@app.route("/perfil")
def perfil():
    if "usuario" not in session:
        return redirect(url_for("login"))
    user = query_db("SELECT id, usuario, tipo, status, empresa FROM usuarios WHERE usuario=? COLLATE NOCASE", (session["usuario"],), one=True)
    return render_template("perfil.html", user=user)

@app.route("/trocar_senha", methods=["GET", "POST"])
def trocar_senha():
    if "usuario" not in session:
        return redirect(url_for("login"))
    if request.method == "POST":
        atual = request.form.get("senha_atual", "").strip()
        novo = request.form.get("senha_nova", "").strip()
        novo_confirm = request.form.get("senha_nova_conf", "").strip()

        user = query_db("SELECT * FROM usuarios WHERE usuario=? COLLATE NOCASE", (session["usuario"],), one=True)
        if not user:
            flash("Usuário não encontrado.", "error")
            return redirect(url_for("trocar_senha"))

        atual_hash = hash_senha(atual)
        if atual_hash != user["senha"]:
            flash("Senha atual incorreta.", "error")
            return redirect(url_for("trocar_senha"))
        if novo != novo_confirm:
            flash("Nova senha e confirmação não coincidem.", "error")
            return redirect(url_for("trocar_senha"))

        novo_hash = hash_senha(novo)
        execute_db("UPDATE usuarios SET senha=? WHERE id=?", (novo_hash, user["id"]))
        flash("Senha alterada com sucesso.", "success")
        return redirect(url_for("perfil"))

    return render_template("trocar_senha.html")


# ================= RELATÓRIOS =================
def fetch_chamados_filtered(data_inicio=None, data_fim=None, empresa=None, status=None):
    q = "SELECT c.* FROM chamados c"
    filters = []
    params = []
    if data_inicio:
        filters.append("data_abertura >= ?")
        params.append(data_inicio)
    if data_fim:
        filters.append("data_abertura <= ?")
        params.append(data_fim)
    if empresa:
        filters.append("cliente = ?")
        params.append(empresa)
    if status:
        filters.append("status = ?")
        params.append(status)
    if filters:
        q += " WHERE " + " AND ".join(filters)
    q += " ORDER BY data_abertura DESC"
    rows = query_db(q, tuple(params))
    return [dict(r) for r in rows]

@app.route("/api/charts/chamados")
def api_charts_chamados():
    contagens = query_db("SELECT status, COUNT(id) AS total FROM chamados GROUP BY status")
    return jsonify({"status_counts": [dict(x) for x in contagens]})

@app.route("/relatorios", methods=["GET", "POST"])
def relatorios():
    empresas_rows = query_db("SELECT nome FROM empresas ORDER BY nome")
    empresas = [e['nome'] for e in empresas_rows] if empresas_rows else []

    filtros = {'data_inicio': None, 'data_fim': None, 'empresa': None, 'status': None}
    dados = []
    preview = False

    form_data = request.values

    if any(form_data.get(k) for k in ['data_inicio', 'data_fim', 'empresa', 'status']):
        filtros['data_inicio'] = form_data.get("data_inicio") or None
        filtros['data_fim'] = form_data.get("data_fim") or None
        filtros['empresa'] = form_data.get("empresa") or None
        filtros['status'] = form_data.get("status") or None

        if is_cliente():
            filtros['empresa'] = session.get("usuario")

        dados = fetch_chamados_filtered(filtros['data_inicio'], filtros['data_fim'], filtros['empresa'], filtros['status'])
        preview = True

    return render_template("relatorios.html", preview=preview, dados=dados, empresas=empresas, filtros=filtros)

# ROTA PARA GERAR PDF (abre inline)
@app.route("/relatorios/export_pdf", methods=["GET"])
@login_required
def relatorios_export_pdf():
    data_inicio = request.values.get("data_inicio") or None
    data_fim = request.values.get("data_fim") or None
    empresa = request.values.get("empresa") or None
    status = request.values.get("status") or None

    if is_cliente():
        empresa = session.get("usuario")

    dados = fetch_chamados_filtered(data_inicio, data_fim, empresa, status)

    html = render_template("relatorios_pdf.html", dados=dados, filtros={
        "data_inicio": data_inicio,
        "data_fim": data_fim,
        "empresa": empresa,
        "status": status
    })
    return render_pdf(HTML(string=html))


@app.route("/relatorios/gerar_pdf", methods=["POST"])
def relatorios_gerar_pdf():
    data_inicio = request.form.get("data_inicio") or None
    data_fim = request.form.get("data_fim") or None
    empresa = request.form.get("empresa") or None
    status = request.form.get("status") or None
    titulo = request.form.get("titulo", "Relatório de Chamados")
    descricao = request.form.get("descricao", "Relatório gerado em " + datetime.now().strftime("%d/%m/%Y %H:%M"))

    if is_cliente():
        empresa = session.get("usuario")

    dados = fetch_chamados_filtered(data_inicio, data_fim, empresa, status)
    return jsonify({"dados": dados, "titulo": titulo, "descricao": descricao})

@app.route("/relatorios/export_xls", methods=["POST"])
def relatorios_export_xls():
    data_inicio = request.form.get("data_inicio") or None
    data_fim = request.form.get("data_fim") or None
    empresa = request.form.get("empresa") or None
    status = request.form.get("status") or None

    if is_cliente():
        empresa = session.get("usuario")

    dados = fetch_chamados_filtered(data_inicio, data_fim, empresa, status)
    return jsonify({"dados": dados})


# ================= DEBUG DB =================
@app.route("/test_db")
def test_db():
    try:
        usuarios = query_db("SELECT id, usuario, senha FROM usuarios")
        empresas = query_db("SELECT id, nome FROM empresas")
        resultado = "<h1>✅ Conexão OK</h1>"
        if not usuarios:
            resultado += "<p>🟡 Tabela 'usuarios' está vazia.</p>"
        else:
            resultado += "<h2>Usuários:</h2><table border='1'><tr><th>ID</th><th>Usuário</th><th>Senha (Hash)</th></tr>"
            for u in usuarios:
                 resultado += f"<tr><td>{u['id']}</td><td>{u['usuario']}</td><td>{u['senha']}</td></tr>"
            resultado += "</table>"
        if not empresas:
            resultado += "<p>🟡 Tabela 'empresas' está vazia.</p>"
        else:
            resultado += "<h2>Empresas:</h2><table border='1'><tr><th>ID</th><th>Nome</th></tr>"
            for e in empresas:
                 resultado += f"<tr><td>{e['id']}</td><td>{e['nome']}</td></tr>"
            resultado += "</table>"
        return resultado
    except Exception as e:
        return f"<h1>❌ ERRO DE CONEXÃO/QUERY:</h1><p>{str(e)}</p>"
@app.route("/fix_status")
def fix_status():
    try:
        db = get_db()

        # Normaliza tudo que contém "andamento"
        db.execute("""
            UPDATE chamados
            SET status = 'Em Andamento'
            WHERE LOWER(REPLACE(TRIM(status), '  ', ' ')) LIKE '%andamento%';
        """)

        # Normaliza tudo que contém "aberto"
        db.execute("""
            UPDATE chamados
            SET status = 'Aberto'
            WHERE LOWER(TRIM(status)) LIKE '%abert%';
        """)

        # Normaliza tudo que contém "fechado"
        db.execute("""
            UPDATE chamados
            SET status = 'Fechado'
            WHERE LOWER(TRIM(status)) LIKE '%fechad%';
        """)

        db.commit()

        return "<h1>✅ Status normalizados com sucesso!</h1><p>Recarregue o Dashboard.</p>"

    except Exception as e:
        return f"<h1>❌ Erro ao padronizar status:</h1><p>{str(e)}</p>"

@app.route("/avaliar/<int:chamado_id>", methods=["POST"])
def avaliar_chamado(chamado_id):
    if not is_cliente():
        return "Acesso negado", 403

    avaliacao = int(request.form.get("nota", 0))

    chamado = query_db("SELECT * FROM chamados WHERE id=?", (chamado_id,), one=True)

    if not chamado:
        return "Chamado não encontrado", 404

    if chamado["cliente"] != session.get("usuario"):
        return "Acesso negado", 403

    if chamado["status"] != "Fechado":
        flash("Você só pode avaliar chamados fechados.", "error")
        return redirect(url_for("editar_chamado", chamado_id=chamado_id))

    execute_db("UPDATE chamados SET avaliacao=? WHERE id=?", (avaliacao, chamado_id))

    flash("Avaliação registrada com sucesso!", "success")
    return redirect(url_for("editar_chamado", chamado_id=chamado_id))


# ================= EXECUÇÃO =================
if __name__ == "__main__":
    with app.app_context():
        init_db()
    app.run(debug=True, port=5000)
