# Glitnir Bot

Bot modular de Discord para a comunidade Glitnir de Valheim, desenvolvido em Python com Discord.py. Os comandos usam o prefixo `!`; membros interagem por painéis, botões e formulários.

Consulte [FUNCIONALIDADES.md](FUNCIONALIDADES.md) para todos os comandos, fluxos, permissões e limitações.

## Funcionalidades

- Boas-vindas e cargo inicial por reação.
- Tickets privados de dúvidas, suporte, whitelist, doações e VIP, com logs e transcrição no fechamento.
- Whitelist pelo Pterodactyl, com consulta de banimentos e acesso existente nos dois servidores.
- Cadastro persistente e listas de jogadores aprovados por servidor.
- Guildas com cargo, canal de voz, líder, vice e gestão de membros, nome, emoji e cor.
- Salas temporárias de voz com anfitrião, bloqueio de entrada, limite e transferência de gestão.
- Guia do Gale e atualização do código do modpack com aviso à comunidade.
- Status dos servidores via A2S e verificação de manutenção pelo Pterodactyl.
- Antispam, publicação de regras, cards de texto/imagem e anúncios de canais.
- **Painel de mensagens preservado:** `!painel_mensagens` publica mensagens imediatamente nos canais permitidos, com imagem opcional e `@everyone`.
- Ajuda e verificação de resposta por `!ping`.

Os módulos de autoatribuição de cargos, quiz e lembrete de boss foram removidos. O controle antigo de agendamento também foi removido. Os cargos de whitelist, apresentação e guildas continuam sendo gerenciados pelos respectivos sistemas.

## Instalação

1. Instale uma versão do Python compatível com as dependências e execute:

   ```powershell
   python -m pip install -r requirements.txt
   ```

2. Crie `.env` na raiz com as configurações necessárias. Não há `.env.example` nesta versão. Exemplo inicial:

   ```dotenv
   DISCORD_TOKEN=seu_token_do_bot
   DISCORD_ID=0
   BEM_VINDO_ID=0
   CANAL_COMECE_AQUI_ID=0
   APRESENTESE_ID=0
   CHAT_VOZ_ID=0
   SUPPORT_CATEGORY_ID=0
   CARGOS_ADM_ID=
   CANAL_LOG_ID=0
   ```

   Substitua os zeros pelos IDs. `APRESENTESE_ID` é um cargo; `CARGOS_ADM_ID` aceita IDs separados por vírgula. O exemplo não configura todos os recursos; veja a tabela abaixo.

3. No Discord Developer Portal, habilite **Message Content Intent** e **Server Members Intent**.
4. Conceda as permissões dos recursos utilizados: visualizar canais, enviar mensagens, ler histórico, inserir embeds, anexar arquivos, adicionar reações, fixar/apagar mensagens, gerenciar canais e cargos, mover membros, alterar apelidos, criar tópicos e mencionar `@everyone` nos avisos. O cargo do bot precisa estar acima dos cargos que gerencia.
5. Inicie:

   ```powershell
   python main.py
   ```

Reinicie o processo após atualizar o código ou as variáveis de ambiente. Não versione o `.env` nem exponha tokens e chaves de API.

## Configuração

| Recurso | Variáveis principais |
| --- | --- |
| Inicialização | `DISCORD_TOKEN`; `DISCORD_ID` identifica o servidor no diagnóstico inicial. |
| Entrada de membros | `BEM_VINDO_ID`, `CANAL_COMECE_AQUI_ID`, `APRESENTESE_ID`. |
| Salas temporárias | `CHAT_VOZ_ID`, canal-gatilho de criação. |
| Tickets | `SUPPORT_CATEGORY_ID` (alternativa: `CATEGORIA_SUPORTE_ID`), `CARGOS_ADM_ID`; categorias por tipo em `CATEGORIA_DUVIDAS_ID`, `CATEGORIA_SUPORTE_ID`, `CATEGORIA_DOACOES_ID`, `CATEGORIA_VIP_ID`, `CATEGORIA_WHITELIST_ID`. |
| Logs | `CANAL_LOG_ID`, `LOG_ABERTOS_ID`, `LOG_FECHADOS_ID`, `CANAL_AVISOS_ID`. Os três últimos usam o log geral quando ausentes. |
| Whitelist e cadastro | `CARGO_WHITELIST_ID`, `CANAL_LISTA_PLAYERS_ID`, `PLAYERS_DATABASE_URL` e integração Pterodactyl. |
| Pterodactyl | `PTERODACTYL_URL`, `PTERODACTYL_API_KEY`, `PTERODACTYL_SERVER_1_ID` (alternativa legada: `PTERODACTYL_SERVER_ID`), `PTERODACTYL_SERVER_2_ID`. |
| Caminhos remotos | `PTERODACTYL_WHITELIST_PATH`, `PTERODACTYL_BANLIST_PATH`. Padrões: `/.config/unity3d/IronGate/Valheim/permittedlist.txt` e `/.config/unity3d/IronGate/Valheim/bannedlist.txt`. |
| Guildas | `CATEGORIA_GUILDAS_ID`, `CARGO_REFERENCIA_GUILDAS_ID`. |
| Modpack | `CANAL_GUIA_MODPACK_ID`, `CANAL_AVISOS_INTERNOS_ID`. |
| Mensagens | `CANAL_BOT_MANAGER_ID`, `CANAL_AVISOS_INTERNOS_ID`, `CHAT_GERAL_ID`, `CANAL_ANUNCIOS_ID`, `CANAL_CHANGELOG_ID`, `CANAL_CHAT_ADMIN_ID`. |
| Status | `WORLD_BIOME`, padrão `Prado`; IP, portas, canal e mensagem estão em `cogs/status_servidores.py`. |

