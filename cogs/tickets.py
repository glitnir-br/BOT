import asyncio
import os
import re
import sqlite3
import psycopg

import aiohttp
import discord
from discord import ui
from discord.ext import commands

import config
from utils.logs import send_log
from utils.cache_imagens import obter_url_cacheada
from utils.views import ViewPrivadaTemporaria

# Caminho da imagem do painel de suporte — coloque um arquivo em assets/ticket.png
ASSETS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets")
IMAGEM_TICKET = os.path.join(ASSETS_DIR, "ticket.png")

# Imagens extras enviadas automaticamente no ticket de Doações
IMAGEM_VALORES = os.path.join(ASSETS_DIR, "doacao_valores_glitnir.png")
IMAGEM_PIX = os.path.join(ASSETS_DIR, "doacao_pix.png")
CHAVE_PIX = "912cd950-fcff-4991-a51c-647679264347"
LINK_PAYPAL = "https://www.paypal.com/donate/?hosted_button_id=8NDVY35VUE7BS"

# Imagem exibida no painel de Pacotes VIP
IMAGEM_VIP = os.path.join(ASSETS_DIR, "glitnir_vip.png")

# Imagem de instruções pra deixar o perfil Steam público (Whitelist)
IMAGEM_STEAM_PUBLICO = os.path.join(ASSETS_DIR, "whitelist_steam.png")
STEAM_ID64 = re.compile(r"^\d{17}$")
NICKNAME_VALIDO = re.compile(r"^[A-Za-z]+$")


class ExibirChavePixButton(ui.Button):
    def __init__(self):
        super().__init__(label="Exibir chave PIX", emoji="📋", style=discord.ButtonStyle.secondary)

    async def callback(self, interaction: discord.Interaction):
        embed = discord.Embed(description=CHAVE_PIX, color=config.COR_GLITNIR)
        await interaction.response.send_message(embed=embed, ephemeral=True, delete_after=30)


class PagamentoView(ui.LayoutView):
    def __init__(self):
        super().__init__(timeout=180)
        self.mensagens_para_apagar = []

    async def on_timeout(self):
        for mensagem in self.mensagens_para_apagar:
            try:
                await mensagem.delete()
            except discord.NotFound:
                pass
            except discord.HTTPException as erro:
                print(f"Erro ao apagar mensagem de pagamento expirada: {erro}")


def montar_pagamento_view(seletor: ui.Select, descricao: str, guild: discord.Guild):
    """Agrupa PIX, PayPal e seleção em blocos separados."""
    view = PagamentoView()
    pix = ui.Container(
        ui.TextDisplay("### 🔑 Pague com PIX\nEscaneie o QR Code ou toque no botão para ver a chave."),
        accent_color=config.COR_GLITNIR,
    )
    arquivo = None
    if os.path.exists(IMAGEM_PIX):
        arquivo = discord.File(IMAGEM_PIX, filename="doacao_pix.png")
        pix.add_item(ui.MediaGallery(discord.MediaGalleryItem("attachment://doacao_pix.png")))
    pix.add_item(ui.ActionRow(ExibirChavePixButton()))
    view.add_item(pix)
    emoji_paypal = discord.utils.get(guild.emojis, name="paypal") or "💳"
    view.add_item(ui.Container(
        ui.TextDisplay("### 💳 Pague com PayPal\nAcesse a página para realizar seu pagamento."),
        ui.ActionRow(ui.Button(label="Pagar com PayPal", url=LINK_PAYPAL, emoji=emoji_paypal)),
        accent_color=config.COR_GLITNIR,
    ))
    view.add_item(ui.Container(
        ui.TextDisplay(f"### 📋 Informe sua escolha\n{descricao}"),
        ui.ActionRow(seletor),
        accent_color=config.COR_GLITNIR,
    ))
    return view, arquivo


async def enviar_opcoes_pagamento(interaction: discord.Interaction, seletor: ui.Select, descricao: str):
    view, arquivo = montar_pagamento_view(seletor, descricao, interaction.guild)
    if arquivo:
        await interaction.response.send_message(view=view, file=arquivo, ephemeral=True)
    else:
        await interaction.response.send_message(view=view, ephemeral=True)
    view.mensagens_para_apagar.append(await interaction.original_response())

# Opções de valor pro ticket de Doações — aparecem como menu de seleção, não texto livre
VALORES_DOACAO = [
    "R$ 15,00 - 4 Moedas Glitnir",
    "R$ 35,00 - 10 Moedas Glitnir",
    "R$ 50,00 - 18 Moedas Glitnir",
    "R$ 100,00 - 40 Moedas Glitnir",
    "R$ 250,00 - 120 Moedas Glitnir",
]

# Opções de pacote VIP — aparecem como menu de seleção antes do formulário.
PACOTES_VIP = [
    "Midgard — R$ 19,90",
    "Asgard — R$ 39,90",
    "Valhalla — R$ 59,90",
    "Ragnarok — R$ 100,00",
]

# Perguntas do formulário de cada categoria: (label, estilo, placeholder, tamanho_max)
PERGUNTAS = {
    "Dúvidas": [
        {"label": "Qual sua dúvida?", "style": discord.TextStyle.paragraph, "placeholder": "Descreva sua dúvida em detalhes", "max_length": 500},
    ],
    "Suporte": [
        {"label": "Qual o Nickname no jogo?", "max_length": 50},
        {"label": "Descreva o problema encontrado", "style": discord.TextStyle.paragraph, "max_length": 500},
    ],
    "Doações": [
        {"label": "Qual o Nickname no jogo?", "max_length": 50},
        {"label": "Qual sua ID Steam?", "placeholder": "Ex: 76561198000000000", "min_length": 17, "max_length": 17},
    ],
    "VIP": [
        {"label": "Qual o Nickname no jogo?", "max_length": 50},
        {"label": "Qual sua ID Steam?", "placeholder": "Ex: 76561198000000000", "max_length": 17},
    ],
    "Carta de Natal": [
        {"label": "Nome do player", "max_length": 50},
        {"label": "Sua carta para o Papai Noel", "style": discord.TextStyle.paragraph, "max_length": 1024},
    ],
    "Whitelist": [
        {"label": "Nickname usado no jogo:", "max_length": 20},
        {
            "label": "Sua SteamID:",
            "placeholder": "Ex: 76561198000000000",
            "min_length": 17,
            "max_length": 17,
        },
        {"label": "Jogou outra season? Algum amigo joga?", "style": discord.TextStyle.paragraph, "placeholder": "Conte se já jogou e, se tiver amigos no servidor, quem são", "max_length": 300},
        {"label": "Deixou sua ID Steam pública?", "max_length": 20},
    ],

}

EMOJIS = {
    "Dúvidas": "💡",
    "Suporte": "🎫",
    "Doações": "💰",
    "VIP": "👑",
    "Whitelist": "📋",
    "Chat de Guilda": "💬",
    "Território de Guilda": "🗺️",
}

# Cor fixa por categoria, usada nos logs (abertura e arquivamento) e pode ser reaproveitada em outros embeds
CORES_CATEGORIA = {
    "Carta de Natal": discord.Color.red(),
    "Whitelist": discord.Color.green(),
    "Suporte": discord.Color.red(),
    "Dúvidas": discord.Color.gold(),
    "Doações": discord.Color.from_rgb(255, 140, 0),  # laranja, cor de moeda
    "VIP": discord.Color.from_rgb(255, 215, 0),
    "Chat de Guilda": discord.Color.blue(),
    "Território de Guilda": discord.Color.dark_teal(),
}

# Categorias que aparecem no menu principal (!ticket_painel). Whitelist e Guildas têm painel próprio.
CATEGORIAS_MENU_PRINCIPAL = ["Dúvidas", "Suporte"]


def embed_painel_suporte():
    embed = discord.Embed(
        title="❱ CONSELHO DE GLITNIR",
        description=(
            "Precisa de **ajuda**? Utilize o **menu abaixo** para falar com nossa equipe!\n\n"
            "**❱ Categorias**\n"
            "> ✦ `💡` **Dúvidas:** Acerca do funcionamento da comunidade.\n"
            "> ✦ `🎫` **Suporte:** Problemas técnicos ou no jogo.\n\n"
            "*Ao selecionar, um pequeno formulário vai abrir e, depois, um canal privado será criado só pra você e a equipe.*"
        ),
        color=config.COR_GLITNIR,
    )

    arquivo = None
    if os.path.exists(IMAGEM_TICKET):
        arquivo = discord.File(IMAGEM_TICKET, filename="ticket.png")
        embed.set_image(url="attachment://ticket.png")

    return embed, arquivo


