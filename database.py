import os
from pathlib import Path

from pymongo import MongoClient
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent / ".env")

MONGO_URI = os.getenv("MONGO_URI")
DB_NAME = os.getenv("DB_NAME", "callmed")

if not MONGO_URI:
    raise RuntimeError("MONGO_URI não definida. Crie um arquivo .env com MONGO_URI=...")

client = MongoClient(MONGO_URI)
db = client[DB_NAME]

# Coleções expostas para o resto do projeto
usuarios = db["usuarios"]
pacientes = db["pacientes"]
medicos = db["medicos"]
clinicas = db["clinicas"]
especialidades = db["especialidades"]
agendamentos = db["agendamentos"]
configuracoes = db["configuracoes"]
configuracoes_usuario = db["configuracoes_usuario"]
logs = db["logs"]
triagens = db["triagens"]
notificacoes = db["notificacoes"]
disponibilidades = db["disponibilidades"]
