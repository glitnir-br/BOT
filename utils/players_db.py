"""Acesso ao cadastro de jogadores no PostgreSQL."""
import os

import psycopg


def conectar():
    url = os.getenv("PLAYERS_DATABASE_URL", "").strip()
    if not url:
        raise ValueError("PLAYERS_DATABASE_URL não configurada")
    return psycopg.connect(url, connect_timeout=5)


def criar_tabelas(db):
    db.execute("CREATE TABLE IF NOT EXISTS players (guild_id TEXT NOT NULL, discord_id TEXT NOT NULL, steam_id TEXT NOT NULL, nickname TEXT NOT NULL, servidor TEXT NOT NULL, PRIMARY KEY (guild_id, discord_id, servidor))")
    db.execute("CREATE TABLE IF NOT EXISTS paineis (guild_id TEXT PRIMARY KEY, canal_id TEXT NOT NULL, mensagens TEXT NOT NULL)")
    db.execute("CREATE TABLE IF NOT EXISTS players_migracoes (nome TEXT PRIMARY KEY)")
