from decimal import Decimal
import os
from flask import Flask, render_template, request, redirect, url_for, flash, session
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import select
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "dev-change-me")
app.config["SQLALCHEMY_DATABASE_URI"] = os.getenv(
    "DATABASE_URL", "postgresql+psycopg://postgres:postgres@localhost:5432/ecommerce"
)
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False 

db = SQLAlchemy(app)

class Cliente(db.Model):
    __tablename__ = "clientes"
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(160), unique=True, nullable=False, index=True)
    senha_hash = db.Column(db.String(255), nullable=False)
    pedidos = db.relationship("Pedido", back_populates="cliente")

class Categoria(db.Model):
    __tablename__ = "categorias"
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(80), unique=True, nullable=False)
    produtos = db.relationship("Produto", back_populates="categoria")

class Produto(db.Model):
    __tablename__ = "produtos"
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(140), nullable=False, index=True)
    descricao = db.Column(db.Text)
    preco = db.Column(db.Numeric(10, 2), nullable=False)
    estoque = db.Column(db.Integer, nullable=False, default=0)
    sku = db.Column(db.String(40), unique=True, nullable=False)
    ativo = db.Column(db.Boolean, nullable=False, default=True)
    atualizado_em = db.Column(db.DateTime(timezone=True), nullable=False, server_default=db.func.now(),onupdate=db.func.now())
    categoria_id = db.Column(db.Integer, db.ForeignKey("categorias.id"), nullable=False)
    categoria = db.relationship("Categoria", back_populates="produtos")

class Pedido(db.Model):
    __tablename__ = "pedidos"
    id = db.Column(db.Integer, primary_key=True)
    status = db.Column(db.String(30), nullable=False, default="CRIADO")
    total = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    cliente_id = db.Column(db.Integer, db.ForeignKey("clientes.id"), nullable=False)
    cliente = db.relationship("Cliente", back_populates="pedidos")
    itens = db.relationship("ItemPedido", back_populates="pedido", cascade="all, delete-orphan")

class ItemPedido(db.Model):
    __tablename__ = "itens_pedido"
    id = db.Column(db.Integer, primary_key=True)
    quantidade = db.Column(db.Integer, nullable=False)
    preco_unitario = db.Column(db.Numeric(10, 2), nullable=False)
    pedido_id = db.Column(db.Integer, db.ForeignKey("pedidos.id"), nullable=False)
    produto_id = db.Column(db.Integer, db.ForeignKey("produtos.id"), nullable=False)
    pedido = db.relationship("Pedido", back_populates="itens")
    produto = db.relationship("Produto")

@app.route("/")
def catalogo():
    produtos = db.session.scalars(select(Produto).where(Produto.ativo.is_(True)).order_by(Produto.nome)).all()
    return render_template("catalogo.html", produtos=produtos)

@app.post("/carrinho/adicionar/<int:produto_id>")
def adicionar_carrinho(produto_id: int):
    produto = db.session.get(Produto, produto_id)
    if not produto or not produto.ativo or produto.estoque <= 0:
        flash("Produto indisponível.", "erro")
        return redirect(url_for("catalogo"))
    carrinho = session.get("carrinho", {})
    carrinho[str(produto_id)] = carrinho.get(str(produto_id), 0) + 1
    session["carrinho"] = carrinho
    flash("Produto adicionado ao carrinho.", "sucesso")
    return redirect(url_for("catalogo"))

@app.route("/admin/produtos")
def admin_produtos():
    produtos = db.session.scalars(
        select(Produto).order_by(Produto.nome)
    ).all()

    return render_template(
        "admin_produtos.html",
        produtos=produtos
    )

