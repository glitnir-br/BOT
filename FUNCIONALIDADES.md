# Funcionalidades do Glitnir Bot

Documento baseado no código do projeto em 29/11/2026. Descreve o comportamento implementado; não confirma que o bot esteja online nem que os canais, cargos e integrações estejam configurados na hospedagem.

## 1. Visão geral

O Glitnir Bot é um bot de Discord para a comunidade de Valheim. Organiza a entrada de membros, atendimento, acesso ao jogo, guildas, salas de voz, publicações e informações dos servidores.

Os comandos usam o prefixo `!`. Os painéis permitem que membros executem ações por botões, menus e formulários, sem escrever comandos.

O `main.py` carrega 14 módulos: ping, salas de voz, suporte, apresentação, anúncios, texto, boas-vindas, antispam, enviador de mensagens, status dos servidores, whitelist, lista de jogadores, guildas e modpack. A ajuda é configurada separadamente. O módulo de autoatribuição de cargos foi removido.

Os recursos de quiz, lembrete de boss e controles antigos de agendamento foram removidos. O painel de mensagens permanece disponível para envio imediato.

## 2. Quem pode usar cada recurso

| Perfil | Acesso implementado |
| --- | --- |
| Membro | Ping, reação de apresentação e uso dos painéis públicos disponíveis. |
| Anfitrião de sala temporária | Controles da própria sala de voz. |
| Líder de guilda | Gestão de membros, vice, liderança, nome, emoji, cor e exclusão da própria guilda. |
| Vice-líder de guilda | Adição e remoção de membros. |
| Staff | Administradores ou membros com algum cargo de `CARGOS_ADM_ID`; podem editar dados de tickets e aprovar whitelist. |
| Administrador | Publicação dos painéis, comandos de gestão, fechamento de tickets e confirmação de entrega. |

Ter um cargo de staff configurado não concede, por si só, acesso aos comandos que exigem a permissão `Administrador` do Discord.

## 3. Boas-vindas e entrada na comunidade

### Mensagem automática de boas-vindas

**Código:** `cogs/boas_vindas.py`.

Quando alguém entra no Discord, o bot publica no canal `BEM_VINDO_ID` uma mensagem mencionando a pessoa, com avatar, total de membros e orientação para receber o cargo inicial, ler as regras e solicitar whitelist.

Se existir `assets/boas_vindas.png`, ela é incluída. Essa imagem não consta nos arquivos de assets examinados; a mensagem funciona sem ela. Alguns links de regras e whitelist estão fixados no código.

`!testar_boasvindas` simula a mensagem usando o administrador que executou o comando. Usa o canal configurado ou, se não houver ID configurado, o canal atual.

### Cargo inicial por reação

**Código:** `cogs/cargo_inicial.py`.

`!painel_apresentacao` publica e fixa a mensagem em `CANAL_COMECE_AQUI_ID`. Reagir com 🩸 concede o cargo `APRESENTESE_ID`; remover a reação remove o cargo.

O bot registra o painel por servidor e tenta reaproveitar a mensagem ao executar o comando novamente. As reações são tratadas por eventos que não dependem de a mensagem estar no cache.

## 4. Atendimento por tickets

**Código:** `cogs/tickets.py`.

### Abertura e privacidade

O membro usa um painel, responde a um formulário e recebe um canal de texto com acesso para ele, o bot e os cargos da equipe configurados. Administradores continuam tendo o acesso próprio da permissão administrativa do Discord.

Cada tipo usa sua categoria configurada; na ausência de uma específica, usa `SUPPORT_CATEGORY_ID`. O bot impede um segundo ticket do mesmo tipo para o mesmo membro ao encontrar o registro na categoria de destino.

O canal recebe um tópico que identifica tipo, proprietário e, em certos fluxos, aprovação ou confirmação de entrega. A primeira mensagem guarda as respostas do formulário. A abertura é registrada em log.

### Painéis e informações solicitadas

| Comando administrativo | Uso pelo membro | Informações |
| --- | --- | --- |
| `!ticket_painel` | Escolher Dúvidas ou Suporte | Dúvidas: descrição; Suporte: nickname e problema. |
| `!whitelist_painel` | Solicitar acesso ao jogo | Nickname, SteamID, experiência em outras seasons/amigos, confirmação de perfil público e preferência opcional de servidor. |
| `!doacao_painel` | Escolher valor e abrir atendimento | Nickname, SteamID e valor selecionado. |
| `!vip_painel` | Escolher pacote e enviar comprovante | Nickname, SteamID, servidor, pacote, comprovante obrigatório e montaria para Ragnarok. |
| `!envio_dados_painel` | Enviar informações para a equipe | Nome, SteamID e link/observação opcional sobre comprovante. |