def embed_boas_vindas_ticket(categoria: str, autor: discord.Member, respostas: list, comprovante_anexado: bool = False) -> discord.Embed:
    if categoria == "Carta de Natal":
        embed = discord.Embed(
            title="🎄 Carta para o Papai Noel",
            description=(
                "Ho, ho, ho! 🎅 Sua carta chegou ao **Correio de Natal de Glitnir**!\n\n"
                "Ela ficará guardada aqui para que os ajudantes do Papai Noel possam encontrá-la "
                "e prepará-la para a surpresa que está por vir dentro do reino. 🎁\n\n"
                "━━━━━━━━━━━━━━━━━━━━\n\n"
                "### 💌 Sua carta"
            ),
            color=config.COR_GLITNIR,
        )
        nomes = {"Nome do player": "⚔️ Nome no jogo", "Sua carta para o Papai Noel": "✉️ Mensagem para o Papai Noel"}
        for label, valor in respostas:
            embed.add_field(name=nomes.get(label, label), value=valor or "—", inline=False)
        embed.set_footer(text="❄️ Que a magia do Natal acompanhe sua jornada por Glitnir!")
        return embed

    embed = discord.Embed(
        title=f"🎫 Atendimento · {categoria}",
        description=(
            "Olá! Seu ticket foi aberto.\n\n"
            "⏳ **Prazo de atendimento**\n"
            "Nossa equipe costuma responder em até **24 horas**. Agradecemos sua paciência!\n\n"
            "━━━━━━━━━━━━━━━━━━━━\n\n"
            "### 📋 Informações do chamado"
        ),
        color=config.COR_GLITNIR,
    )
    for label, valor in respostas:
        nome_campo = f"• {label}"
        if label in ("Qual sua ID Steam?", "Sua SteamID:") and STEAM_ID64.fullmatch(valor.strip()):
            valor = f"```\n{valor.strip()}\n```"
        embed.add_field(name=nome_campo, value=valor or "—", inline=False)

    if comprovante_anexado:
        embed.set_footer(text="📎 O comprovante está anexado à mensagem.")
    return embed


def mencoes_abertura_ticket(categoria: str, membro: discord.Member):
    cargos = []
    if categoria in ("Doações", "VIP"):
        cargos = [cargo for cargo_id in config.CARGOS_ADM_ID if (cargo := membro.guild.get_role(cargo_id))]
    conteudo = " ".join([membro.mention, *(cargo.mention for cargo in cargos)])
    permissoes = discord.AllowedMentions(users=[membro], roles=cargos, everyone=False)
    return conteudo, permissoes


def _dividir_em_blocos(linhas: list, limite: int = 1900) -> list:
    """Junta linhas em blocos de até `limite` caracteres, pra caber em mensagens do Discord.
    Uma linha sozinha maior que o limite é quebrada em pedaços, pra nunca estourar um bloco."""
    linhas_normalizadas = []
    for linha in linhas:
        if len(linha) <= limite:
            linhas_normalizadas.append(linha)
        else:
            for i in range(0, len(linha), limite):
                linhas_normalizadas.append(linha[i:i + limite])

    blocos = []
    atual = ""
    for linha in linhas_normalizadas:
        candidato = f"{atual}\n\n{linha}" if atual else linha
        if len(candidato) > limite:
            if atual:
                blocos.append(atual)
            atual = linha
        else:
            atual = candidato
    if atual:
        blocos.append(atual)
    return blocos


async def process_ticket_closure(bot, canal: discord.TextChannel, user_who_closed: discord.abc.User):
    """Arquiva o histórico do chamado num tópico de log (sem download) e apaga o canal original."""
    log_channel = bot.get_channel(config.LOG_FECHADOS_ID) if config.LOG_FECHADOS_ID else None

    linhas = []
    campos_formulario = []
    primeira_mensagem = True

    async for msg in canal.history(limit=500, oldest_first=True):
        hora = msg.created_at.strftime("%d/%m %H:%M")

        # A primeira mensagem do canal é sempre o embed de boas-vindas com as respostas do formulário
        if primeira_mensagem:
            primeira_mensagem = False
            if msg.embeds:
                campos_formulario = [
                    (campo.name, campo.value)
                    for campo in msg.embeds[0].fields
                    if campo.name != "⏳ Prazo de atendimento"
                ]
            continue  # não repete o embed de boas-vindas na transcrição

        if msg.content:
            linhas.append(f"**{msg.author.display_name}** • `{hora}`\n{msg.content}")
        for anexo in msg.attachments:
            linhas.append(f"**{msg.author.display_name}** • `{hora}`\n📎 {anexo.url}")

    if log_channel:
        categoria_ticket = canal.topic.split(":")[0].strip() if canal.topic else ""
        cor = CORES_CATEGORIA.get(categoria_ticket, discord.Color.orange())

        # Descobre quem abriu o ticket a partir do topic do canal ("categoria:user_id")
        dono_ticket = None
        if canal.topic and ":" in canal.topic:
            try:
                dono_id = int(canal.topic.split(":")[1])
                dono_ticket = canal.guild.get_member(dono_id) or await bot.fetch_user(dono_id)
            except (ValueError, discord.NotFound):
                dono_ticket = None

        embed = discord.Embed(
            title="🗄️ Ticket Arquivado",
            description=f"O chamado **#{canal.name}** foi encerrado.",
            color=cor,
            timestamp=discord.utils.utcnow(),
        )
        if dono_ticket:
            embed.add_field(name="Aberto por", value=dono_ticket.mention, inline=True)
            embed.set_author(name=str(dono_ticket.display_name), icon_url=dono_ticket.display_avatar.url)
        embed.add_field(name="Encerrado por", value=user_who_closed.mention, inline=True)

        if categoria_ticket == "Whitelist":
            aprovado = bool(canal.topic and ":aprovado" in canal.topic)
            embed.add_field(
                name="Whitelist",
                value="✅ Aprovada" if aprovado else "❌ Não aprovada",
                inline=True,
            )

        # Respostas do formulário sempre aparecem aqui, aprovado ou não
        for nome_campo, valor_campo in campos_formulario:
            embed.add_field(name=f"📋 {nome_campo}", value=valor_campo or "—", inline=False)

        embed.set_footer(text="Abra o tópico abaixo pra ver a conversa completa")

        try:
            mensagem_log = await log_channel.send(embed=embed)
        except Exception as e:
            print(f"Erro ao enviar o embed de arquivamento do ticket: {e}")
            mensagem_log = None

        topico_log = None
        if mensagem_log:
            try:
                topico_log = await mensagem_log.create_thread(
                    name=f"📄 {canal.name}"[:100],
                    auto_archive_duration=10080,  # 1 semana
                )
            except Exception as e:
                print(f"Erro ao criar o tópico de log do ticket, tentando de novo em 3s: {e}")
                await asyncio.sleep(3)
                try:
                    topico_log = await mensagem_log.create_thread(
                        name=f"📄 {canal.name}"[:100],
                        auto_archive_duration=10080,
                    )
                except Exception as e2:
                    print(f"Tópico de log falhou de novo, usando o canal como alternativa: {e2}")
                    topico_log = None

        # Se não conseguiu criar o tópico (rate limit, etc.), manda a transcrição
        # direto no canal de log mesmo, pra não perder o conteúdo.
        destino_transcricao = topico_log or log_channel

        if not topico_log and mensagem_log:
            embed.set_footer(text="Conversa completa logo abaixo (sem tópico dessa vez)")
            try:
                await mensagem_log.edit(embed=embed)
            except Exception:
                pass

        if destino_transcricao:
            if linhas:
                for indice, bloco in enumerate(_dividir_em_blocos(linhas), start=1):
                    try:
                        await destino_transcricao.send(bloco)
                    except Exception as e:
                        print(f"Erro ao enviar bloco {indice} da transcrição: {e}")
                        try:
                            await destino_transcricao.send(
                                f"⚠️ Um trecho da conversa (bloco {indice}) não pôde ser enviado."
                            )
                        except Exception:
                            pass
            else:
                try:
                    await destino_transcricao.send("*Nenhuma mensagem foi registrada neste chamado.*")
                except Exception as e:
                    print(f"Erro ao enviar aviso de transcrição vazia: {e}")

    try:
        await canal.delete()
    except Exception as e:
        print(f"Erro ao apagar o canal de ticket: {e}")


def eh_staff(member: discord.Member) -> bool:
    """Administrador sempre conta como staff; além disso, qualquer cargo em CARGOS_ADM_ID também conta."""
    if member.guild_permissions.administrator:
        return True
    if config.CARGOS_ADM_ID:
        ids_do_membro = {cargo.id for cargo in member.roles}
        if any(rid in ids_do_membro for rid in config.CARGOS_ADM_ID):
            return True
    return False


async def obter_respostas_ticket(canal: discord.TextChannel) -> dict:
    """Busca o embed de boas-vindas do ticket (primeira mensagem do canal) e retorna
    um dicionário {label sem o marcador "• ": valor}, pra facilitar buscar uma resposta pelo label exato."""
    async for msg in canal.history(limit=5, oldest_first=True):
        if msg.embeds:
            return {campo.name.lstrip("•").strip(): campo.value.removeprefix("```\n").removesuffix("\n```") for campo in msg.embeds[0].fields}
    return {}


async def obter_mensagem_boas_vindas(canal: discord.TextChannel):
    """Busca a primeira mensagem do canal que tenha um embed (o embed de boas-vindas do ticket)."""
    async for msg in canal.history(limit=5, oldest_first=True):
        if msg.embeds:
            return msg
    return None


