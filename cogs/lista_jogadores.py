import asyncio
from contextlib import closing
import json
import re
import sqlite3
from pathlib import Path

import discord
from discord.ext import commands

import config
from utils.armazenamento import DATA_DIR

DB_PATH = Path(DATA_DIR) / "players_whitelist.sqlite3"


def conectar():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DB_PATH)
    db.execute("CREATE TABLE IF NOT EXISTS players (guild_id TEXT NOT NULL, discord_id TEXT NOT NULL, steam_id TEXT NOT NULL, nickname TEXT NOT NULL, servidor TEXT NOT NULL, PRIMARY KEY (guild_id, discord_id, servidor))")
    db.execute("CREATE TABLE IF NOT EXISTS paineis (guild_id TEXT PRIMARY KEY, canal_id TEXT NOT NULL, mensagens TEXT NOT NULL)")
    db.commit()
    return db


class ConfirmarMovimentacao(discord.ui.View):
    def __init__(self, autor_id):
        super().__init__(timeout=60)
        self.autor_id = autor_id
        self.confirmado = False

    async def interaction_check(self, interaction):
        if interaction.user.id != self.autor_id or not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message("Apenas o administrador que iniciou o comando pode confirmar ou cancelar.", ephemeral=True)
            return False
        return True

    @discord.ui.button(label="Confirmar movimenta??o", style=discord.ButtonStyle.danger)
    async def confirmar(self, interaction, button):
        self.confirmado = True
        self.stop()
        await interaction.response.edit_message(content="Movimenta??o confirmada. Processando...", view=None)

    @discord.ui.button(label="Cancelar", style=discord.ButtonStyle.secondary)
    async def cancelar(self, interaction, button):
        self.stop()
        await interaction.response.edit_message(content="Movimenta??o cancelada. Nenhum registro foi alterado.", view=None)


class CadastroPlayerModal(discord.ui.Modal, title="Adicionar jogador à lista"):
    discord_id = discord.ui.TextInput(label="ID ou menção do jogador no Discord", max_length=30)
    steam_id = discord.ui.TextInput(label="SteamID64 (17 números)", min_length=17, max_length=17)
    nickname = discord.ui.TextInput(label="Nickname", max_length=100)
    servidor = discord.ui.TextInput(label="Servidor: server_1 ou server_2", max_length=8)

    async def on_submit(self, interaction):
        if not interaction.guild or not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message("Somente administradores podem cadastrar jogadores.", ephemeral=True)
            return
        match = re.fullmatch(r"(?:<@!?(\d{15,20})>|(\d{15,20}))", str(self.discord_id).strip())
        steam = str(self.steam_id).strip()
        nick = str(self.nickname).strip()
        servidor = str(self.servidor).strip().lower()
        if not match or not re.fullmatch(r"[0-9]{17}", steam) or not nick or servidor not in ("server_1", "server_2"):
            await interaction.response.send_message("Informe um ID ou menção válida, SteamID64 de 17 números, nickname e server_1 ou server_2.", ephemeral=True)
            return
        membro_id = int(match.group(1) or match.group(2))
        await interaction.response.defer(ephemeral=True)
        try:
            membro = interaction.guild.get_member(membro_id) or await interaction.guild.fetch_member(membro_id)
        except discord.NotFound:
            await interaction.followup.send("O jogador não foi encontrado neste servidor Discord.", ephemeral=True)
            return
        except discord.HTTPException:
            await interaction.followup.send("Não foi possível verificar o jogador no Discord. Tente novamente.", ephemeral=True)
            return
        cog = interaction.client.get_cog("ListaPlayers")
        if cog is None:
            await interaction.followup.send("O cadastro está indisponível.", ephemeral=True)
            return
        try:
            async with cog.lock:
                with closing(conectar()) as db, db:
                    db.execute("BEGIN IMMEDIATE")
                    existente = db.execute("SELECT discord_id FROM players WHERE guild_id=? AND ((servidor=? AND discord_id=?) OR (steam_id=? AND discord_id<>?))", (str(interaction.guild_id), servidor, str(membro.id), steam, str(membro.id))).fetchone()
                    if not existente:
                        db.execute("INSERT INTO players (guild_id, discord_id, steam_id, nickname, servidor) VALUES (?, ?, ?, ?, ?)", (str(interaction.guild_id), str(membro.id), steam, nick, servidor))
            if existente:
                await interaction.followup.send("Já existe um cadastro para esse Discord ou SteamID neste servidor. Nenhum registro foi alterado.", ephemeral=True)
                return
        except (sqlite3.Error, OSError) as erro:
            print(f"[Lista de players] Erro ao cadastrar: {erro}")
            await interaction.followup.send("Não foi possível salvar o cadastro. Consulte os logs.", ephemeral=True)
            return
        try:
            atualizado = await cog.atualizar_registrado(interaction.guild)
        except (discord.HTTPException, sqlite3.Error, OSError, ValueError) as erro:
            print(f"[Lista de players] Erro ao atualizar painel: {erro}")
            await interaction.followup.send("Jogador cadastrado, mas o painel não foi atualizado. Use `!lista_players`.", ephemeral=True)
            return
        aviso = "O painel foi atualizado." if atualizado else "Use `!lista_players` para publicar o painel."
        await interaction.followup.send(f"Jogador cadastrado em **{servidor}**. {aviso} A whitelist do jogo não foi alterada.", ephemeral=True)