Os painéis acima são publicados no canal em que o comando é usado. O envio de dados pede o comprovante também na mensagem do ticket; esse fluxo não usa o upload obrigatório do formulário VIP.

### Edição de informações

O botão **Editar**, disponível à staff, abre opções de nome e SteamID. O bot procura o campo correspondente no formulário original. Se o ticket não tiver esse campo, informa que não o encontrou.

A SteamID deve ter 17 dígitos. O nickname editado aceita somente letras sem acentos, espaços, números ou símbolos, com até 20 caracteres. A edição de nickname também tenta atualizar o apelido do proprietário no Discord. As alterações geram log.

### Criação manual

```text
!criar_ticket Suporte @membro Problema para entrar no servidor
!criar_ticket "Envio de Dados" @membro Enviar informações pendentes
```

Administradores podem abrir tickets de Dúvidas, Suporte, Doações, VIP, Whitelist e Envio de Dados. Categorias com espaços devem ficar entre aspas.

A criação manual não preenche os formulários dos painéis: registra o motivo opcional. Um ticket manual de whitelist pode não ter os campos necessários à aprovação automática.

### Fechamento e transcrição

Somente administradores fecham pelo botão **Fechar Ticket** ou pelo comando `!fechar`, usado dentro do ticket reconhecido.

O bot coleta até **500 mensagens**, começando pelas mais antigas, extrai o formulário da primeira mensagem e transcreve texto e links de anexos das seguintes. Envia um resumo ao canal `LOG_FECHADOS_ID` e tenta criar um tópico para a conversa, com arquivamento automático após uma semana. Se falhar a criação do tópico, tenta publicar a transcrição diretamente no canal de log.

Depois, tenta apagar o canal original. O arquivamento não baixa os anexos nem representa uma cópia integral de todos os tipos de conteúdo do Discord. A exclusão ainda é tentada quando não há canal de log ou quando ocorrem falhas de registro; portanto, o código não garante preservação completa do atendimento.

Há um aviso de saída do membro em tickets abertos. A implementação procura tópicos que terminem em `:<ID do membro>`; tickets com marcadores posteriores de aprovação ou entrega não atendem a essa condição.

## 5. Whitelist e integração com Pterodactyl

**Código:** `cogs/whitelist.py` e fluxo de whitelist em `cogs/tickets.py`.

### Solicitação pelo membro

1. O painel apresenta instruções de privacidade da Steam e regras de nome.
2. O membro confirma a leitura e preenche o formulário.
3. O bot exige nickname com somente letras sem acento, até 20 caracteres, e SteamID64 com 17 dígitos.
4. Consulta os arquivos de banidos dos dois servidores. Se encontrar a SteamID, bloqueia a abertura e avisa a equipe em `CANAL_AVISOS_ID`.
5. Consulta as whitelists dos dois servidores. Se a SteamID já estiver liberada em algum deles, informa onde e não abre novo ticket.
6. Se passar pelas verificações, cria o ticket para análise da staff.

**Os dois servidores precisam estar configurados para essas consultas**, mesmo com o botão de aprovação do Server 2 desabilitado. Falhas de consulta impedem a abertura. A privacidade do perfil Steam é solicitada ao usuário; não há consulta à API Steam para verificá-la automaticamente.

### Aprovação pela equipe

O ticket oferece **Server 1** e **Server 2**, mas **Server 2 está desabilitado na interface atual**.

Ao aprovar, o bot:

1. Valida staff, configuração, cargo e proprietário do ticket.
2. Lê a SteamID do formulário e a acrescenta à whitelist do servidor escolhido via API do Pterodactyl, preservando as linhas existentes e evitando duplicação da mesma ID.
3. Após sucesso da integração, concede o cargo `CARGO_WHITELIST_ID`.
4. Registra Discord, SteamID, nickname e servidor no cadastro de jogadores e tenta atualizar a lista publicada.
5. Marca o ticket como aprovado, tenta ajustar o apelido do Discord e envia orientações de entrada.
6. Gera log e desabilita os botões de aprovação e edição daquela mensagem.

