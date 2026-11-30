import discord


class ViewPrivadaTemporaria(discord.ui.View):
    """Apaga a mensagem privada quando seus controles expiram."""

    def __init__(self, *, timeout):
        super().__init__(timeout=timeout)
        self.mensagem = None

    async def on_timeout(self):
        if self.mensagem is None:
            return
        try:
            await self.mensagem.delete()
        except discord.NotFound:
            pass
        except discord.HTTPException as erro:
            print(f"Erro ao apagar mensagem privada expirada: {erro}")
