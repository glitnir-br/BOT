"""Copia o cadastro SQLite para um PostgreSQL vazio, com o bot desligado."""
import argparse
from contextlib import closing
from pathlib import Path
import sqlite3

from dotenv import load_dotenv

from utils.players_db import conectar, criar_tabelas


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sqlite", default="data/players_whitelist.sqlite3", help="Caminho do banco SQLite de origem")
    args = parser.parse_args()
    load_dotenv()
    origem = Path(args.sqlite).resolve()
    if not origem.is_file():
        raise SystemExit("Banco SQLite de origem não encontrado. Nenhum dado foi migrado.")
    with closing(sqlite3.connect(origem.as_uri() + "?mode=ro", uri=True)) as sqlite:
        sqlite.execute("BEGIN")
        players = sqlite.execute("SELECT guild_id, discord_id, steam_id, nickname, servidor FROM players").fetchall()
        paineis = sqlite.execute("SELECT guild_id, canal_id, mensagens FROM paineis").fetchall()
    with closing(conectar()) as db, db:
        criar_tabelas(db)
        db.execute("LOCK TABLE players, paineis IN ACCESS EXCLUSIVE MODE")
        if db.execute("SELECT EXISTS (SELECT 1 FROM players) OR EXISTS (SELECT 1 FROM paineis)").fetchone()[0]:
            raise RuntimeError("Destino não está vazio; migração cancelada sem alterações.")
        with db.cursor() as cursor:
            cursor.executemany("INSERT INTO players (guild_id, discord_id, steam_id, nickname, servidor) VALUES (%s, %s, %s, %s, %s)", players)
            cursor.executemany("INSERT INTO paineis (guild_id, canal_id, mensagens) VALUES (%s, %s, %s)", paineis)
        contagem = db.execute("SELECT (SELECT count(*) FROM players), (SELECT count(*) FROM paineis)").fetchone()
        if contagem != (len(players), len(paineis)):
            raise RuntimeError("Contagens divergentes; migração cancelada sem alterações.")
        db.execute("INSERT INTO players_migracoes (nome) VALUES ('sqlite_inicial') ON CONFLICT DO NOTHING")
    print(f"Migração concluída: {len(players)} jogadores e {len(paineis)} painéis. SQLite original preservado.")


if __name__ == "__main__":
    main()