Se a API falhar antes de atualizar o arquivo, não concede o cargo nem conclui a aprovação. Etapas posteriores no Discord e no cadastro podem falhar separadamente; não há transação única entre todos os serviços.

A consulta de banimentos acontece na abertura pelo formulário. A aprovação não refaz essa consulta, e a edição de SteamID valida o formato sem repetir a busca por banimentos ou whitelist existente.

### Comandos administrativos

| Comando | Efeito |
| --- | --- |
| `!whitelist_test <SteamID64>` | Valida o formato e mostra servidor/caminho da configuração local. Não chama a API. |
| `!whitelist_add <SteamID64>` | Adiciona diretamente ao Server 1. Não consulta banidos, não concede cargo e não cria vínculo com o Discord no cadastro. |
| `!remover_cargo_whitelist` | Após confirmação em até 60 segundos, remove o cargo de whitelist dos membros que o possuem; informa sucessos e falhas. |

A remoção coletiva afeta apenas o cargo no Discord: não remove SteamIDs dos arquivos de whitelist nem apaga o cadastro de jogadores. Só uma remoção pode acontecer por vez em cada servidor Discord.

### Arquivos remotos e ferramenta de diagnóstico

Os caminhos padrão são `/.config/unity3d/IronGate/Valheim/permittedlist.txt` e `/.config/unity3d/IronGate/Valheim/bannedlist.txt`. Podem ser alterados pelas variáveis de ambiente.

O script separado `diagnostico_whitelist_pterodactyl.py` consulta a API de verdade. Por padrão, apenas lê; com `PTERODACTYL_TEST_WRITE=true`, pode acrescentar a SteamID de teste. Não é um comando do Discord nem é executado pelo `main.py`.

## 6. Cadastro e lista de jogadores

**Código:** `cogs/lista_jogadores.py`.

`!lista_players` publica ou atualiza listas em `CANAL_LISTA_PLAYERS_ID`, separadas por Server 1 e Server 2. Cada entrada mostra menção ao Discord, nickname e SteamID. As listas são ordenadas pelo nickname, exibem quantidade de jogadores e são divididas em cards quando necessário.

O bot salva os IDs das mensagens para editá-las nas próximas atualizações, recria mensagens apagadas e remove mensagens excedentes quando a lista passa a precisar de menos cards. Novas aprovações de ticket atualizam automaticamente o painel já registrado no canal configurado.

Os dados ficam em `data/players_whitelist.sqlite3`. Cada combinação de servidor Discord, usuário e servidor de jogo tem um registro, atualizado em aprovações posteriores.

A lista representa aprovações cadastradas pelo bot. Não importa automaticamente o arquivo remoto, aprovações anteriores ou adições por `!whitelist_add`. Não é uma lista de jogadores online, nem é removida automaticamente quando alguém sai do Discord ou perde o cargo.

## 7. Guildas

**Código:** `cogs/guildas.py`; publicação do painel em `cogs/tickets.py`.

`!guilda_painel` publica o painel de criação e consulta. Qualquer membro com acesso pode escolher **Criar chat de guilda**, informar nome, exatamente um emoji Unicode e cor hexadecimal de seis dígitos, e confirmar.

O bot cria um cargo com membros exibidos separadamente, posiciona-o abaixo de `CARGO_REFERENCIA_GUILDAS_ID`, concede-o ao criador e cria um canal de voz em `CATEGORIA_GUILDAS_ID`. O criador vira líder. O canal fica visível para todos, mas a conexão é negada a `@everyone` e permitida ao cargo da guilda, respeitadas outras permissões do Discord.

O chat do canal de voz recebe um painel com membros, líder, vice e controles. **Minhas guildas** mostra as guildas registradas em que a pessoa possui o cargo e sua função em cada uma. Uma pessoa não pode liderar duas guildas ao mesmo tempo nesse Discord.

| Controle | Quem pode usar | Resultado |
| --- | --- | --- |
| Adicionar membro | Líder ou vice | Concede o cargo da guilda. |
| Remover membro | Líder ou vice | Remove o cargo; limpa o vice se ele for removido. O líder não pode ser removido por esse fluxo. |
| Selecionar vice-líder | Líder | Define um membro como vice. |
| Transferir liderança | Líder | Passa a liderança para membro elegível. |
| Editar nome, emoji e cor | Líder | Atualiza cargo e canal; formulário abre com os valores atuais. |
| Apagar guilda | Líder | Exige digitar o nome completo com emoji e exclui cargo e canal. |