@app.route("/admin/produtos/novo", methods=["GET", "POST"])
def novo_produto():
    categorias = db.session.scalars(
        select(Categoria).order_by(Categoria.nome)
    ).all()

    if request.method == "POST":
        nome = request.form.get("nome", "").strip()
        descricao = request.form.get("descricao", "").strip()
        sku = request.form.get("sku", "").strip().upper()

        try:
            preco = Decimal(request.form.get("preco", ""))
            estoque = int(request.form.get("estoque", ""))
            categoria_id = int(request.form.get("categoria_id", ""))
        except (ValueError, ArithmeticError):
            flash("Preço, estoque ou categoria inválidos.", "erro")
            return redirect(url_for("novo_produto"))

        if not nome or not sku or preco < 0 or estoque < 0:
            flash("Preencha os dados corretamente.", "erro")
            return redirect(url_for("novo_produto"))

        categoria = db.session.get(Categoria, categoria_id)
        if not categoria:
            flash("Categoria inválida.", "erro")
            return redirect(url_for("novo_produto"))

        sku_existente = db.session.scalar(
            select(Produto).where(Produto.sku == sku)
        )

        if sku_existente:
            flash("Já existe um produto com esse SKU.", "erro")
            return redirect(url_for("novo_produto"))

        produto = Produto(
            nome=nome,
            descricao=descricao,
            preco=preco,
            estoque=estoque,
            sku=sku,
            ativo=True,
            categoria_id=categoria_id
        )

        db.session.add(produto)
        db.session.commit()

        flash("Produto cadastrado com sucesso.", "sucesso")
        return redirect(url_for("admin_produtos"))

    return render_template(
        "produto_form.html",
        produto=None,
        categorias=categorias
    )

@app.route("/admin/produtos/<int:produto_id>/editar", methods=["GET", "POST"])
def editar_produto(produto_id):
    produto = db.session.get(Produto, produto_id)

    if not produto:
        flash("Produto não encontrado.", "erro")
        return redirect(url_for("admin_produtos"))

    categorias = db.session.scalars(
        select(Categoria).order_by(Categoria.nome)
    ).all()

    if request.method == "POST":
        nome = request.form.get("nome", "").strip()
        descricao = request.form.get("descricao", "").strip()
        sku = request.form.get("sku", "").strip().upper()

        try:
            preco = Decimal(request.form.get("preco", ""))
            estoque = int(request.form.get("estoque", ""))
            categoria_id = int(request.form.get("categoria_id", ""))
        except (ValueError, ArithmeticError):
            flash("Preço, estoque ou categoria inválidos.", "erro")
            return redirect(url_for("editar_produto", produto_id=produto.id))

        if not nome or not sku or preco < 0 or estoque < 0:
            flash("Preencha os dados corretamente.", "erro")
            return redirect(url_for("editar_produto", produto_id=produto.id))

        categoria = db.session.get(Categoria, categoria_id)
        if not categoria:
            flash("Categoria inválida.", "erro")
            return redirect(url_for("editar_produto", produto_id=produto.id))

        sku_existente = db.session.scalar(
            select(Produto).where(
                Produto.sku == sku,
                Produto.id != produto.id
            )
        )

        if sku_existente:
            flash("Já existe outro produto com esse SKU.", "erro")
            return redirect(url_for("editar_produto", produto_id=produto.id))

        produto.nome = nome
        produto.descricao = descricao
        produto.preco = preco
        produto.estoque = estoque
        produto.sku = sku
        produto.categoria_id = categoria_id

        db.session.commit()

        flash("Produto atualizado com sucesso.", "sucesso")
        return redirect(url_for("admin_produtos"))

    return render_template(
        "produto_form.html",
        produto=produto,
        categorias=categorias
    )

@app.post("/admin/produtos/<int:produto_id>/alternar")
def alternar_produto(produto_id):
    produto = db.session.get(Produto, produto_id)

    if not produto:
        flash("Produto não encontrado.", "erro")
        return redirect(url_for("admin_produtos"))

    produto.ativo = not produto.ativo
    db.session.commit()

    if produto.ativo:
        flash("Produto ativado com sucesso.", "sucesso")
    else:
        flash("Produto desativado com sucesso.", "sucesso")

    return redirect(url_for("admin_produtos"))

@app.route("/admin/categorias")
def admin_categorias():
    categorias = db.session.scalars(
        select(Categoria).order_by(Categoria.nome)
    ).all()

    return render_template(
        "admin_categorias.html",
        categorias=categorias
    )

@app.route("/admin/categorias/nova", methods=["GET", "POST"])
def nova_categoria():
    if request.method == "POST":
        nome = request.form.get("nome", "").strip()

        if not nome:
            flash("Informe o nome da categoria.", "erro")
            return redirect(url_for("nova_categoria"))

        categoria_existente = db.session.scalar(
            select(Categoria).where(Categoria.nome == nome)
        )

        if categoria_existente:
            flash("Já existe uma categoria com esse nome.", "erro")
            return redirect(url_for("nova_categoria"))

        categoria = Categoria(nome=nome)

        db.session.add(categoria)
        db.session.commit()

        flash("Categoria cadastrada com sucesso.", "sucesso")
        return redirect(url_for("admin_categorias"))

    return render_template("categoria_form.html")