class EditarSteamIdModal(ui.Modal, title="Editar SteamID"):
    def __init__(
        self,
        mensagem: discord.Message,
        indice_campo: int,
        valor_atual: str,
    ):
        super().__init__()
        self.mensagem = mensagem
        self.indice_campo = indice_campo
        self.novo_valor = ui.TextInput(
            label="SteamID64",
            default=valor_atual if valor_atual != "—" else None,
            placeholder="Digite os 17 números da SteamID",
            min_length=17,
            max_length=17,
        )
        self.add_item(self.novo_valor)

    async def on_submit(self, interaction: discord.Interaction):
        steamid = self.novo_valor.value.strip()
        if not STEAM_ID64.fullmatch(steamid):
            await interaction.response.send_message(
                "❌ **SteamID inválida.** Informe somente os 17 números da sua SteamID64.",
                ephemeral=True,
            )
            return

        embed = self.mensagem.embeds[0]
        campo_antigo = embed.fields[self.indice_campo]
        valor_antigo = campo_antigo.value.removeprefix("```\n").removesuffix("\n```")
        embed.set_field_at(
            self.indice_campo, name=campo_antigo.name, value=f"```\n{steamid}\n```", inline=campo_antigo.inline
        )
        view = ui.View.from_message(self.mensagem)
        for item in view.children:
            if isinstance(item, ui.Button) and item.url and item.url.startswith("https://steamdb.info/calculator/"):
                item.url = f"https://steamdb.info/calculator/{steamid}/"
        await self.mensagem.edit(embed=embed, view=view)
        view.stop()

        await interaction.response.send_message(
            f"✅ SteamID alterada de `{valor_antigo}` para `{steamid}`.",
            ephemeral=True,
        )
        await send_log(
            interaction.client, "Whitelist: SteamID Editada",
            f"Alterou a SteamID deste ticket de `{valor_antigo}` para `{steamid}`",
            user=interaction.user, cor=discord.Color.blurple()
        )


class EditarNomeModal(ui.Modal, title="Editar Nome"):
    def __init__(self, mensagem: discord.Message, indice_campo: int, valor_atual: str, membro: discord.Member = None):
        super().__init__()
        self.mensagem = mensagem
        self.indice_campo = indice_campo
        self.membro = membro
        self.novo_valor = ui.TextInput(
            label="Nickname do personagem",
            default=valor_atual if valor_atual != "—" else None,
            placeholder="Use somente letras sem acentuação",
            max_length=20,
        )
        self.add_item(self.novo_valor)

    async def on_submit(self, interaction: discord.Interaction):
        nickname = self.novo_valor.value.strip()
        if not NICKNAME_VALIDO.fullmatch(nickname):
            await interaction.response.send_message(
                "❌ **Nickname inválido.** Use somente letras sem acentuação, sem espaços, números ou símbolos.",
                ephemeral=True,
            )
            return

        embed = self.mensagem.embeds[0]
        campo_antigo = embed.fields[self.indice_campo]
        valor_antigo = campo_antigo.value
        embed.set_field_at(
            self.indice_campo, name=campo_antigo.name, value=nickname, inline=campo_antigo.inline
        )
        await self.mensagem.edit(embed=embed)

        aviso_apelido = ""
        if self.membro:
            try:
                await self.membro.edit(nick=nickname)
                aviso_apelido = " O apelido no Discord também foi atualizado."
            except discord.Forbidden:
                aviso_apelido = " Não consegui atualizar o apelido no Discord por falta de permissão."
            except Exception as erro:
                print(f"Erro ao trocar apelido ao editar nickname: {erro}")
                aviso_apelido = " Não consegui atualizar o apelido no Discord."

        await interaction.response.send_message(
            f"✅ Nome alterado de `{valor_antigo}` para `{nickname}`.{aviso_apelido}", ephemeral=True
        )
        await send_log(
            interaction.client, "Whitelist: Nome Editado",
            f"Alterou o nome deste ticket de `{valor_antigo}` para `{nickname}`",
            user=interaction.user, cor=discord.Color.blurple()
        )


async def abrir_modal_edicao(interaction: discord.Interaction, campo_escolhido: str):
    """Abre o modal do campo escolhido no embed inicial do ticket."""
    mensagem = await obter_mensagem_boas_vindas(interaction.channel)
    if not mensagem or not mensagem.embeds:
        await interaction.response.send_message("Não encontrei o formulário deste ticket.", ephemeral=True)
        return

    embed = mensagem.embeds[0]
    termo = "nickname" if campo_escolhido == "nome" else "steamid"
    indice_encontrado = next(
        (i for i, campo in enumerate(embed.fields) if termo in campo.name.lower().replace(" ", "")),
        None,
    )
    if indice_encontrado is None:
        await interaction.response.send_message(
            f"Não encontrei o campo de {'Nickname' if campo_escolhido == 'nome' else 'SteamID'} neste ticket.",
            ephemeral=True,
        )
        return

    campo = embed.fields[indice_encontrado]
    if campo_escolhido == "steamid":
        valor = campo.value.removeprefix("```\n").removesuffix("\n```")
        await interaction.response.send_modal(EditarSteamIdModal(mensagem, indice_encontrado, valor))
        return

    membro = None
    topic = interaction.channel.topic or ""
    try:
        user_id = int(topic.split(":")[1])
        membro = interaction.guild.get_member(user_id)
    except (IndexError, ValueError):
        pass
    await interaction.response.send_modal(EditarNomeModal(mensagem, indice_encontrado, campo.value, membro))


class EditarCampoSelect(ui.Select):
    def __init__(self):
        super().__init__(
            placeholder="Escolha o que deseja editar",
            min_values=1,
            max_values=1,
            options=[
                discord.SelectOption(label="Editar nome", value="nome", emoji="✏️"),
                discord.SelectOption(label="Editar SteamID", value="steamid", emoji="🔢"),
            ],
        )

    async def callback(self, interaction: discord.Interaction):
        await abrir_modal_edicao(interaction, self.values[0])


class EditarCampoView(ViewPrivadaTemporaria):
    def __init__(self):
        super().__init__(timeout=120)
        self.add_item(EditarCampoSelect())


class ConfirmarFechamentoView(ui.View):
    def __init__(self, mensagem, administrador_id, aprovacao=None):
        super().__init__(timeout=30)
        self.mensagem = mensagem
        self.administrador_id = administrador_id
        self.aprovacao = aprovacao
        self.finalizado = False
        self.lock = asyncio.Lock()
        self.original = ui.View.from_message(mensagem)
        for item in ui.View.from_message(mensagem).children:
            alvo = "support:aprovar_whitelist:server_1" if aprovacao else "support:close"
            if item.custom_id == alvo:
                self.add_item(ConfirmarFechamentoButton(aprovacao=bool(aprovacao)))
                self.add_item(CancelarFechamentoButton())
            else:
                if item.custom_id:
                    item.disabled = True
                self.add_item(item)

    async def interaction_check(self, interaction):
        if interaction.user.id != self.administrador_id or not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message(
                "Somente o administrador que iniciou a ação pode confirmar ou cancelar.", ephemeral=True
            )
            return False
        return True

    async def restaurar(self):
        await self.mensagem.edit(view=self.original)
        self.original.stop()
        self.stop()

    async def on_timeout(self):
        async with self.lock:
            if not self.finalizado:
                self.finalizado = True
                try:
                    await self.restaurar()
                except discord.HTTPException as erro:
                    print(f"Erro ao restaurar botões do ticket: {erro}")


class ConfirmarFechamentoButton(ui.Button):
    def __init__(self, aprovacao=False):
        super().__init__(
            label="Confirmar",
            emoji="✅" if aprovacao else "⚠️",
            style=discord.ButtonStyle.success if aprovacao else discord.ButtonStyle.danger,
        )

    async def callback(self, interaction):
        view = self.view
        async with view.lock:
            if view.finalizado:
                await interaction.response.send_message("Esta confirmação já expirou.", ephemeral=True)
                return
            view.finalizado = True
            view.stop()
            if view.aprovacao:
                await view.aprovacao.processar_aprovacao(interaction, view)
                return
            await interaction.response.send_message("Encerrando chamado e arquivando logs...")
            await process_ticket_closure(interaction.client, interaction.channel, interaction.user)


class CancelarFechamentoButton(ui.Button):
    def __init__(self):
        super().__init__(label="Cancelar", style=discord.ButtonStyle.secondary)

    async def callback(self, interaction):
        view = self.view
        async with view.lock:
            if view.finalizado:
                await interaction.response.send_message("Esta confirmação já expirou.", ephemeral=True)
                return
            view.finalizado = True
            await interaction.response.edit_message(view=view.original)
            view.original.stop()
            view.stop()


