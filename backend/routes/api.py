import psycopg, logging
from flask import Blueprint, jsonify, request as req
from db import get_connection
from psycopg.rows import dict_row
from limitador import limitar_concorrencia

api = Blueprint("api", __name__, url_prefix="/api")

@api.route("/servidores", methods=['GET'])
@limitar_concorrencia
def search():
    def safe_cast(param, tipo, default):
        try:
            return tipo(param)
        except:
            return default
        
    nome = req.args.get("nome", None)
    cargo = req.args.get("cargo", None)
    uf = req.args.get("uf", None)
    orgao = req.args.get("orgao", None)
    modo_similar = (req.args.get("similar") or "").lower() in ("true", "1")
    limite = safe_cast(req.args.get("limit"), int, 100)
    pagina = safe_cast(req.args.get("page"), int, 1)
    limite = max(1, min(limite, 100))
    pagina = max(1, pagina)
    
    combinacoes = []
    parametros = []

    operador = "ILIKE unaccent(%s)" if modo_similar else "= %s"
    for coluna, valor in (("nome", nome), ("cargo", cargo), ("orgao", orgao)):
        if valor:
            combinacoes.append(f"{coluna} {operador}")
            parametros.append(valor)
    if uf:
        combinacoes.append("uf = %s")
        parametros.append(uf.upper())

    query = "SELECT nome, cpf, cargo, uf, orgao, remuneracao FROM servidores_busca"

    where = ""
    if combinacoes:
        where = " WHERE " + " AND ".join(combinacoes)
        query += where

    try:
        result = []
        with get_connection() as conn:
            cur = conn.cursor(row_factory=dict_row)

            total_query = "SELECT COUNT(*) AS total FROM servidores_busca" + where
            cur.execute(total_query, parametros)
            total = cur.fetchone()["total"]

            parametros.append(limite)
            parametros.append((pagina - 1) * limite)
            query += " ORDER BY nome, fonte, cpf, cargo, orgao, uf, remuneracao LIMIT %s OFFSET %s"
            cur.execute(query, parametros)
            result = cur.fetchall()
            
        return jsonify(total=total, data=result)

    except psycopg.Error as e:
        logging.error("Busca de servidores falhou: %s", e)
        return jsonify({"status": "error","message": "Erro ao consultar banco!"}), 503




