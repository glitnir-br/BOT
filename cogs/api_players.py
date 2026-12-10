"""API interna de consulta dos jogadores cadastrados."""
import asyncio
from contextlib import closing
import hmac
import logging
import os
import sqlite3

from aiohttp import web
from discord.ext import commands

from cogs.lista_jogadores import DB_PATH

log = logging.getLogger(__name__)


def consultar(guild_id, servidor):
    with closing(sqlite3.connect(DB_PATH.resolve().as_uri() + "?mode=ro", uri=True, timeout=3)) as db:
        db.row_factory = sqlite3.Row
        rows = db.execute(
            "SELECT discord_id, steam_id, nickname, servidor FROM players "
            "WHERE guild_id=? AND servidor=? ORDER BY discord_id",
            (guild_id, servidor),
        ).fetchall()
        return [dict(row) for row in rows]


class ApiPlayers(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.runner = None

    async def cog_load(self):
        if os.getenv("PLAYERS_API_ENABLED", "false").strip().lower() != "true":
            return
        self.token = os.getenv("PLAYERS_API_TOKEN", "")
        self.guild_id = os.getenv("PLAYERS_API_GUILD_ID", "").strip()
        if len(self.token) < 32 or not self.token.isascii() or not self.guild_id.isdecimal():
            log.error("API de jogadores desativada: configure token ASCII de pelo menos 32 caracteres e ID da guild válido")
            return
        app = web.Application(client_max_size=1024)
        app.router.add_get("/v1/players", self.players, allow_head=False)
        self.runner = web.AppRunner(app, access_log=None)
        try:
            port = int(os.getenv("PLAYERS_API_PORT", "8080"))
            if not 1 <= port <= 65535:
                raise ValueError("porta inválida")
            await self.runner.setup()
            await web.TCPSite(self.runner, os.getenv("PLAYERS_API_HOST", "127.0.0.1"), port).start()
        except (OSError, ValueError) as erro:
            log.error("API de jogadores não iniciou: %s", erro)
            await self.runner.cleanup()
            self.runner = None
            return
        log.info("API de jogadores iniciada na porta %s", port)

    async def cog_unload(self):
        if self.runner:
            await self.runner.cleanup()

    async def players(self, request):
        headers = {"Cache-Control": "no-store"}
        auth = request.headers.get("Authorization", "")
        if not auth.isascii() or not hmac.compare_digest(auth, "Bearer " + self.token):
            return web.json_response({"error": "unauthorized"}, status=401, headers=headers)
        if set(request.query) != {"servidor"} or len(request.query.getall("servidor")) != 1:
            return web.json_response({"error": "invalid servidor"}, status=400, headers=headers)
        servidor = request.query["servidor"]
        if servidor not in ("server_1", "server_2"):
            return web.json_response({"error": "invalid servidor"}, status=400, headers=headers)
        try:
            jogadores = await asyncio.to_thread(consultar, self.guild_id, servidor)
        except (sqlite3.Error, OSError):
            log.exception("Falha na leitura do cadastro de jogadores")
            return web.json_response({"error": "database unavailable"}, status=503, headers=headers)
        return web.json_response({"guild_id": self.guild_id, "servidor": servidor, "players": jogadores}, headers=headers)


async def setup(bot):
    await bot.add_cog(ApiPlayers(bot))