@app.route("/admin/categorias/<int:categoria_id>/editar", methods=["GET", "POST"])
def editar_categoria(categoria_id):
    categoria = db.session.get(Categoria, categoria_id)

    if not categoria:
        flash("Categoria não encontrada.", "erro")
        return redirect(url_for("admin_categorias"))

    if request.method == "POST":
        nome = request.form.get("nome", "").strip()

        if not nome:
            flash("Informe o nome da categoria.", "erro")
            return redirect(
                url_for("editar_categoria", categoria_id=categoria.id)
            )

        categoria_existente = db.session.scalar(
            select(Categoria).where(
                Categoria.nome == nome,
                Categoria.id != categoria.id
            )
        )

        if categoria_existente:
            flash("Já existe outra categoria com esse nome.", "erro")
            return redirect(
                url_for("editar_categoria", categoria_id=categoria.id)
            )

        categoria.nome = nome
        db.session.commit()

        flash("Categoria atualizada com sucesso.", "sucesso")
        return redirect(url_for("admin_categorias"))

    return render_template(
        "categoria_form.html",
        categoria=categoria
    )

@app.route("/carrinho")
def ver_carrinho():
    carrinho = session.get("carrinho", {})
    itens, total = [], Decimal("0.00")
    for produto_id, quantidade in carrinho.items():
        produto = db.session.get(Produto, int(produto_id))
        if produto:
            subtotal = produto.preco * quantidade
            itens.append({"produto": produto, "quantidade": quantidade, "subtotal": subtotal})
            total += subtotal
    return render_template("carrinho.html", itens=itens, total=total)

@app.post("/checkout")
def checkout():
    carrinho = session.get("carrinho", {})
    if not carrinho:
        flash("Carrinho vazio.", "erro")
        return redirect(url_for("catalogo"))

    cliente = db.session.scalar(select(Cliente).where(Cliente.email == "aluno@facamp.br"))
    if not cliente:
        cliente = Cliente(nome="Aluno FACAMP", email="aluno@facamp.br", senha_hash=generate_password_hash("facamp123"))
        db.session.add(cliente)
        db.session.flush()

    pedido = Pedido(cliente=cliente, status="CRIADO", total=Decimal("0.00"))
    db.session.add(pedido)
    total = Decimal("0.00")

    try:
        for produto_id, quantidade in carrinho.items():
            produto = db.session.get(Produto, int(produto_id))
            if not produto or produto.estoque < quantidade:
                raise ValueError(f"Estoque insuficiente para {produto.nome if produto else produto_id}")
            produto.estoque -= quantidade
            item = ItemPedido(pedido=pedido, produto=produto, quantidade=quantidade, preco_unitario=produto.preco)
            db.session.add(item)
            total += produto.preco * quantidade
        pedido.total = total
        db.session.commit()
        session["carrinho"] = {}
        flash(f"Pedido #{pedido.id} criado com sucesso.", "sucesso")
        return redirect(url_for("catalogo"))
    except Exception as exc:
        db.session.rollback()
        flash(str(exc), "erro")
        return redirect(url_for("ver_carrinho"))

@app.cli.command("init-db")
def init_db():
    db.create_all()
    if not db.session.scalar(select(Categoria).limit(1)):
        categoria = Categoria(nome="Tecnologia")
        db.session.add(categoria)
        db.session.add_all([
            Produto(nome="Teclado Mecânico", descricao="Switches táteis", preco=Decimal("299.90"), estoque=20, sku="TEC-001", ativo=True, categoria=categoria),
            Produto(nome="Mouse Sem Fio", descricao="Sensor óptico", preco=Decimal("149.90"), estoque=35, sku="TEC-002", ativo=True, categoria=categoria),
            Produto(nome="Monitor 24 polegadas", descricao="Painel IPS", preco=Decimal("999.00"), estoque=12, sku="TEC-003", ativo=True, categoria=categoria),
        ])
        db.session.commit()
    print("Banco inicializado.")

if __name__ == "__main__":
    app.run(debug=True)