class TicketControlView(ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @ui.button(label="Editar", emoji="✏️", style=discord.ButtonStyle.secondary, custom_id="support:editar")
    async def editar(self, interaction: discord.Interaction, button: ui.Button):
        if not eh_staff(interaction.user):
            await interaction.response.send_message(
                "Só a equipe pode editar os dados deste ticket.", ephemeral=True
            )
            return
        view = EditarCampoView()
        await interaction.response.send_message("Escolha o dado que deseja editar:", view=view, ephemeral=True)
        view.mensagem = await interaction.original_response()

    @ui.button(label="Fechar", emoji="🔒", style=discord.ButtonStyle.danger, custom_id="support:close")
    async def close_ticket(self, interaction: discord.Interaction, button: ui.Button):
        if not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message(
                "Só administradores podem encerrar um chamado.", ephemeral=True
            )
            return
        await interaction.response.edit_message(view=ConfirmarFechamentoView(interaction.message, interaction.user.id))


class EntregaTicketView(TicketControlView):
    _locks = {}

    @ui.button(label="Confirmar entrega", emoji="📦", style=discord.ButtonStyle.success, custom_id="support:entrega_enviada")
    async def enviado(self, interaction: discord.Interaction, button: ui.Button):
        if not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message("Só administradores podem confirmar a entrega.", ephemeral=True)
            return
        await interaction.response.defer(ephemeral=True)
        lock = self._locks.setdefault(interaction.channel_id, asyncio.Lock())
        async with lock:
            canal = await interaction.guild.fetch_channel(interaction.channel_id)
            topic = canal.topic or ""
            partes = topic.split(":")
            if len(partes) < 2 or partes[0] not in ("VIP", "Doações") or not partes[1].isdigit():
                await interaction.followup.send("Este botão só funciona em tickets de doações e VIP.", ephemeral=True)
                return
            if ":entrega_confirmada:" in topic:
                await interaction.followup.send("A entrega deste ticket já foi confirmada.", ephemeral=True)
                return
            # Reserva persistente antes do envio: impede duplicatas mesmo após reiniciar.
            try:
                await canal.edit(topic=f"{topic}:entrega_confirmada:{interaction.user.id}")
            except discord.HTTPException:
                await interaction.followup.send("Não foi possível registrar a confirmação. Tente novamente.", ephemeral=True)
                return
            view = EntregaTicketView()
            for item in view.children:
                if item.custom_id == "support:entrega_enviada":
                    item.disabled = True
                    item.label = "Entrega confirmada"
                    item.emoji = "✅"
            embed = discord.Embed(
                title="📦 Seu apoio já virou recompensa!",
                description=(
                    "Seus itens foram enviados! Confira a entrega pelo **correio dentro do servidor**. "
                    "Caso falte algo, avise a equipe por este ticket.\n\n"
                    "Obrigado por apoiar o **Glitnir**! Sua contribuição ajuda a manter nossos reinos vivos "
                    "e nossa comunidade crescendo. ⚔️💛\n\n"
                    "**Que sua jornada seja digna das sagas!**\n\n"
                    f"Entrega confirmada por {interaction.user.mention}"
                ),
                color=CORES_CATEGORIA[partes[0]],
            )
            try:
                await canal.send(
                    content=f"<@{partes[1]}>", embed=embed,
                    allowed_mentions=discord.AllowedMentions(everyone=False, roles=False, users=[discord.Object(id=int(partes[1]))]),
                )
            except discord.HTTPException:
                await interaction.followup.send(
                    "A confirmação foi registrada, mas houve erro ao enviar o agradecimento. "
                    "Confira o ticket antes de enviar a mensagem manualmente; o botão permanece bloqueado para evitar duplicatas.",
                    ephemeral=True,
                )
            else:
                await interaction.followup.send("Entrega confirmada e agradecimento enviado!", ephemeral=True)
            try:
                await interaction.message.edit(view=view)
            except discord.HTTPException:
                pass  # O registro no tópico continua impedindo novos envios.


def view_controle_ticket(categoria, respostas=None):
    if categoria == "Whitelist":
        steamid = dict(respostas or []).get("Sua SteamID:", "").strip()
        return WhitelistTicketView(steamid)
    if categoria in ("VIP", "Doações"):
        return EntregaTicketView()
    view = TicketControlView()
    if categoria in ("Dúvidas", "Suporte", "Carta de Natal"):
        view.remove_item(view.editar)
    return view


class WhitelistTicketView(TicketControlView):
    aprovacoes_em_andamento = set()

    def __init__(self, steamid=""):
        super().__init__()
        self.remove_item(self.aprovar_server_2)
        if STEAM_ID64.fullmatch(steamid):
            botoes = list(self.children)
            self.clear_items()
            self.add_item(ui.Button(label="SteamDB", emoji="🔎", url=f"https://steamdb.info/calculator/{steamid}/"))
            for botao in botoes:
                self.add_item(botao)

    @ui.button(label="Aprovar", emoji="✅", style=discord.ButtonStyle.success, custom_id="support:aprovar_whitelist:server_1")
    async def aprovar_server_1(self, interaction: discord.Interaction, button: ui.Button):
        if not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message("Só administradores podem aprovar uma whitelist.", ephemeral=True)
            return
        if interaction.channel_id in self.aprovacoes_em_andamento:
            await interaction.response.send_message("Uma aprovação já está em andamento.", ephemeral=True)
            return
        await interaction.response.edit_message(
            view=ConfirmarFechamentoView(interaction.message, interaction.user.id, aprovacao=self)
        )

    @ui.button(label="Server 2", emoji="✅", style=discord.ButtonStyle.success, custom_id="support:aprovar_whitelist:server_2", disabled=True)
    async def aprovar_server_2(self, interaction: discord.Interaction, button: ui.Button):
        await interaction.response.defer(ephemeral=True)
        await self._aprovar(interaction, "server_2", {"gravado": False})

    async def processar_aprovacao(self, interaction, confirmacao):
        canal_id = interaction.channel_id
        if canal_id in self.aprovacoes_em_andamento:
            await interaction.response.send_message("Uma aprovação já está em andamento.", ephemeral=True)
            return
        self.aprovacoes_em_andamento.add(canal_id)
        estado = {"gravado": False}
        original = confirmacao.original
        estados_anteriores = {item.custom_id: item.disabled for item in original.children if item.custom_id}
        for item in original.children:
            if item.custom_id == "support:aprovar_whitelist:server_1":
                item.label = "Aprovando..."
                item.emoji = "⏳"
                item.disabled = True
            elif item.custom_id in ("support:editar", "support:close"):
                item.disabled = True
        try:
            await interaction.response.edit_message(view=original)
            original.stop()
            await self._aprovar(interaction, "server_1", estado)
        except Exception as erro:
            print(f"[Whitelist] Erro durante aprovação: {erro}")
            if interaction.response.is_done():
                await interaction.followup.send(
                    "Ocorreu um erro durante a aprovação. Verifique a whitelist e os logs antes de tentar novamente.", ephemeral=True
                )
        finally:
            for item in original.children:
                if item.custom_id == "support:aprovar_whitelist:server_1":
                    item.label = "Aprovar"
                    item.emoji = "✅"
                    item.disabled = estado["gravado"]
                elif estado["gravado"] and item.custom_id == "support:editar":
                    item.disabled = True
                elif item.custom_id in ("support:editar", "support:close"):
                    item.disabled = estados_anteriores[item.custom_id]
            try:
                await confirmacao.mensagem.edit(view=original)
                original.stop()
            except discord.HTTPException as erro:
                print(f"[Whitelist] Erro ao atualizar botões: {erro}")
            self.aprovacoes_em_andamento.discard(canal_id)

    async def _aprovar(self, interaction: discord.Interaction, servidor_chave: str, estado: dict):
        if not eh_staff(interaction.user):
            await interaction.followup.send(
                "Só a equipe pode aprovar uma whitelist.", ephemeral=True
            )
            return

        whitelist_cog = interaction.client.get_cog("Whitelist")
        if not whitelist_cog:
            await interaction.followup.send("Integração de whitelist não está disponível no momento.", ephemeral=True)
            return

        nome_servidor, configuracao_servidor = whitelist_cog.configuracoes_servidores().get(
            servidor_chave, (None, None)
        )
        if not nome_servidor or not whitelist_cog.configuracao_valida(configuracao_servidor):
            await interaction.followup.send(
                f"{nome_servidor or 'Este servidor'} não está configurado no Pterodactyl.", ephemeral=True
            )
            return

        if not config.CARGO_WHITELIST_ID:
            await interaction.followup.send(
                "Cargo de whitelist não configurado (verifique CARGO_WHITELIST_ID no .env).", ephemeral=True
            )
            return

        role = interaction.guild.get_role(config.CARGO_WHITELIST_ID)
        if not role:
            await interaction.followup.send("Cargo de whitelist não encontrado no servidor.", ephemeral=True)
            return

        topic = interaction.channel.topic or ""
        if ":aprovado" in topic:
            await interaction.followup.send("Esta whitelist já foi aprovada neste ticket.", ephemeral=True)
            return
        try:
            user_id = int(topic.split(":")[1])
        except (IndexError, ValueError):
            await interaction.followup.send("Não consegui identificar o dono deste ticket.", ephemeral=True)
            return

        membro = interaction.guild.get_member(user_id)
        if not membro:
            await interaction.followup.send("Membro não encontrado no servidor (pode ter saído).", ephemeral=True)
            return

        # A SteamID é gravada no Pterodactyl antes de qualquer efeito no Discord.
        # Assim, uma falha na API não dá cargo nem marca o ticket como aprovado.
        respostas = await obter_respostas_ticket(interaction.channel)
        nickname = (respostas.get("Nickname usado no jogo:") or "").strip()
        steamid = (respostas.get("Sua SteamID:") or "").strip()
        if not STEAM_ID64.fullmatch(steamid):
            await interaction.followup.send(
                "Não encontrei uma SteamID64 válida no formulário deste ticket. A aprovação não foi concluída.",
                ephemeral=True,
            )
            return

        try:
            resultado_whitelist = await whitelist_cog.adicionar_whitelist(steamid, configuracao_servidor)
        except aiohttp.ClientResponseError as erro:
            print(f"[Whitelist] Pterodactyl retornou HTTP {erro.status} ao aprovar no {nome_servidor}.")
            await interaction.followup.send(
                f"Não foi possível atualizar a whitelist do **{nome_servidor}**. A aprovação não foi concluída.",
                ephemeral=True,
            )
            return
        except (aiohttp.ClientError, asyncio.TimeoutError) as erro:
            print(f"[Whitelist] Erro de conexão ao aprovar no {nome_servidor}: {erro}")
            await interaction.followup.send(
                f"Não foi possível conectar ao **{nome_servidor}**. A aprovação não foi concluída.",
                ephemeral=True,
            )
            return

        estado["gravado"] = True
        await membro.add_roles(role)

        lista_cog = interaction.client.get_cog("ListaPlayers")
        if lista_cog:
            try:
                lista_cog.registrar(interaction.guild.id, membro.id, steamid, nickname, servidor_chave)
                if not await lista_cog.atualizar_registrado(interaction.guild):
                    await interaction.followup.send("Jogador registrado. Configure o canal e use `!lista_players` para publicar a lista.", ephemeral=True)
            except (discord.HTTPException, sqlite3.Error, psycopg.Error, OSError, ValueError) as erro:
                print(f"[Whitelist] Falha ao registrar ou atualizar lista de jogadores: {erro}")
                await interaction.followup.send("A whitelist foi atualizada, mas houve falha ao registrar ou atualizar a lista de jogadores. Verifique os logs.", ephemeral=True)
        else:
            await interaction.followup.send("A whitelist foi atualizada, mas a lista de jogadores está indisponível.", ephemeral=True)

        # Marca o ticket depois de a SteamID estar confirmada na whitelist escolhida.
        try:
            await interaction.channel.edit(topic=f"{topic}:aprovado:{servidor_chave}")
        except Exception as e:
            print(f"Erro ao marcar ticket de whitelist como aprovado: {e}")

        # Garante que o apelido dele no Discord bate com o nome aprovado (regra do servidor).
        if nickname and membro.display_name != nickname:
            try:
                await membro.edit(nick=nickname)
            except discord.Forbidden:
                await send_log(
                    interaction.client, "Whitelist: Apelido (falhou)",
                    f"Não consegui trocar o apelido de {membro.mention} pra `{nickname}` "
                    "(permissão insuficiente — cargo dele pode estar igual ou acima do meu)",
                    user=interaction.user, cor=discord.Color.orange()
                )
            except Exception as e:
                print(f"Erro ao trocar apelido na aprovação da whitelist: {e}")

        embed_boas_vindas = discord.Embed(
            title="✅ Whitelist aprovada — Glitnir Awakening",
            description=(
                "Parabéns! Sua whitelist foi aprovada para o **Glitnir Awakening**.\n\n"
                "👋 Seja muito bem-vindo(a) ao Glitnir! Antes de entrar no servidor, siga estes passos:\n\n"
                "📜 **Leia as Regras:**\n"
                "https://discord.com/channels/848339987174785054/1389580571214348328\n\n"
                "🛠️ **Veja o Guia de Instalação:**\n"
                "Aprenda como instalar os mods e entrar no servidor.\n"
                "https://discord.com/channels/848339987174785054/1479613965414830181\n\n"
                "🎫 **Precisa de ajuda?**\n"
                "Abra um Ticket de Suporte e nossa equipe irá ajudá-lo.\n"
                "https://discord.com/channels/848339987174785054/1530270146726465576\n\n"
                "Desejamos uma ótima aventura em Glitnir! ⚔️\n\n"
                f"Whitelist aprovada por {interaction.user.mention}"
            ),
            color=discord.Color.green(),
        )
        await interaction.followup.send(content=membro.mention, embed=embed_boas_vindas)
        await send_log(
            interaction.client, "Whitelist: Aprovado",
            f"Aprovou a whitelist de {membro.mention} no {nome_servidor} ({resultado_whitelist})",
            user=interaction.user, cor=discord.Color.green()
        )


def obter_categoria_discord(guild: discord.Guild, categoria: str):
    """Retorna a categoria do Discord configurada pra esse tipo de ticket, caindo na SUPPORT_CATEGORY_ID se não houver uma específica."""
    categoria_id = config.CATEGORIAS_POR_TIPO.get(categoria)
    if categoria != "Carta de Natal":
        categoria_id = categoria_id or config.SUPPORT_CATEGORY_ID
    if not categoria_id:
        return None
    canal = guild.get_channel(categoria_id)
    if isinstance(canal, discord.CategoryChannel):
        return canal
    return None


async def _apagar_depois(mensagem, segundos: float):
    """Apaga uma mensagem (inclusive efêmera) depois de alguns segundos."""
    await asyncio.sleep(segundos)
    try:
        await mensagem.delete()
    except Exception:
        pass


def _slug_canal(texto: str) -> str:
    """Deixa um texto no formato aceito pelo Discord pra nome de canal (minúsculo, hífens, mantendo acentos)."""
    texto = texto.lower().strip()
    texto = texto.replace(" ", "-")
    permitido = "abcdefghijklmnopqrstuvwxyzáàâãéèêẽíìîõóòôúùûçñ0123456789-_()"
    return "".join(c for c in texto if c in permitido) or "ticket"


async def abrir_ticket(interaction: discord.Interaction, categoria: str, respostas: list, arquivos: list = None):
    """Cria o canal privado do ticket, dentro da categoria configurada, já com as respostas do formulário."""
    categoria_discord = obter_categoria_discord(interaction.guild, categoria)

    if not categoria_discord:
        await interaction.followup.send(
            "Categoria de ticket não configurada pra esse tipo (verifique o .env).", ephemeral=True
        )
        return

    marcador = f"{categoria}:{interaction.user.id}"
    for canal_existente in categoria_discord.channels:
        if isinstance(canal_existente, discord.TextChannel) and canal_existente.topic and canal_existente.topic.startswith(marcador):
            await interaction.followup.send(
                f"Você já possui um chamado de **{categoria}** aberto! "
                f"Finalize o anterior antes de abrir um novo: {canal_existente.mention}",
                ephemeral=True,
            )
            return

    nome_base = f"carta-{interaction.user.display_name}" if categoria == "Carta de Natal" else f"{categoria} ({interaction.user.display_name})"
    nome_canal = _slug_canal(nome_base)[:90]

    overwrites = {
        interaction.guild.default_role: discord.PermissionOverwrite(view_channel=False),
        interaction.user: discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True),
        interaction.guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True, manage_channels=True),
    }
    if config.CARGOS_ADM_ID:
        for staff_role_id in config.CARGOS_ADM_ID:
            staff_role = interaction.guild.get_role(staff_role_id)
            if staff_role:
                overwrites[staff_role] = discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True)

    try:
        canal_ticket = await interaction.guild.create_text_channel(
            name=nome_canal,
            category=categoria_discord,
            overwrites=overwrites,
            topic=marcador,
        )

        view_do_ticket = view_controle_ticket(categoria, respostas)
        mencoes, permissoes_mencao = mencoes_abertura_ticket(categoria, interaction.user)
        await canal_ticket.send(
            content=mencoes,
            embed=embed_boas_vindas_ticket(categoria, interaction.user, respostas, comprovante_anexado=bool(arquivos)),
            view=view_do_ticket,
            files=arquivos or [],
            allowed_mentions=permissoes_mencao,
        )

        mensagem_confirmacao = (
            f"✅ Sua carta foi enviada! Acesse: {canal_ticket.mention}"
            if categoria == "Carta de Natal"
            else f"✅ Chamado de **{categoria}** aberto em: {canal_ticket.mention}"
        )
        confirmacao = await interaction.followup.send(
            mensagem_confirmacao, ephemeral=True, wait=True
        )
        asyncio.create_task(_apagar_depois(confirmacao, 3))

        await send_log(
            interaction.client, "Suporte: Aberto", f"Abriu um chamado de {categoria}",
            user=interaction.user, cor=CORES_CATEGORIA.get(categoria), channel_id=config.LOG_ABERTOS_ID
        )
    except Exception as e:
        await interaction.followup.send(f"❌ Erro ao abrir chamado: {e}", ephemeral=True)