Se o líder sair do Discord, o vice assume se ainda tiver o cargo e não liderar outra guilda. Caso contrário, fica sem líder até intervenção administrativa. O bot também verifica saídas de líderes ocorridas enquanto estava desligado.

`!guilda_lider @membro`, usado por administrador no chat do canal de voz da guilda, nomeia um membro elegível como líder.

Os registros ficam em `data/guildas.json`. As guildas são permanentes e não são apagadas simplesmente porque a chamada ficou vazia.

Existem formulários antigos de **Chat de Guilda** e **Território de Guilda** no suporte, com textos que pedem cinco membros. O painel atual usa a criação automática e **não exige cinco membros**. O comando manual de tickets exclui essas categorias, e a interação antiga de guilda encaminha para o painel novo. Não há demarcação automática de território no jogo.

## 8. Salas temporárias de voz

**Código:** `cogs/salas_voz.py`.

Ao entrar no canal-gatilho `CHAT_VOZ_ID`, o membro ganha uma nova sala na mesma categoria, chamada `Sala de <nome>`, é movido para ela e passa a ser anfitrião.

No chat da sala, os botões permitem ao anfitrião:

- Trancar ou destrancar a entrada, alterando a permissão de conexão de `@everyone`.
- Renomear a sala, com até 100 caracteres.
- Definir limite de participantes entre 0 e 99; 0 significa sem limite.
- Transferir a gestão para uma pessoa da chamada por um menu.

Se o anfitrião sair e ainda houver participantes, o bot escolhe aleatoriamente outro entre os membros restantes. Quando o último sai, apaga o canal e seu registro.

O estado fica em `data/voice_rooms.json`. Na inicialização, o bot limpa registros de canais inexistentes e salas registradas vazias. A cada dois minutos, uma limpeza adicional procura canais vazios com nome iniciado por `Sala de ` na categoria do gatilho. Essa busca pelo nome não recupera salas renomeadas cujo registro tenha sido perdido.

## 9. Autoatribuição de cargos (removida)

O arquivo do módulo, seu carregamento e a entrada na ajuda foram removidos. Após reiniciar o bot com esta versão, `!cargo_painel` deixa de estar disponível e menus antigos de autoatribuição deixam de ser atendidos. Mensagens dos painéis e cargos já concedidos permanecem no Discord. A atribuição de cargos por whitelist, apresentação e guildas continua funcionando pelos respectivos módulos.

## 10. Publicações e comunicação

### Cards de texto e imagem

**Código:** `cogs/publicacoes.py`.

- `!text Sua mensagem`: publica o texto em um card no canal atual. Pode incluir a primeira imagem anexada; também aceita somente imagem. Tenta apagar a mensagem do comando.
- `!editar <ID da mensagem> Novo texto`: substitui a descrição do primeiro card de uma mensagem do próprio bot no canal atual.
- `!regras`: lê `regras/codice.md`, divide pelas seções de primeiro nível e publica um card por seção, sem disparar menções. Valida os limites de título e descrição antes de enviar.

### Anúncio de canais

**Código:** `cogs/anuncios.py`.

`!anunciar <ID1> <ID2>` aceita IDs separados por espaços ou vírgulas. Publica no canal atual um anúncio temático com links para os canais encontrados e menção `@everyone`. Informa quais IDs foram ignorados.

### Enviador de mensagens da administração

**Código:** `cogs/mensagens.py`.

`!painel_mensagens` publica o painel em `CANAL_BOT_MANAGER_ID`. Administradores escolhem Avisos internos, Chat geral ou um dos outros canais permitidos: Anúncios, Anúncios do Sjar e Chat Admin.

O formulário recebe texto com até 4.000 caracteres e uma imagem opcional. O envio é **imediato**, em card com identificação do administrador e `@everyone` fora do card. O bot verifica as permissões de envio, embed, menção e, se necessário, anexos. Só o administrador que iniciou o envio pode continuar a seleção e o formulário.

Painéis antigos de envio de mensagens são convertidos para o enviador atual ao serem usados. O controle antigo de “Novo agendamento” foi removido. **Não há criação de agendamentos futuros nesse módulo.**

## 11. Guia e gerenciamento do modpack