As consultas de whitelist e banimentos exigem os dois servidores configurados. O botão de aprovação do **Server 2 está desabilitado** na interface atual.

O cargo de referência de guildas deve ser diferente de `@everyone` e estar abaixo do cargo do bot. Novos cargos ficam abaixo da referência; cargos existentes não são reposicionados automaticamente.

## Comandos

Todos os comandos abaixo exigem Administrador, exceto `!ping` e `!help`. Cargos de staff configurados permitem editar tickets e aprovar whitelist pelos botões, mas não substituem a permissão administrativa dos comandos.

| Comando | Finalidade |
| --- | --- |
| `!ping` | Responde `pong`. |
| `!help [comando]` | Exibe ajuda conforme contexto e permissões. |
| `!testar_boasvindas` | Simula a recepção de um membro. |
| `!painel_apresentacao` | Publica e fixa o painel de reação para cargo inicial. |
| `!carta_natal_painel` | Publica o painel de cartas para o Papai Noel. Configure `CATEGORIA_CARTA_NATAL_ID` com o ID da categoria `carta-de-natal`. |
| `!ticket_painel` | Publica dúvidas e suporte. |
| `!whitelist_painel` | Publica solicitação de whitelist. |
| `!doacao_painel` | Publica doações. |
| `!vip_painel` | Publica pacotes VIP. |
| `!criar_ticket <categoria> @membro [motivo]` | Abre atendimento manual. Categorias com espaços devem ficar entre aspas. |
| `!fechar` | Arquiva e exclui o ticket atual reconhecido. |
| `!whitelist_test <SteamID64>` | Valida formato e mostra configuração local, sem consultar a API. |
| `!whitelist_add <SteamID64>` | Adiciona diretamente ao Server 1, sem consultar banimentos. |
| `!remover_cargo_whitelist` | Remove o cargo coletivamente, após confirmação. |
| `!lista_players` | Publica ou atualiza o cadastro de aprovados. |
| `!painel_cadastro_players` | Publica neste canal um painel administrativo para cadastro manual, sem alterar a whitelist. |
| `!guilda_painel` | Publica criação e consulta de guildas. |
| `!guilda_lider @membro` | Define líder no chat do canal de voz da guilda. |
| `!text [texto]` | Publica card com texto e/ou imagem anexada. |
| `!editar <ID da mensagem> <texto>` | Edita descrição de card do próprio bot no canal atual. |
| `!regras` | Publica `regras/codice.md`. |
| `!anunciar <IDs dos canais>` | Anuncia canais com `@everyone`. |
| `!painel_mensagens` | Publica enviador imediato em `CANAL_BOT_MANAGER_ID`. |
| `!guia_modpack` | Publica o guia no canal configurado. |
| `!painel_modpack` | Publica controles do código do modpack. |

## Persistência e operação

### PostgreSQL e migração dos jogadores

O cadastro e as referências das mensagens do painel usam PostgreSQL. Configure `PLAYERS_DATABASE_URL` no `.env` como a URL privada fornecida pela Discloud; ela contém a senha e não deve ser compartilhada nem enviada ao Git. Na Discloud, a aplicação deve estar no mesmo cluster do banco e com VLAN habilitada. A conexão exige o pacote incluído em `requirements.txt`. Não há fallback silencioso para SQLite se o banco estiver indisponível.

Para migrar uma instalação existente, preserve um backup consistente de `data/players_whitelist.sqlite3` e execute o procedimento com o bot e quaisquer outros gravadores desligados:

1. Disponibilize os arquivos desta versão e suas dependências no ambiente que tem acesso privado ao PostgreSQL e ao SQLite original, sem iniciar o bot. Configure `PLAYERS_DATABASE_URL` nesse ambiente.
2. Execute `python migrar_players_postgres.py`. Use `--sqlite CAMINHO` para especificar outro local do backup.
3. O comando copia jogadores e referências do painel numa transação, verifica as quantidades e não modifica o SQLite. O destino precisa estar vazio; caso contrário, ele cancela sem substituir dados.
4. Confirme a mensagem de sucesso e as quantidades antes de iniciar o bot atualizado. Guarde o backup até validar a listagem e os registros no Discord.