class CategoriaModal(ui.Modal):
    def __init__(self, categoria: str, respostas_extras: list = None, mensagem_para_apagar: discord.Message = None, mensagens_para_apagar: list = None):
        super().__init__(title=f"Ticket: {categoria}")
        self.categoria = categoria
        self.respostas_extras = respostas_extras or []
        self.mensagem_para_apagar = mensagem_para_apagar
        self.mensagens_para_apagar = mensagens_para_apagar or []
        self.perguntas = PERGUNTAS[categoria]
        self.montaria = None
        self.comprovante = None
        self.campos = []
        for pergunta in self.perguntas:
            campo = ui.TextInput(
                label=pergunta.get("label"),
                style=pergunta.get("style", discord.TextStyle.short),
                placeholder=pergunta.get("placeholder", ""),
                max_length=pergunta.get("max_length", 200),
                min_length=pergunta.get("min_length"),
                required=pergunta.get("obrigatorio", True),
            )
            if pergunta.get("description"):
                self.add_item(ui.Label(text=pergunta["label"], description=pergunta["description"], component=campo))
            else:
                self.add_item(campo)
            self.campos.append(campo)

        if categoria == "VIP":
            if any(valor.startswith("Ragnarok") for label, valor in self.respostas_extras if label == "Pacote VIP escolhido"):
                self.montaria = ui.TextInput(
                    label="Qual montaria você deseja?",
                    placeholder="Javali, Fenris ou Lox de Gelo",
                    max_length=100,
                    required=True,
                )
                self.add_item(self.montaria)
        if categoria in ("VIP", "Doações"):
            self.comprovante = ui.FileUpload(min_values=1, max_values=1, required=True)
            self.add_item(ui.Label(text="Comprovante de pagamento", component=self.comprovante))

    async def on_submit(self, interaction: discord.Interaction):
        respostas = [(self.perguntas[i]["label"], self.campos[i].value) for i in range(len(self.campos))]
        await interaction.response.defer(ephemeral=True)
        if self.categoria == "Doações":
            steamid = next(valor for label, valor in respostas if label == "Qual sua ID Steam?")
            if not re.fullmatch(r"[0-9]{17}", steamid):
                await interaction.followup.send(
                    "❌ **SteamID inválida.** Informe exatamente os 17 números da sua SteamID64, "
                    "sem letras, espaços ou link de perfil.",
                    ephemeral=True,
                )
                return
        arquivos = []
        if self.montaria is not None:
            respostas.append(("Montaria escolhida", self.montaria.value))
        if self.comprovante is not None:
            if not self.comprovante.values:
                await interaction.followup.send("Anexe o comprovante de pagamento no formulário.", ephemeral=True)
                return
            try:
                arquivos = [await anexo.to_file() for anexo in self.comprovante.values]
            except (discord.HTTPException, OSError):
                await interaction.followup.send(
                    "Não foi possível carregar o comprovante. Abra o formulário novamente e tente reenviar.",
                    ephemeral=True,
                )
                return

        if self.categoria == "Whitelist":
            nickname = next((valor.strip() for label, valor in respostas if label == "Nickname usado no jogo:"), "")
            steamid = next((valor.strip() for label, valor in respostas if label == "Sua SteamID:"), "")
            if not NICKNAME_VALIDO.fullmatch(nickname):
                await interaction.followup.send(
                    "❌ **Nickname inválido.** Use apenas letras sem acentuação no nome do personagem.\n\n"
                    "Não são permitidos espaços, números, acentos ou caracteres especiais.\n"
                    "Exemplos válidos: `Thor`, `Freya`, `Alvaro`.",
                    ephemeral=True,
                )
                return

            if not STEAM_ID64.fullmatch(steamid):
                await interaction.followup.send(
                    "❌ **SteamID inválida.** Informe somente os 17 números da sua SteamID64.\n\n"
                    "**Como encontrar sua SteamID:**\n"
                    "1. Abra a Steam.\n"
                    "2. Clique no seu nome de usuário, no canto superior direito.\n"
                    "3. Selecione **Detalhes da conta**.\n"
                    "4. Abaixo do seu nome aparecerá **ID Steam: ...**.\n"
                    "5. Copie apenas os números mostrados depois de **ID Steam**.\n\n"
                    "Não envie nome de usuário, link do perfil, espaços ou símbolos.",
                    ephemeral=True,
                )
                return

            whitelist_cog = interaction.client.get_cog("Whitelist")
            if not whitelist_cog:
                await interaction.followup.send(
                    "Não foi possível verificar sua SteamID agora. Tente novamente em alguns minutos.",
                    ephemeral=True,
                )
                return

            try:
                servidores_banidos = await whitelist_cog.verificar_banimentos(steamid)
            except RuntimeError as erro:
                print(f"[Whitelist] Configuração inválida: {erro}")
                await interaction.followup.send(
                    "Não foi possível verificar sua SteamID agora. Avise a equipe e tente novamente mais tarde.",
                    ephemeral=True,
                )
                return
            except aiohttp.ClientResponseError as erro:
                print(f"[Whitelist] Pterodactyl retornou HTTP {erro.status} ao consultar banimentos.")
                await interaction.followup.send(
                    "Não foi possível verificar sua SteamID agora. Tente novamente em alguns minutos.",
                    ephemeral=True,
                )
                return
            except (aiohttp.ClientError, asyncio.TimeoutError) as erro:
                print(f"[Whitelist] Erro de conexão ao consultar banimentos: {erro}")
                await interaction.followup.send(
                    "Não foi possível verificar sua SteamID agora. Tente novamente em alguns minutos.",
                    ephemeral=True,
                )
                return

            if servidores_banidos:
                lista_servidores = " e ".join(servidores_banidos)
                await interaction.followup.send(
                    f"❌ Esta SteamID está banida no **{lista_servidores}**. "
                    "Por isso, não foi possível abrir uma whitelist.",
                    ephemeral=True,
                )
                await send_log(
                    interaction.client,
                    "Whitelist: SteamID Banida",
                    f"{interaction.user.mention} tentou criar uma whitelist com a SteamID `{steamid}`, "
                    f"banida no **{lista_servidores}**.",
                    user=interaction.user,
                    cor=discord.Color.red(),
                    channel_id=config.CANAL_AVISOS_ID,
                )
                return

            try:
                servidores_encontrados = await whitelist_cog.verificar_servidores(steamid)
            except RuntimeError as erro:
                print(f"[Whitelist] Configuração inválida: {erro}")
                await interaction.followup.send(
                    "Não foi possível verificar sua SteamID agora. Avise a equipe e tente novamente mais tarde.",
                    ephemeral=True,
                )
                return
            except aiohttp.ClientResponseError as erro:
                print(f"[Whitelist] Pterodactyl retornou HTTP {erro.status} ao consultar formulário.")
                await interaction.followup.send(
                    "Não foi possível verificar sua SteamID agora. Tente novamente em alguns minutos.",
                    ephemeral=True,
                )
                return
            except (aiohttp.ClientError, asyncio.TimeoutError) as erro:
                print(f"[Whitelist] Erro de conexão ao consultar formulário: {erro}")
                await interaction.followup.send(
                    "Não foi possível verificar sua SteamID agora. Tente novamente em alguns minutos.",
                    ephemeral=True,
                )
                return

            if servidores_encontrados:
                lista_servidores = " e ".join(servidores_encontrados)
                await interaction.followup.send(
                    f"✅ Sua SteamID já está liberada no **{lista_servidores}**. "
                    "Por isso, não foi aberto um ticket de whitelist.",
                    ephemeral=True,
                )
                return

        if self.mensagem_para_apagar:
            try:
                await self.mensagem_para_apagar.delete()
            except Exception as e:
                print(f"Erro ao apagar mensagem anterior do ticket: {e}")

        for mensagem in self.mensagens_para_apagar:
            try:
                await mensagem.delete()
            except discord.HTTPException as e:
                print(f"Erro ao apagar mensagem de pagamento: {e}")

        respostas += self.respostas_extras
        await abrir_ticket(interaction, self.categoria, respostas, arquivos=arquivos)