**Código:** `cogs/modpack.py`.

`!guia_modpack` publica em `CANAL_GUIA_MODPACK_ID` um guia de instalação pelo Gale, com imagens de importação e inicialização, orientações de conexão, solução de problemas e código atual do perfil.

`!painel_modpack` publica no canal atual os controles administrativos:

- **Atualizar código:** aceita uma linha de até 200 caracteres, sem crases; edita o guia registrado, salva o código, atualiza o painel registrado e envia aviso com `@everyone` em `CANAL_AVISOS_INTERNOS_ID`.
- **Remover código:** pede confirmação em até 60 segundos, limpa o código no guia e no armazenamento e atualiza o painel. Esse fluxo não publica o aviso de nova versão.

É necessário publicar o guia antes de atualizá-lo. Executar `!guia_modpack` novamente cria uma nova publicação e passa a registrá-la como guia a atualizar; não remove automaticamente a anterior. O mesmo princípio vale para o painel administrativo registrado.

O estado fica em `data/modpack.json`. O bot distribui instruções e códigos: não instala mods nem atualiza arquivos do jogo dos membros ou do servidor.

## 12. Status dos servidores de Valheim

**Código:** `cogs/status_servidores.py`.

O bot consulta dois servidores via A2S e atualiza uma mensagem de status com:

- Online ou sem resposta à consulta.
- Jogadores atuais e capacidade máxima.
- Bioma definido em `WORLD_BIOME`, com padrão `Prado`.
- Estado de manutenção, consultando no Pterodactyl a existência do arquivo `/BepInEx/config/maintenance`.
- Horário da atualização e cor geral do painel.

Se A2S responder, mas a verificação de manutenção falhar, mostra “online · manutenção não verificada”. O bioma é uma configuração estática, não uma descoberta automática do mundo.

O intervalo normal é de 60 segundos. Depois de cinco rodadas consecutivas com algum servidor sem resposta, passa a 300 segundos; volta ao intervalo normal após uma rodada sem falhas de disponibilidade.

IP, portas, canal e mensagem do painel estão fixados no módulo. Não existe comando de Discord para configurá-los. Com o ID de mensagem atual, uma mensagem apagada apenas gera log de erro; não é recriada automaticamente. O arquivo `status_message.json` da raiz não é lido por esse módulo.

## 13. Antispam

**Código:** `cogs/anti_spam.py`.

O bot examina mensagens de membros em servidores e apaga as que contêm alguma expressão da lista de golpes, cassino e investimentos, ou que combinam link HTTP/HTTPS com pelo menos dois anexos.

Ignora bots, mensagens privadas e administradores. Depois de apagar, registra autor e canal no log. Não aplica banimento, expulsão ou timeout. A detecção usa trechos de texto e quantidade de anexos; não analisa o conteúdo visual nem oferece proteção geral contra flood.

## 14. Ping e ajuda

- `!ping`: responde `pong` para verificar se o bot está respondendo (`cogs/ping.py`).
- `!help`: monta ajuda administrativa por categorias, filtrando os comandos conforme as permissões no contexto (`cogs/ajuda.py`).
- `!help <comando>`: solicita a ajuda individual fornecida pelo mecanismo padrão do Discord.py.

A visão geral da ajuda não enumera todos os comandos: ping, diagnósticos de whitelist e teste de boas-vindas, por exemplo, não estão nas categorias exibidas. Um membro sem comandos administrativos pode receber a mensagem de que não há comandos administrativos disponíveis, mesmo podendo usar os painéis públicos e o ping.

## 15. Recursos removidos

Os módulos de autoatribuição de cargos, quiz e lembrete de boss foram removidos, assim como o controle antigo de agendamento. O painel `!painel_mensagens` continua funcionando para envio imediato. Os cargos de whitelist, apresentação e guildas continuam sendo gerenciados pelos próprios sistemas.

## 16. Referência de todos os comandos carregados

Todos os comandos abaixo exigem Administrador, exceto `!ping` e `!help`. A ajuda filtra o que pode ser exibido no contexto.

