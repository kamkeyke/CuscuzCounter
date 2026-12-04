# CuscuzCounter (Python)

Port em Python do bot de Discord **CuscuzCounter** (originalmente C# / .NET 10 / Discord.Net / EF Core).
Conta xingamentos por servidor, com ranking, estatísticas por membro e re-scan do histórico.

## Requisitos

- Python 3.11+
- (Opcional) Um projeto no [Neon](https://neon.com) para o PostgreSQL
- Um bot no [Discord Developer Portal](https://discord.com/developers/applications) com a **Message Content Intent** ligada

## Como rodar

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env             # e coloque o token em DISCORD_TOKEN
python -m cuscuz_counter
```

## Banco de dados

O bot funciona com **dois** bancos, escolhidos pela variável `DATABASE_URL`:

| `DATABASE_URL`                      | Banco                                         |
|-------------------------------------|-----------------------------------------------|
| definida (`postgresql://...`)       | PostgreSQL — ex.: **Neon**                    |
| ausente                             | SQLite local (`cuscuz.db`, ou `CUSCUZ_DB_PATH`) |

As tabelas (`CussWords`, `TrackedMessages`, `CussOccurrences`) são criadas automaticamente na primeira
execução e têm o mesmo schema do EF Core. Não há migrations: se o schema mudar no futuro, o caminho natural é o Alembic.

### Usando o Neon

1. No console do Neon, clique em **Connect** e copie a connection string. Pode ser a direta ou a *pooled* (`-pooler`).
   Para um bot de um único processo, a direta é a mais simples; a pooled também funciona (o pooler do Neon aceita
   *prepared statements* em nível de protocolo, que é o que o asyncpg usa).
2. Coloque em `DATABASE_URL` (no `.env` local, ou nas variáveis de ambiente do painel da hospedagem).
3. Rode o bot normalmente.

**Não é preciso HTTPS.** A conexão com o Neon é o protocolo normal do Postgres, já criptografado com TLS
(`sslmode=require`), e o código verifica o certificado do servidor. O acesso via HTTPS/WebSocket do Neon
é o *serverless driver* de JavaScript, pensado para ambientes edge; um bot Python sempre ligado deve usar o asyncpg.
A hospedagem só precisa permitir conexões de saída na porta 5432.

O Neon suspende o compute ocioso (*scale-to-zero*). O pool já usa `pool_pre_ping` e `pool_recycle`, então
conexões derrubadas durante a suspensão são recriadas sozinhas; a primeira consulta depois de uma pausa longa pode demorar um pouco mais.

### Migrando o `cuscuz.db` atual para o Neon

```bash
# DATABASE_URL precisa estar definida (no .env ou no ambiente)
python -m cuscuz_counter.migrate_sqlite caminho/para/cuscuz.db
```

Copia tudo em uma única transação (ou migra tudo, ou nada), preserva os IDs e acerta as sequences do Postgres.
Recusa-se a rodar se o destino já tiver dados. Faça isso **com o bot parado**, para não perder mensagens no meio.

## Mapa C# → Python

| C#                                   | Python                                        |
|--------------------------------------|-----------------------------------------------|
| `Program.cs`                         | `cuscuz_counter/bot.py` (`CuscuzBot`)         |
| `Commands/CussWordModule.cs`         | `commands/cuss_group.py` + `commands/pagination.py` |
| `Extras.cs`                          | `extras.py` (+ botões em `commands/pagination.py`) |
| `Detectors/CussDetector.cs`          | `detectors/cuss_detector.py`                  |
| `Services/*`                         | `services/*`                                  |
| `Data/*` (DbContext, Seeder)         | `data/database.py`, `data/seeder.py`          |
| (novo)                               | `migrate_sqlite.py` (SQLite → Postgres)       |
| `Models/*`                           | `models/entities.py` (ORM), `models/statistics.py`, `models/rescan_progress.py` |
| user-secrets `Discord:Token`         | `.env` → `DISCORD_TOKEN`                      |
| `IDbContextFactory`                  | `async_sessionmaker` (SQLAlchemy 2 async)     |

## Pequenas diferenças em relação ao original

- **Servidor novo**: o vocabulário inicial agora também é semeado quando o bot **entra** num servidor (`on_guild_join`). No C# só acontecia para servidores já presentes na inicialização.
- **Edição/exclusão**: usa eventos *raw*, então funcionam mesmo para mensagens fora do cache. Atualizações sem `content` (ex.: embed de link carregando) são ignoradas em vez de zerar as ocorrências.
- **Permissão**: quem não tem *Gerenciar Servidor* recebe uma resposta clara em vez de "o aplicativo não respondeu".
- **Re-scan**: também varre o chat de canais de voz/palco (que o `on_message` já contabilizava) e usa `channel.history()`, que pagina de 100 em 100 sozinho.
- **Números**: `N0` virou separador de milhar com ponto (`1.234`), padrão pt-BR.
- **Slash commands**: sincronizados uma vez no `setup_hook` (e não a cada `Ready`).
- **Botões de página**: `discord.ui.DynamicItem` com o mesmo `custom_id` (`cuss:page:tipo,escopo,alvo,página`), então continuam funcionando após reiniciar o bot.