async def embeds_regras_whitelist(bot):
    """Monta os embeds com as instruções obrigatórias antes de preencher o ticket de Whitelist."""
    embed_steam = discord.Embed(
        title="🔓 Deixe seu perfil Steam público",
        color=discord.Color.red(),
    )

    url_steam = None
    if os.path.exists(IMAGEM_STEAM_PUBLICO):
        url_steam = await obter_url_cacheada(bot, IMAGEM_STEAM_PUBLICO, "whitelist_steam.png", config.CANAL_LOG_ID)

    if url_steam:
        embed_steam.set_image(url=url_steam)
    else:
        embed_steam.description = (
            "Jogos ficam ocultos por padrão no Steam. Pra liberar, mude suas "
            "configurações de privacidade do perfil:\n\n"
            "**1.** No seu Perfil Steam, clique em **Editar Perfil**\n"
            "**2.** Clique na aba **Minhas configurações de privacidade**\n"
            "**3.** Defina **Detalhes do jogo** como **Público**\n"
            "**4.** Desmarque **Sempre mantenha meu tempo total de jogo privado**\n\n"
            "*Pode levar alguns minutos até o cache atualizar depois da mudança.*"
        )

    embed_nome = discord.Embed(
        title="📝 Regras de Nome e Identidade",
        description=(
            "Os nomes têm poder. Evite nomes ofensivos, vulgares ou de mau gosto.\n\n"
            "**O nome no jogo e o apelido no Discord devem ser exatamente iguais.**\n"
            "*Exemplo: Morgnar*\n\n"
            "**Use apenas letras sem acento, sem espaços, números ou caracteres especiais.**\n\n"
            "Nomes considerados inapropriados podem resultar em recusa de acesso, "
            "solicitação de alteração obrigatória ou banimento, sem aviso prévio."
        ),
        color=config.COR_GLITNIR,
    )

    return [embed_steam, embed_nome]


class ContinuarWhitelistView(ui.View):
    def __init__(self):
        super().__init__(timeout=180)
        self.mensagem_para_apagar = None

    async def on_timeout(self):
        if self.mensagem_para_apagar:
            try:
                await self.mensagem_para_apagar.delete()
            except discord.NotFound:
                pass
            except discord.HTTPException as erro:
                print(f"Erro ao apagar mensagem de regras da whitelist expirada: {erro}")

    @ui.button(label="Já li, quero continuar", style=discord.ButtonStyle.success, custom_id="support:whitelist_continuar")
    async def continuar(self, interaction: discord.Interaction, button: ui.Button):
        await interaction.response.send_modal(CategoriaModal("Whitelist"))
        if self.mensagem_para_apagar:
            try:
                await self.mensagem_para_apagar.delete()
            except Exception as e:
                print(f"Erro ao apagar mensagem de regras da whitelist: {e}")


def embed_painel_whitelist() -> discord.Embed:
    embed = discord.Embed(
        title="📋 WHITELIST DE GLITNIR",
        description=(
            "# Junte-se à Glitnir!\n"
            "Este é o primeiro passo pra fazer parte da nossa comunidade Viking. "
            "Sua solicitação será analisada pela nossa equipe com todo cuidado.\n\n"
            "### ⚔️ Como funciona?\n"
            "Clique no botão **Solicitar Whitelist** logo abaixo. Antes do formulário, "
            "vamos te mostrar duas coisas importantes:\n"
            "> ✦ Como deixar seu perfil Steam **público**\n"
            "> ✦ As **regras de nome e identidade** do servidor\n\n"
            "*Leia tudo com atenção — isso evita atrasos na aprovação do seu acesso!*"
        ),
        color=config.COR_GLITNIR,
    )
    embed.set_footer(text="Servidor Glitnir • Que Odin guie sua jornada!")
    return embed