| Comando / sintaxe | Finalidade |
| --- | --- |
| `!ping` | Responder `pong`. |
| `!help [comando]` | Consultar ajuda. |
| `!testar_boasvindas` | Simular recepção de um membro. |
| `!painel_apresentacao` | Publicar e fixar painel de reação para cargo inicial. |
| `!ticket_painel` | Publicar atendimento de Dúvidas e Suporte. |
| `!whitelist_painel` | Publicar solicitação de whitelist. |
| `!doacao_painel` | Publicar doações. |
| `!vip_painel` | Publicar pacotes VIP. |
| `!envio_dados_painel` | Publicar envio de informações e comprovantes. |
| `!criar_ticket <categoria> @membro [motivo]` | Abrir ticket para outra pessoa. |
| `!fechar` | Arquivar e excluir o ticket atual reconhecido. |
| `!whitelist_test <SteamID64>` | Validar formato e exibir configuração local. |
| `!whitelist_add <SteamID64>` | Acrescentar SteamID ao Server 1. |
| `!remover_cargo_whitelist` | Remover coletivamente o cargo, após confirmação. |
| `!lista_players` | Publicar ou atualizar o cadastro de aprovados. |
| `!guilda_painel` | Publicar criação e consulta de guildas. |
| `!guilda_lider @membro` | Definir líder no chat da guilda. |
| `!text [texto]` | Publicar card com texto e/ou imagem anexada. |
| `!editar <ID da mensagem> <texto>` | Alterar a descrição de card do próprio bot. |
| `!regras` | Publicar o códice de regras. |
| `!anunciar <IDs dos canais>` | Anunciar canais com `@everyone`. |
| `!painel_mensagens` | Publicar enviador imediato no bot-manager. |
| `!guia_modpack` | Publicar guia de instalação no canal configurado. |
| `!painel_modpack` | Publicar controles do código do modpack. |

## 17. Doações, VIP e confirmação de entrega

Os valores abaixo são os definidos no código examinado, não uma consulta a uma loja externa.

| Doação | Moedas GC |
| --- | --- |
| R$ 15,00 | 4 |
| R$ 35,00 | 10 |
| R$ 50,00 | 18 |
| R$ 100,00 | 40 |
| R$ 250,00 | 120 |

| VIP | Preço | Conteúdo descrito no painel |
| --- | --- | --- |
| Midgard | R$ 19,90 | Cultivador Eterno, Enxada Eterna, Foice Eterna e 3 Moedas Glitnir. |
| Asgard | R$ 39,90 | As três ferramentas, Martelo Dourado, Portal Embalado e 6 moedas. |
| Valhalla | R$ 59,90 | Ferramentas, martelo, portal, Selo do Baú, Karve Embalado e 10 moedas. |
| Ragnarok | R$ 100,00 | Itens de Valhalla, anel de montaria à escolha entre Javali, Fenris e Lox de Gelo, e 15 moedas. |

As moedas de cada pacote são a quantidade total daquele nível, não a soma dos níveis anteriores. O bot apresenta imagens de valores e PIX quando disponíveis e abre o atendimento; não verifica pagamentos automaticamente.

Nos tickets VIP e Doações, **Confirmar entrega** permite a um administrador registrar que a entrega foi feita e enviar agradecimento mencionando o proprietário e orientando-o a conferir o correio no jogo. O botão é desabilitado e um marcador no tópico impede repetição mesmo após reiniciar. **O botão não entrega itens nem moedas no Valheim.**

## 18. Configurações necessárias

As configurações são lidas do ambiente, com suporte a `.env`. IDs ausentes normalmente viram zero; listas de cargos usam IDs separados por vírgula. Esta documentação não reproduz tokens ou chaves.