O comando não inicia o bot. A maneira de executá-lo com o processo do bot parado depende das opções de console da hospedagem; caso ela não permita isso, use um processo temporário no mesmo ambiente com VLAN e com acesso à cópia do SQLite. Não inicie a nova versão antes da migração. Se o SQLite estiver presente e não houver registro de migração concluída, o bot interromperá a inicialização para evitar usar uma lista vazia.

O cadastro manual exige administrador, membro existente na guild, SteamID64, nickname e servidor. Ele recusa conflitos de cadastro e atualiza o painel de listagem quando já estiver publicado. Não libera acesso nem modifica whitelist ou cargo.

Preserve e faça backup de `data/` nas atualizações e reinstalações:

| Arquivo | Conteúdo |
| --- | --- |
| `players_whitelist.sqlite3` | Banco anterior dos jogadores; preserve como backup após migrar para PostgreSQL. |
| `guildas.json` | Canais, cargos, líderes, vices e painéis. |
| `voice_rooms.json` | Salas temporárias e anfitriões. |
| `painel_apresentacao.json` | Referência do painel de reação. |
| `modpack.json` | Código e referências do guia e painel. |
| `image_cache.json` | Referências de imagens hospedadas no Discord. |

Os nomes desses arquivos de dados foram mantidos para preservar a leitura dos registros existentes.

- A lista registra aprovações feitas pelo bot; não importa aprovações antigas nem associa ao Discord as adições por `!whitelist_add`.
- Remover o cargo de whitelist não altera arquivos de acesso dos servidores nem apaga o cadastro.
- Depois de mudar o canal da lista, execute `!lista_players`; depois de mudar o canal do guia, publique novamente com `!guia_modpack`.
- O modpack publica códigos e instruções, sem instalar mods. Confirmar entrega de doações/VIP registra o atendimento, sem entregar itens ou verificar pagamentos.
- Tickets transcrevem até 500 mensagens a partir das mais antigas e links de anexos. A exclusão ainda pode ocorrer se o log falhar; não há garantia de cópia integral.
- O status normalmente atualiza a cada minuto; após cinco rodadas consecutivas com algum servidor sem resposta, passa a cinco minutos. O bioma é configurado, não detectado.
- Não há rotina automática de backup. Alguns links de canais estão fixados no código e precisam ser revisados ao adaptar o bot para outro Discord.

## Organização dos arquivos

| Arquivo | Responsabilidade |
| --- | --- |
| `main.py` | Inicialização e módulos carregados. |
| `config.py` | Variáveis de ambiente e constantes. |
| `cogs/ajuda.py` | Ajuda personalizada. |
| `cogs/mensagens.py` | Painel de envio imediato de mensagens. |
| `cogs/anti_spam.py` | Remoção de mensagens suspeitas. |
| `cogs/anuncios.py` | Anúncios de canais. |
| `cogs/cargo_inicial.py` | Cargo de apresentação por reação. |
| `cogs/boas_vindas.py` | Recepção de membros. |
| `cogs/guildas.py` | Gestão de guildas. |
| `cogs/lista_jogadores.py` | Cadastro e publicação de aprovados. |
| `cogs/modpack.py` | Guia e código do Gale. |
| `cogs/ping.py` | Verificação de resposta. |
| `cogs/status_servidores.py` | Monitoramento A2S e manutenção. |
| `cogs/tickets.py` | Atendimento, doações, VIP e aprovação de whitelist. |
| `cogs/publicacoes.py` | Cards e publicação de regras. |
| `cogs/salas_voz.py` | Salas temporárias e anfitriões. |
| `cogs/whitelist.py` | Integração com arquivos do Pterodactyl. |
| `utils/armazenamento.py` | Leitura e gravação de JSON. |
| `utils/logs.py` | Envio de logs no Discord. |
| `utils/cache_imagens.py` | Reaproveitamento de imagens hospedadas. |
| `diagnostico_whitelist_pterodactyl.py` | Diagnóstico separado da integração. |
| `assets/` | Imagens de painéis e guias. |
| `regras/codice.md` | Texto publicado por `!regras`. |
| `FUNCIONALIDADES.md` | Documentação detalhada. |
| `requirements.txt` | Dependências Python. |
| `discloud.config` | Hospedagem: `main.py`, nome `PingBot`, 100 MB e reinício automático. |

O arquivo `status_message.json` da raiz não é lido pelo módulo atual de status.

## Diagnóstico e extensão

`diagnostico_whitelist_pterodactyl.py` consulta a API de verdade e usa `PTERODACTYL_SERVER_ID`, URL, chave e caminho da whitelist. Por padrão, apenas lê. `PTERODACTYL_TEST_STEAM_ID` define a SteamID consultada; `PTERODACTYL_TEST_WRITE=true` permite acrescentá-la se ausente.

Para adicionar uma funcionalidade, crie um módulo em `cogs/` com `async def setup(bot)`, registre o Cog por `await bot.add_cog(...)` e inclua o caminho na lista `EXTENSIONS` de `main.py`. Atualize a ajuda e a documentação quando adicionar comandos.
