# main.py (Serviço de Webhook)

import os
import uuid
from flask import Flask, request, jsonify
from sqlalchemy import create_engine, text

# Cria a aplicação Flask. O Gunicorn vai encontrá-la.
app = Flask(__name__)

# --- Configuração do Banco de Dados ---
db_url = os.environ.get("DATABASE_URL")
if not db_url:
    # Se o banco não estiver configurado, o serviço não pode funcionar.
    # Usamos print() para logar o erro no Render.
    print("ERRO CRÍTICO: A variável de ambiente 'DATABASE_URL' não foi encontrada.")
    engine = None
else:
    if db_url.startswith("postgres://"):
        db_url = db_url.replace("postgres://", "postgresql://", 1)
    engine = create_engine(db_url)

# --- Endpoint de Verificação (para sabermos que o serviço está no ar) ---
@app.route('/')
def index():
    return "Serviço de Webhook do AgencyOS está no ar.", 200

# --- Endpoint do Webhook (O Coração do Serviço) ---
@app.route('/webhook/umbler', methods=['POST'])
def umbler_webhook():
    if not engine:
        print("ERRO NO WEBHOOK: Conexão com o banco de dados não está disponível.")
        return jsonify({"status": "error", "message": "Configuração interna do servidor incompleta"}), 500

    data = request.get_json()
    if not data:
        print("AVISO NO WEBHOOK: Requisição recebida sem corpo JSON.")
        return jsonify({"status": "error", "message": "Nenhum dado recebido"}), 400

    # --- LÓGICA DA AUTOMAÇÃO ---
    # Ajuste os nomes dos campos conforme a documentação da Umbler!
    numero_cliente = data.get('sender', {}).get('phone')
    primeira_mensagem = data.get('message', {}).get('body')
    nome_cliente = data.get('sender', {}).get('name')

    if not numero_cliente or not primeira_mensagem:
        print(f"AVISO NO WEBHOOK: Dados essenciais ausentes. Recebido: {data}")
        return jsonify({"status": "error", "message": "Dados essenciais (telefone/mensagem) ausentes"}), 400

    try:
        with engine.connect() as connection:
            # 1. O cliente já existe? (Verifica pelo telefone)
            query_cliente = text("SELECT id FROM clientes WHERE telefone = :telefone")
            resultado = connection.execute(query_cliente, {"telefone": numero_cliente}).fetchone()
            
            cliente_id = None
            if resultado:
                cliente_id = resultado[0]
                print(f"INFO: Cliente encontrado com telefone {numero_cliente}.")
            else:
                # Cliente NÃO encontrado. Criar um novo.
                novo_id_cliente = uuid.uuid4()
                adscode = "WPP" + str(uuid.uuid4())[:5].upper()
                nome_empresa = f"Lead WhatsApp ({nome_cliente or numero_cliente})"
                
                insert_cliente = text("INSERT INTO clientes (id, adscode, nome_empresa, nome_contato, telefone) VALUES (:id, :adscode, :nome_empresa, :nome_contato, :telefone)")
                connection.execute(insert_cliente, {"id": novo_id_cliente, "adscode": adscode, "nome_empresa": nome_empresa, "nome_contato": nome_cliente or "Não informado", "telefone": numero_cliente})
                cliente_id = novo_id_cliente
                print(f"INFO: Novo cliente criado para o telefone {numero_cliente}.")

            # 2. Criar o atendimento
            insert_atendimento = text("INSERT INTO atendimentos (id, cliente_id, descricao, responsavel, status) VALUES (:id, :cliente_id, :descricao, :responsavel, :status)")
            connection.execute(insert_atendimento, {"id": uuid.uuid4(), "cliente_id": cliente_id, "descricao": f"Primeira mensagem: '{primeira_mensagem}'", "responsavel": "Não Atribuído", "status": "Aberto"})
            
            connection.commit()
            print(f"SUCESSO: Atendimento criado para o cliente {cliente_id}.")

    except Exception as e:
        print(f"ERRO CRÍTICO NO WEBHOOK: {e}")
        return jsonify({"status": "error", "message": "Erro interno do servidor ao processar os dados"}), 500

    return jsonify({"status": "success", "message": "Atendimento criado"}), 200