| Grupo | Variáveis e finalidade |
| --- | --- |
| Inicialização | `DISCORD_TOKEN`: autenticação; `DISCORD_ID`: servidor usado na mensagem de diagnóstico da inicialização. |
| Entrada | `BEM_VINDO_ID`, `CANAL_COMECE_AQUI_ID`, `APRESENTESE_ID` (este último é um cargo). |
| Voz | `CHAT_VOZ_ID`: canal-gatilho de salas. |
| Guildas | `CATEGORIA_GUILDAS_ID`, `CARGO_REFERENCIA_GUILDAS_ID`. |
| Equipe | `CARGOS_ADM_ID`: cargos com acesso aos tickets e reconhecimento como staff. |
| Categorias de tickets | `SUPPORT_CATEGORY_ID` ou `CATEGORIA_SUPORTE_ID` como alternativa; `CATEGORIA_DUVIDAS_ID`, `CATEGORIA_DOACOES_ID`, `CATEGORIA_VIP_ID`, `CATEGORIA_WHITELIST_ID`, `CATEGORIA_ENVIO_DADOS_ID`. VIP usa a categoria de doações se a própria não estiver definida. |
| Categorias antigas | `CATEGORIA_CHAT_GUILDA_ID`, `CATEGORIA_TERRITORIO_GUILDA_ID`: permanecem no mapa de configuração do suporte. |
| Whitelist no Discord | `CARGO_WHITELIST_ID`, `CANAL_LISTA_PLAYERS_ID`. |
| Pterodactyl | `PTERODACTYL_URL`, `PTERODACTYL_API_KEY`, `PTERODACTYL_SERVER_1_ID` ou o legado `PTERODACTYL_SERVER_ID`, e `PTERODACTYL_SERVER_2_ID`. |
| Caminhos remotos | `PTERODACTYL_WHITELIST_PATH`, `PTERODACTYL_BANLIST_PATH`. |
| Logs | `CANAL_LOG_ID`, `LOG_ABERTOS_ID`, `LOG_FECHADOS_ID`, `CANAL_AVISOS_ID`. Os três últimos usam o log geral como alternativa. |
| Comunicação | `CHAT_GERAL_ID`, `CANAL_BOT_MANAGER_ID`, `CANAL_AVISOS_INTERNOS_ID`, `CANAL_ANUNCIOS_ID`, `CANAL_ANUNCIOS_SJAR_ID`, `CANAL_CHAT_ADMIN_ID`. |
| Modpack | `CANAL_GUIA_MODPACK_ID` e canal de avisos internos. |
| Status | `WORLD_BIOME`; demais destinos e endereços estão no código de status. |
| Script de teste | `PTERODACTYL_TEST_STEAM_ID` e `PTERODACTYL_TEST_WRITE`; o script usa o ID legado `PTERODACTYL_SERVER_ID`. |

O bot ativa os intents de conteúdo das mensagens, membros e estados de voz. Para executar os recursos, precisa das permissões correspondentes: visualizar canais, enviar mensagens, ler histórico, inserir embeds, anexar arquivos, adicionar reações, fixar/apagar mensagens, gerenciar canais e cargos, mover membros, alterar apelidos, criar tópicos e mencionar `@everyone` conforme o fluxo. O cargo do bot deve ficar acima dos cargos que gerencia.

## 19. Persistência, logs e arquivos de apoio

| Arquivo / diretório | Conteúdo ou função |
| --- | --- |
| `data/players_whitelist.sqlite3` | Cadastro de jogadores e referências das mensagens das listas. |
| `data/guildas.json` | Canais, cargos, líder, vice e painel de cada guilda. |
| `data/voice_rooms.json` | Salas temporárias e respectivos anfitriões. |
| `data/painel_apresentacao.json` | Mensagem de reação registrada por Discord. |
| `data/modpack.json` | Código atual e referências do guia e painel. |
| `data/image_cache.json` | Referências de mensagens com imagens hospedadas no Discord. |
| Tópicos dos canais de ticket | Proprietário, tipo e marcadores de aprovação/entrega. |
| `assets/` | Imagens de painéis, PIX, VIP e instruções. |
| `regras/codice.md` | Texto publicado por `!regras`. |

`utils/armazenamento.py` lê e salva JSON em `data/`. `utils/logs.py` envia cards com data, autor, cor e ícone para logs. `utils/cache_imagens.py` hospeda imagens em um canal e recupera URLs atualizadas das mensagens existentes; considera o tamanho do arquivo para decidir se pode reaproveitá-lo.

Preservar `data/` nas atualizações mantém os vínculos e cadastros. Os logs de atendimento ficam no Discord, e os arquivos de whitelist e banidos ficam nos servidores acessados pelo Pterodactyl. Não há rotina automática de backup no código examinado.

## 20. Execução e limites desta documentação

O ponto de entrada é `python main.py`; dependências estão em `requirements.txt`. O projeto usa Discord.py, python-dotenv, tzdata, python-a2s, aiohttp e emoji. `discloud.config` configura a execução como bot, com `main.py`, 100 MB de RAM e reinício automático habilitado.

Esta análise foi feita por leitura do código, sem iniciar o bot, chamar serviços externos ou alterar configurações. “Carregado” significa incluído na inicialização do projeto; a disponibilidade real depende de credenciais, permissões, canais, cargos, arquivos e conectividade na instalação.