class WhitelistPanelView(ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @ui.button(label="Solicitar Whitelist", emoji="📋", style=discord.ButtonStyle.success, custom_id="support:whitelist_solicitar")
    async def solicitar(self, interaction: discord.Interaction, button: ui.Button):
        embeds = await embeds_regras_whitelist(interaction.client)
        view = ContinuarWhitelistView()
        await interaction.response.send_message(
            content="Leia as instruções abaixo com atenção antes de continuar:",
            embeds=embeds,
            view=view,
            ephemeral=True,
        )
        view.mensagem_para_apagar = await interaction.original_response()


class ValorDoacaoSelect(ui.Select):
    def __init__(self):
        options = [discord.SelectOption(label=valor) for valor in VALORES_DOACAO]
        super().__init__(placeholder="Escolha o valor da doação...", min_values=1, max_values=1, options=options, row=1)

    async def callback(self, interaction: discord.Interaction):
        valor_escolhido = self.values[0]
        respostas_extras = [("Qual o valor doado?", valor_escolhido)]
        await interaction.response.send_modal(
            CategoriaModal("Doações", respostas_extras, mensagens_para_apagar=self.view.mensagens_para_apagar)
        )


def embed_painel_doacao() -> discord.Embed:
    embed = discord.Embed(
        title="💙 Apoie o Servidor Glitnir",
        description=(
            "O Glitnir é um projeto mantido pela comunidade. Sua contribuição ajuda a custear "
            "a infraestrutura e apoiar as melhorias, atualizações e eventos do servidor.\n\n"
            "Como agradecimento pelo apoio, você recebe **Moedas Glitnir** de acordo com o valor doado. "
            "As moedas também podem ser obtidas jogando — não é necessário doar para consegui-las.\n\n"
            "━━━━━━━━━━━━━━━━━━━━\n\n"
            "### 💰 Como doar\n\n"
            "Clique em **Fazer Doação** para consultar os valores e acessar o PIX ou PayPal. "
            "Depois, escolha o valor e preencha o formulário.\n\n"
            "**Tenha em mãos:**\n\n"
            "👤 Seu nickname no jogo\n"
            "🆔 Sua SteamID\n"
            "📎 O comprovante de pagamento\n\n"
            "Após o envio, um ticket privado será aberto para a equipe conferir sua contribuição.\n\n"
            "━━━━━━━━━━━━━━━━━━━━\n\n"
            "💙 Obrigado por ajudar o Glitnir a continuar crescendo!"
        ),
        color=CORES_CATEGORIA.get("Doações", config.COR_GLITNIR),
    )
    if os.path.exists(IMAGEM_VALORES):
        embed.set_image(url="attachment://doacao_valores_glitnir.png")
    return embed


class DoacaoPanelView(ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @ui.button(label="Fazer Doação", emoji="💰", style=discord.ButtonStyle.success, custom_id="support:doacao_solicitar")
    async def solicitar(self, interaction: discord.Interaction, button: ui.Button):
        await enviar_opcoes_pagamento(
            interaction, ValorDoacaoSelect(), "Após pagar, escolha o valor e envie o comprovante no formulário."
        )


class PacoteVipSelect(ui.Select):
    def __init__(self):
        options = [discord.SelectOption(label=pacote) for pacote in PACOTES_VIP]
        super().__init__(placeholder="Escolha seu pacote VIP...", min_values=1, max_values=1, options=options, row=1)

    async def callback(self, interaction: discord.Interaction):
        pacote_escolhido = self.values[0]
        respostas_extras = [("Pacote VIP escolhido", pacote_escolhido)]
        await interaction.response.send_modal(
            CategoriaModal("VIP", respostas_extras, mensagens_para_apagar=self.view.mensagens_para_apagar)
        )


def embed_painel_vip() -> tuple[discord.Embed, discord.File | None]:
    embed = discord.Embed(
        title="👑 Pacotes VIP Glitnir",
        description=(
            "Escolha seu pacote e apoie o servidor!\n\n"
            "📦 Cada pacote contém os itens listados no seu próprio bloco. "
            "As quantidades de moedas **não são somadas** às dos pacotes anteriores.\n\n"
            "━━━━━━━━━━━━━━━━━━━━"
        ),
        color=CORES_CATEGORIA["VIP"],
    )
    ferramentas = (
        "• 1 Cultivador Eterno\n"
        "• 1 Enxada Eterna\n"
        "• 1 Foice Eterna\n"
    )
    asgard = ferramentas + "• 1 Martelo Dourado\n• 1 Portal Embalado\n"
    valhalla = asgard + "• 1 Selo do Baú\n• 1 Karve Embalado\n"
    embed.add_field(
        name="🛡️ Midgard · R$ 19,90",
        value=ferramentas + "\n🪙 **3 Moedas Glitnir**\n\n━━━━━━━━━━━━━━━━━━━━",
        inline=False,
    )
    embed.add_field(
        name="⚔️ Asgard · R$ 39,90",
        value=asgard + "\n🪙 **6 Moedas Glitnir**\n\n━━━━━━━━━━━━━━━━━━━━",
        inline=False,
    )
    embed.add_field(
        name="👑 Valhalla · R$ 59,90",
        value=valhalla + "\n🪙 **10 Moedas Glitnir**\n\n━━━━━━━━━━━━━━━━━━━━",
        inline=False,
    )
    embed.add_field(
        name="🔥 Ragnarok · R$ 100,00",
        value=(
            valhalla
            + "• 1 anel de montaria à escolha: **Javali, Fenris ou Lox de Gelo**\n"
            + "\n🪙 **15 Moedas Glitnir**\n\n━━━━━━━━━━━━━━━━━━━━"
        ),
        inline=False,
    )
    embed.add_field(
        name="Como adquirir",
        value="Clique em **Comprar VIP** para acessar o PIX ou PayPal, escolher o pacote e abrir seu ticket.",
        inline=False,
    )

    arquivo = None
    if os.path.exists(IMAGEM_VIP):
        arquivo = discord.File(IMAGEM_VIP, filename="glitnir_vip.png")
        embed.set_image(url="attachment://glitnir_vip.png")

    return embed, arquivo


class VipPanelView(ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @ui.button(label="Comprar VIP", emoji="👑", style=discord.ButtonStyle.success, custom_id="support:vip_solicitar")
    async def solicitar(self, interaction: discord.Interaction, button: ui.Button):
        await enviar_opcoes_pagamento(
            interaction, PacoteVipSelect(), "Após pagar, escolha o pacote e envie o comprovante no formulário."
        )


class GuildaDropdown(ui.Select):
    def __init__(self):
        options = [
            discord.SelectOption(label="Chat de Guilda", emoji=EMOJIS["Chat de Guilda"]),
        ]
        super().__init__(
            placeholder="Escolha uma opção...",
            min_values=1,
            max_values=1,
            options=options,
            custom_id="guilda:dropdown",
        )

    async def callback(self, interaction: discord.Interaction):
        from cogs.guildas import DESCRICAO_PAINEL, PainelGuildas
        embed = discord.Embed(description=DESCRICAO_PAINEL, color=config.COR_GLITNIR)
        await interaction.response.edit_message(content=None, embed=embed, view=PainelGuildas())


class GuildaPanelView(ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        self.add_item(GuildaDropdown())


class SupportDropdown(ui.Select):
    def __init__(self):
        options = [
            discord.SelectOption(label=categoria, emoji=EMOJIS[categoria])
            for categoria in CATEGORIAS_MENU_PRINCIPAL
        ]
        super().__init__(
            placeholder="Selecione uma categoria de atendimento...",
            min_values=1,
            max_values=1,
            options=options,
            custom_id="support:dropdown",
        )

    async def callback(self, interaction: discord.Interaction):
        categoria = self.values[0]

        # Reseta o menu pro estado inicial, senão ele fica "preso" mostrando a última escolha
        # e a pessoa não consegue clicar na mesma categoria de novo.
        try:
            await interaction.message.edit(view=SupportPanelView())
        except Exception as e:
            print(f"Erro ao resetar o menu de suporte: {e}")

        await interaction.response.send_modal(CategoriaModal(categoria))


class SupportPanelView(ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        self.add_item(SupportDropdown())


class CartaNatalPanelView(ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @ui.button(label="Escrever carta", emoji="🎄", style=discord.ButtonStyle.success, custom_id="carta_natal:abrir")
    async def abrir_carta(self, interaction: discord.Interaction, button: ui.Button):
        await interaction.response.send_modal(CategoriaModal("Carta de Natal"))


class SupportCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.Cog.listener()
    async def on_ready(self):
        self.bot.add_view(SupportPanelView())
        self.bot.add_view(CartaNatalPanelView())
        self.bot.add_view(TicketControlView())
        self.bot.add_view(EntregaTicketView())
        self.bot.add_view(WhitelistPanelView())
        self.bot.add_view(WhitelistTicketView())
        self.bot.add_view(GuildaPanelView())
        self.bot.add_view(DoacaoPanelView())
        self.bot.add_view(VipPanelView())

    @commands.Cog.listener()
    async def on_member_remove(self, member: discord.Member):
        """Avisa dentro de qualquer ticket aberto do membro, caso ele saia do servidor."""
        guild = member.guild
        categorias_ids = set(config.CATEGORIAS_POR_TIPO.values())
        categorias_ids.add(config.SUPPORT_CATEGORY_ID)
        categorias_ids.discard(0)

        marcador = f":{member.id}"

        for categoria_id in categorias_ids:
            categoria = guild.get_channel(categoria_id)
            if not isinstance(categoria, discord.CategoryChannel):
                continue

            for canal in categoria.channels:
                if isinstance(canal, discord.TextChannel) and canal.topic and canal.topic.endswith(marcador):
                    embed = discord.Embed(
                        description=(
                            f"⚠️ **{member}** saiu do servidor Discord enquanto este chamado "
                            "ainda estava aberto."
                        ),
                        color=discord.Color.orange(),
                    )
                    try:
                        await canal.send(embed=embed)
                    except Exception as e:
                        print(f"Erro ao avisar saída no ticket {canal.name}: {e}")

    @commands.command(name="ticket_painel")
    @commands.has_permissions(administrator=True)
    async def ticket_painel(self, ctx: commands.Context):
        """Publica o painel de suporte com o menu de categorias."""
        embed, arquivo = embed_painel_suporte()
        if arquivo:
            await ctx.send(embed=embed, file=arquivo, view=SupportPanelView())
        else:
            await ctx.send(embed=embed, view=SupportPanelView())
        try:
            await ctx.message.delete()
        except Exception as e:
            print(f"Não consegui apagar a mensagem de comando (!ticket_painel): {e}")

    @commands.command(name="carta_natal_painel")
    @commands.has_permissions(administrator=True)
    async def carta_natal_painel(self, ctx: commands.Context):
        """Publica o painel de cartas para o Papai Noel."""
        embed = discord.Embed(
            title="🎄 Carta para o Papai Noel",
            description=(
                "❄️ O inverno chegou a **Glitnir**, e até os guerreiros mais valentes "
                "têm desejos guardados no coração.\n\n"
                "🎅 O Papai Noel está preparando sua jornada pelo reino e quer ouvir você! "
                "Conte suas aventuras, compartilhe seus desejos e escreva uma carta cheia do espírito de Natal.\n\n"
                "💌 Clique em **Escrever carta**, informe seu nome no jogo e deixe sua mensagem. "
                "Sua carta será aberta em um canal privado para você e a equipe.\n\n"
                "⚔️ Que a magia do Natal ilumine sua jornada por Glitnir!"
            ),
            color=discord.Color.red(),
        )
        await ctx.send(embed=embed, view=CartaNatalPanelView())
        try:
            await ctx.message.delete()
        except discord.HTTPException as e:
            print(f"Não consegui apagar a mensagem de comando (!carta_natal_painel): {e}")

    @commands.command(name="whitelist_painel")
    @commands.has_permissions(administrator=True)
    async def whitelist_painel(self, ctx: commands.Context):
        """Publica o painel dedicado de solicitação de whitelist."""
        await ctx.send(embed=embed_painel_whitelist(), view=WhitelistPanelView())
        try:
            await ctx.message.delete()
        except Exception as e:
            print(f"Não consegui apagar a mensagem de comando (!whitelist_painel): {e}")

    @commands.command(name="guilda_painel")
    @commands.has_permissions(administrator=True)
    async def guilda_painel(self, ctx: commands.Context):
        """Publica o painel para criação e consulta de guildas."""
        from cogs.guildas import DESCRICAO_PAINEL, PainelGuildas
        embed = discord.Embed(description=DESCRICAO_PAINEL, color=config.COR_GLITNIR)
        await ctx.send(embed=embed, view=PainelGuildas())
        try:
            await ctx.message.delete()
        except Exception as e:
            print(f"Não consegui apagar a mensagem de comando (!guilda_painel): {e}")

    @commands.command(name="doacao_painel")
    @commands.has_permissions(administrator=True)
    async def doacao_painel(self, ctx: commands.Context):
        """Publica o painel dedicado de Doações."""
        if os.path.exists(IMAGEM_VALORES):
            arquivo = discord.File(IMAGEM_VALORES, filename="doacao_valores_glitnir.png")
            await ctx.send(embed=embed_painel_doacao(), file=arquivo, view=DoacaoPanelView())
        else:
            await ctx.send(embed=embed_painel_doacao(), view=DoacaoPanelView())
        try:
            await ctx.message.delete()
        except Exception as e:
            print(f"Não consegui apagar a mensagem de comando (!doacao_painel): {e}")

    @commands.command(name="vip_painel")
    @commands.has_permissions(administrator=True)
    async def vip_painel(self, ctx: commands.Context):
        """Publica o painel dedicado de Pacotes VIP no canal atual."""
        embed, arquivo = embed_painel_vip()
        if arquivo:
            await ctx.send(embed=embed, file=arquivo, view=VipPanelView())
        else:
            await ctx.send(embed=embed, view=VipPanelView())
        try:
            await ctx.message.delete()
        except Exception as e:
            print(f"Não consegui apagar a mensagem de comando (!vip_painel): {e}")

    @commands.command(name="criar_ticket")
    @commands.has_permissions(administrator=True)
    async def criar_ticket_manual(
        self, ctx: commands.Context, categoria: str, membro: discord.Member, *, motivo: str = None
    ):
        """Cria um ticket manualmente pra um membro específico, sem passar pelo painel.
        Ex: !criar_ticket Suporte @Fulano Motivo do chamado (opcional)"""
        categorias_ativas = list(PERGUNTAS)
        if categoria not in categorias_ativas:
            categorias_validas = ", ".join(categorias_ativas)
            await ctx.send(
                f"Categoria inválida. Use uma dessas (com o nome exato): {categorias_validas}",
                delete_after=15,
            )
            return

        categoria_discord = obter_categoria_discord(ctx.guild, categoria)
        if not categoria_discord:
            await ctx.send(
                "Categoria de ticket não configurada pra esse tipo (verifique o .env).", delete_after=10
            )
            return

        marcador = f"{categoria}:{membro.id}"
        for canal_existente in categoria_discord.channels:
            if isinstance(canal_existente, discord.TextChannel) and canal_existente.topic and canal_existente.topic.startswith(marcador):
                await ctx.send(
                    f"{membro.mention} já tem um chamado de **{categoria}** aberto: {canal_existente.mention}",
                    delete_after=10,
                )
                return

        nome_base = f"carta-{membro.display_name}" if categoria == "Carta de Natal" else f"{categoria} ({membro.display_name})"
        nome_canal = _slug_canal(nome_base)[:90]

        overwrites = {
            ctx.guild.default_role: discord.PermissionOverwrite(view_channel=False),
            membro: discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True),
            ctx.guild.me: discord.PermissionOverwrite(
                view_channel=True, send_messages=True, read_message_history=True, manage_channels=True
            ),
        }
        if config.CARGOS_ADM_ID:
            for staff_role_id in config.CARGOS_ADM_ID:
                staff_role = ctx.guild.get_role(staff_role_id)
                if staff_role:
                    overwrites[staff_role] = discord.PermissionOverwrite(
                        view_channel=True, send_messages=True, read_message_history=True
                    )

        try:
            canal_ticket = await ctx.guild.create_text_channel(
                name=nome_canal,
                category=categoria_discord,
                overwrites=overwrites,
                topic=marcador,
            )

            respostas = []
            if motivo:
                respostas.append(("Motivo (aberto pela equipe)", motivo))

            view_do_ticket = view_controle_ticket(categoria)
            mencoes, permissoes_mencao = mencoes_abertura_ticket(categoria, membro)
            await canal_ticket.send(
                content=mencoes,
                embed=embed_boas_vindas_ticket(categoria, membro, respostas),
                view=view_do_ticket,
                allowed_mentions=permissoes_mencao,
            )

            await ctx.send(
                f"✅ Ticket de **{categoria}** criado pra {membro.mention}: {canal_ticket.mention}",
                delete_after=10,
            )

            await send_log(
                self.bot, "Suporte: Aberto (manual)",
                f"Abriu manualmente um chamado de {categoria} pra {membro.mention}",
                user=ctx.author, cor=CORES_CATEGORIA.get(categoria), channel_id=config.LOG_ABERTOS_ID,
            )
        except Exception as e:
            await ctx.send(f"❌ Erro ao criar ticket: {e}", delete_after=15)
            return

        try:
            await ctx.message.delete()
        except Exception as e:
            print(f"Não consegui apagar a mensagem de comando (!criar_ticket): {e}")

    @commands.command(name="fechar")
    @commands.has_permissions(administrator=True)
    async def fechar(self, ctx: commands.Context):
        """Encerra manualmente o chamado de suporte no canal atual."""
        categorias_validas = set(config.CATEGORIAS_POR_TIPO.values())
        categorias_validas.add(config.SUPPORT_CATEGORY_ID)
        categorias_validas.discard(0)

        eh_canal_de_ticket = (
            isinstance(ctx.channel, discord.TextChannel)
            and ctx.channel.category_id in categorias_validas
            and ctx.channel.topic
            and ":" in ctx.channel.topic
        )
        if eh_canal_de_ticket:
            await ctx.send("Encerrando chamado e arquivando logs...")
            await process_ticket_closure(self.bot, ctx.channel, ctx.author)


async def setup(bot):
    await bot.add_cog(SupportCog(bot))