class PainelCadastroPlayers(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Adicionar jogador", style=discord.ButtonStyle.primary, custom_id="players:cadastro_manual")
    async def adicionar(self, interaction, button):
        if not interaction.guild or not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message("Somente administradores podem cadastrar jogadores.", ephemeral=True)
            return
        await interaction.response.send_modal(CadastroPlayerModal())


class ListaPlayers(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.lock = asyncio.Lock()
        with closing(conectar()) as db, db:
            pass

    async def cog_load(self):
        self.bot.add_view(PainelCadastroPlayers())

    def registrar(self, guild_id, discord_id, steam_id, nickname, servidor):
        with closing(conectar()) as db, db:
            db.execute("INSERT INTO players (guild_id, discord_id, steam_id, nickname, servidor) VALUES (?, ?, ?, ?, ?) ON CONFLICT(guild_id, discord_id, servidor) DO UPDATE SET steam_id=excluded.steam_id, nickname=excluded.nickname", (str(guild_id), str(discord_id), steam_id, nickname, servidor))

    def montar_embeds(self, guild_id):
        with closing(conectar()) as db, db:
            registros = db.execute("SELECT discord_id, steam_id, nickname, servidor FROM players WHERE guild_id=? ORDER BY nickname COLLATE NOCASE, discord_id", (str(guild_id),)).fetchall()
        embeds = []
        for chave, nome in (("server_1", "Server 1"), ("server_2", "Server 2")):
            linhas = []
            for discord_id, steam_id, nickname, servidor in registros:
                if servidor == chave:
                    nick = discord.utils.escape_markdown(nickname) if nickname else "Não informado"
                    linhas.append(f"👤 <@{discord_id}> · **{nick}**\nSteamID: `{steam_id}`")
            grupos, atual = [], ""
            for linha in linhas:
                if len(atual) + len(linha) + 2 > 3800:
                    grupos.append(atual)
                    atual = ""
                atual += linha + "\n\n"
            if atual or not grupos:
                grupos.append(atual or "Nenhum jogador registrado.")
            for indice, texto in enumerate(grupos, 1):
                quantidade = len(linhas)
                titulo = f"📋 Jogadores — {nome} ({quantidade} {'jogador' if quantidade == 1 else 'jogadores'})"
                if len(grupos) > 1:
                    titulo += f" ({indice}/{len(grupos)})"
                embeds.append(discord.Embed(title=titulo, description=texto, color=config.COR_GLITNIR))
        return embeds

    async def publicar(self, guild, canal):
        with closing(conectar()) as db, db:
            registro = db.execute("SELECT canal_id, mensagens FROM paineis WHERE guild_id=?", (str(guild.id),)).fetchone()
        ids = json.loads(registro[1]) if registro and registro[0] == str(canal.id) else []
        embeds = self.montar_embeds(guild.id)
        novos = []
        for index, embed in enumerate(embeds):
            mensagem = None
            if index < len(ids):
                try:
                    mensagem = await canal.fetch_message(int(ids[index]))
                except discord.NotFound:
                    pass
            if mensagem:
                if mensagem.author.id != self.bot.user.id:
                    raise ValueError("A mensagem registrada não pertence ao bot")
                await mensagem.edit(embed=embed, allowed_mentions=discord.AllowedMentions.none())
            else:
                mensagem = await canal.send(embed=embed, allowed_mentions=discord.AllowedMentions.none())
            novos.append(mensagem.id)
            # Persiste cada mensagem para permitir recuperação se uma publicação falhar.
            with closing(conectar()) as db, db:
                db.execute("INSERT INTO paineis (guild_id, canal_id, mensagens) VALUES (?, ?, ?) ON CONFLICT(guild_id) DO UPDATE SET canal_id=excluded.canal_id, mensagens=excluded.mensagens", (str(guild.id), str(canal.id), json.dumps(novos + ids[index + 1:])))
        for mensagem_id in ids[len(embeds):]:
            try:
                mensagem = await canal.fetch_message(int(mensagem_id))
                if mensagem.author.id == self.bot.user.id:
                    await mensagem.delete()
            except discord.NotFound:
                pass
        with closing(conectar()) as db, db:
            db.execute("INSERT INTO paineis (guild_id, canal_id, mensagens) VALUES (?, ?, ?) ON CONFLICT(guild_id) DO UPDATE SET canal_id=excluded.canal_id, mensagens=excluded.mensagens", (str(guild.id), str(canal.id), json.dumps(novos)))

    async def atualizar_registrado(self, guild):
        async with self.lock:
            with closing(conectar()) as db, db:
                registro = db.execute("SELECT canal_id FROM paineis WHERE guild_id=?", (str(guild.id),)).fetchone()
            if not registro:
                return False
            if not config.CANAL_LISTA_PLAYERS_ID or int(registro[0]) != config.CANAL_LISTA_PLAYERS_ID:
                return False
            canal = guild.get_channel(config.CANAL_LISTA_PLAYERS_ID)
            if not canal:
                raise ValueError("Canal da lista não encontrado")
            await self.publicar(guild, canal)
            return True

    @commands.command(name="mover_players")
    @commands.guild_only()
    @commands.has_permissions(administrator=True)
    @commands.max_concurrency(1, per=commands.BucketType.guild)
    async def mover_players(self, ctx, origem: str, destino: str, alvo: str):
        """Move registros do painel: !mover_players server_1 server_2 @jogador ou todos."""
        origem, destino = origem.lower(), destino.lower()
        if origem not in ("server_1", "server_2") or destino not in ("server_1", "server_2") or origem == destino:
            await ctx.send("Informe servidores diferentes: `server_1` e `server_2`.")
            return
        discord_id = None
        if alvo.lower() != "todos":
            try:
                membro = await commands.MemberConverter().convert(ctx, alvo)
            except commands.BadArgument:
                await ctx.send("Informe uma men??o ou ID de jogador v?lido, ou `todos`.")
                return
            discord_id = str(membro.id)

        def consultar(db):
            sql = "SELECT discord_id, steam_id, nickname FROM players WHERE guild_id=? AND servidor=?"
            parametros = [str(ctx.guild.id), origem]
            if discord_id is not None:
                sql += " AND discord_id=?"
                parametros.append(discord_id)
            return db.execute(sql + " ORDER BY discord_id", parametros).fetchall()

        try:
            with closing(conectar()) as db:
                registros = consultar(db)
            if not registros:
                await ctx.send("Nenhum jogador correspondente foi encontrado na lista de origem.")
                return
            confirmacao = ConfirmarMovimentacao(ctx.author.id)
            mensagem = await ctx.send(
                f"Mover **{len(registros)}** jogador(es) de **{origem}** para **{destino}**? "
                "Se j? estiverem no destino, o registro existente ser? mantido. "
                "Isso altera apenas o painel, n?o as whitelists dos servidores. Confirme em at? 60 segundos.",
                view=confirmacao,
            )
            if await confirmacao.wait():
                await mensagem.edit(content="Confirma??o expirada. Nenhum registro foi alterado.", view=None)
                return
            if not confirmacao.confirmado:
                return
            async with self.lock:
                with closing(conectar()) as db, db:
                    db.execute("BEGIN IMMEDIATE")
                    if consultar(db) != registros:
                        await ctx.send("A lista de origem mudou durante a confirma??o. Execute o comando novamente.")
                        return
                    for jogador_id, steam_id, nickname in registros:
                        db.execute("INSERT INTO players (guild_id, discord_id, steam_id, nickname, servidor) VALUES (?, ?, ?, ?, ?) ON CONFLICT (guild_id, discord_id, servidor) DO NOTHING",
                                   (str(ctx.guild.id), jogador_id, steam_id, nickname, destino))
                        db.execute("DELETE FROM players WHERE guild_id=? AND discord_id=? AND servidor=?",
                                   (str(ctx.guild.id), jogador_id, origem))
            try:
                atualizado = await self.atualizar_registrado(ctx.guild)
            except (discord.HTTPException, sqlite3.Error, OSError, ValueError) as erro:
                print(f"[Lista de players] Erro ao atualizar painel: {erro}")
                await ctx.send(f"**{len(registros)}** jogador(es) movido(s), mas n?o foi poss?vel atualizar o painel. Use `!lista_players`.")
                return
            aviso = "Painel atualizado." if atualizado else "Use `!lista_players` para publicar o painel."
            await ctx.send(f"**{len(registros)}** jogador(es) movido(s) de **{origem}** para **{destino}**. {aviso}")
        except (sqlite3.Error, OSError) as erro:
            print(f"[Lista de players] Erro ao mover jogadores: {erro}")
            await ctx.send("N?o foi poss?vel mover os jogadores. Verifique o armazenamento e os logs.")

    @commands.command(name="adicionar_player")
    @commands.guild_only()
    @commands.has_permissions(administrator=True)
    async def adicionar_player(self, ctx, membro: discord.Member, steam_id: str, servidor: str, *, nickname: str):
        """Adiciona um jogador: !adicionar_player @jogador SteamID server_1 Nickname."""
        servidor = servidor.lower()
        nickname = nickname.strip()
        if not re.fullmatch(r"[0-9]{17}", steam_id) or servidor not in ("server_1", "server_2") or not nickname or len(nickname) > 100:
            await ctx.send("Informe uma SteamID64 de 17 números, `server_1` ou `server_2` e um nickname de até 100 caracteres.")
            return
        try:
            async with self.lock:
                with closing(conectar()) as db, db:
                    db.execute("BEGIN IMMEDIATE")
                    existente = db.execute("SELECT discord_id FROM players WHERE guild_id=? AND ((servidor=? AND discord_id=?) OR (steam_id=? AND discord_id<>?))", (str(ctx.guild.id), servidor, str(membro.id), steam_id, str(membro.id))).fetchone()
                    if not existente:
                        db.execute("INSERT INTO players (guild_id, discord_id, steam_id, nickname, servidor) VALUES (?, ?, ?, ?, ?)", (str(ctx.guild.id), str(membro.id), steam_id, nickname, servidor))
            if existente:
                await ctx.send("Já existe um cadastro para esse Discord no servidor escolhido ou para essa SteamID em outro Discord. Nenhum registro foi alterado.")
                return
            try:
                atualizado = await self.atualizar_registrado(ctx.guild)
            except (discord.HTTPException, sqlite3.Error, OSError, ValueError) as erro:
                print(f"[Lista de players] Erro ao atualizar painel: {erro}")
                await ctx.send("Jogador cadastrado, mas o painel não foi atualizado. Use `!lista_players`.")
                return
            aviso = "O painel foi atualizado." if atualizado else "Use `!lista_players` para publicar o painel."
            await ctx.send(f"Jogador cadastrado em **{servidor}**. {aviso} A whitelist do jogo não foi alterada.")
        except (sqlite3.Error, OSError) as erro:
            print(f"[Lista de players] Erro ao cadastrar: {erro}")
            await ctx.send("Não foi possível salvar o cadastro. Consulte os logs.")

    @commands.command(name="painel_cadastro_players")
    @commands.guild_only()
    @commands.has_permissions(administrator=True)
    async def painel_cadastro_players(self, ctx):
        """Publica neste canal o painel de cadastro manual de jogadores."""
        embed = discord.Embed(title="Cadastro manual de jogadores", description="Administradores podem adicionar jogadores à lista usando o botão abaixo. O cadastro não altera a whitelist do jogo.", color=config.COR_GLITNIR)
        await ctx.send(embed=embed, view=PainelCadastroPlayers())

    @commands.command(name="lista_players")
    @commands.guild_only()
    @commands.has_permissions(administrator=True)
    async def lista_players(self, ctx):
        """Publica ou atualiza a lista de jogadores no canal configurado."""
        canal = ctx.guild.get_channel(config.CANAL_LISTA_PLAYERS_ID)
        if not canal or not hasattr(canal, "send"):
            await ctx.send("Canal da lista não encontrado. Verifique CANAL_LISTA_PLAYERS_ID.")
            return
        async with self.lock:
            try:
                await self.publicar(ctx.guild, canal)
            except (discord.HTTPException, sqlite3.Error, OSError, ValueError) as erro:
                print(f"[Lista de players] Erro: {erro}")
                await ctx.send("Não foi possível publicar a lista. Verifique permissões, armazenamento e logs.")
                return
        await ctx.send(f"Lista atualizada em {canal.mention}. Esse canal receberá as próximas atualizações.", delete_after=15)


async def setup(bot):
    await bot.add_cog(ListaPlayers(bot))
