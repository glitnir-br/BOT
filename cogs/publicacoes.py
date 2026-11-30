from discord.ext import commands
import discord
from pathlib import Path

import config

WEBHOOK_TEXTO_ID = 1502437188221141012
CANAL_WEBHOOK_TEXTO_ID = 1502437129572192266


class Texto(commands.Cog):
    """Comando genérico pra postar qualquer texto como embed"""

    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.webhook_id != WEBHOOK_TEXTO_ID or message.channel.id != CANAL_WEBHOOK_TEXTO_ID:
            return
        partes = message.content.split(maxsplit=1)
        if len(partes) != 2 or partes[0] not in ("!text", "!texteveryone"):
            return
        embed = discord.Embed(description=partes[1], color=config.COR_GLITNIR)
        mencionar_todos = partes[0] == "!texteveryone"
        await message.channel.send(
            content="@everyone" if mencionar_todos else None, embed=embed,
            allowed_mentions=discord.AllowedMentions(everyone=mencionar_todos, users=False, roles=False),
        )
        try:
            await message.delete()
        except discord.HTTPException as erro:
            print(f"Não consegui apagar a mensagem do webhook: {erro}")

    @commands.command(name="regras")
    @commands.guild_only()
    @commands.has_permissions(administrator=True)
    async def regras(self, ctx: commands.Context):
        """Publica o códice no canal em que o comando for executado."""
        arquivo = Path(__file__).resolve().parent.parent / "regras" / "codice.md"
        try:
            texto = arquivo.read_text(encoding="utf-8-sig")
            secoes = [secao.strip() for secao in texto.split("\n# ")]
            secoes[0] = secoes[0].removeprefix("# ")
            embeds = []
            for secao in secoes:
                titulo, descricao = secao.split("\n", 1)
                if not titulo.strip() or len(titulo) > 256 or len(descricao.strip()) > 4096:
                    raise ValueError("Seção com título ou texto fora dos limites do Discord")
                embeds.append(discord.Embed(title=titulo, description=descricao.strip(), color=config.COR_GLITNIR))
        except (OSError, ValueError, IndexError) as erro:
            print(f"[Regras] Não foi possível preparar o códice: {erro}")
            await ctx.send("Não foi possível publicar as regras. Verifique o arquivo do códice.")
            return
        for embed in embeds:
            await ctx.send(embed=embed, allowed_mentions=discord.AllowedMentions.none())

    @commands.command(name="text")
    @commands.has_permissions(administrator=True)
    async def text(self, ctx: commands.Context, *, conteudo: str = None):
        """Posta o texto (e imagem anexada, se tiver) como embed. Ex: !text Qualquer coisa aqui"""
        await self.publicar_texto(ctx, conteudo)

    @commands.command(name="texteveryone")
    @commands.has_permissions(administrator=True)
    async def texteveryone(self, ctx: commands.Context, *, conteudo: str = None):
        """Publica um card mencionando @everyone. Ex: !texteveryone Aviso"""
        await self.publicar_texto(ctx, conteudo, mencionar_todos=True)

    async def publicar_texto(self, ctx, conteudo, mencionar_todos=False):
        imagem_anexada = None
        for anexo in ctx.message.attachments:
            if anexo.content_type and anexo.content_type.startswith("image/"):
                imagem_anexada = anexo
                break

        if not conteudo and not imagem_anexada:
            await ctx.send(
                "Escreve ou cola o texto (ou anexa uma imagem) depois do comando! "
                f"Ex: `!{ctx.command.name} Sua mensagem aqui`",
                delete_after=10,
            )
            return

        if conteudo:
            embed = discord.Embed(description=conteudo, color=config.COR_GLITNIR)
        else:
            embed = discord.Embed(color=config.COR_GLITNIR)

        arquivo = None
        if imagem_anexada:
            arquivo = await imagem_anexada.to_file()
            embed.set_image(url=f"attachment://{arquivo.filename}")

        kwargs = {"embed": embed}
        if arquivo:
            kwargs["file"] = arquivo
        if mencionar_todos:
            kwargs["content"] = "@everyone"
            kwargs["allowed_mentions"] = discord.AllowedMentions(everyone=True, users=False, roles=False)
        await ctx.send(**kwargs)

        try:
            await ctx.message.delete()
        except Exception as e:
            print(f"Não consegui apagar a mensagem de comando (!{ctx.command.name}): {e}")

    @commands.command(name="editar")
    @commands.has_permissions(administrator=True)
    async def editar(self, ctx: commands.Context, message_id: int, *, novo_texto: str):
        """Edita o texto de um embed que o bot já mandou. Ex: !editar 123456789 Novo texto aqui"""
        try:
            mensagem = await ctx.channel.fetch_message(message_id)
        except discord.NotFound:
            await ctx.send("Não encontrei essa mensagem nesse canal (confere se o ID e o canal estão certos).", delete_after=10)
            return
        except discord.HTTPException as e:
            await ctx.send(f"Erro ao buscar a mensagem: {e}", delete_after=10)
            return

        if mensagem.author.id != self.bot.user.id:
            await ctx.send("Só consigo editar mensagens que eu mesmo mandei.", delete_after=10)
            return

        if not mensagem.embeds:
            await ctx.send("Essa mensagem não tem um embed pra editar.", delete_after=10)
            return

        embed = mensagem.embeds[0]
        embed.description = novo_texto
        await mensagem.edit(embed=embed)

        await ctx.send("✅ Mensagem atualizada!", delete_after=5)
        try:
            await ctx.message.delete()
        except Exception as e:
            print(f"Não consegui apagar a mensagem de comando (!editar): {e}")


async def setup(bot: commands.Bot):
    await bot.add_cog(Texto(bot))
