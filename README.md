# CuscuzCounter (Python)

Port em Python do bot de Discord **CuscuzCounter** (originalmente C# / .NET 10 / Discord.Net / EF Core).
Conta xingamentos por servidor, com ranking, estatísticas por membro e re-scan do histórico.

## Requisitos

- Python 3.11+
- Um bot no [Discord Developer Portal](https://discord.com/developers/applications) com a **Message Content Intent** ligada (igual ao projeto em C#)

## Como rodar

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env             # e coloque o token em DISCORD_TOKEN
python -m cuscuz_counter
```

## Banco de dados

O schema é o **mesmo** do EF Core (`CussWords`, `TrackedMessages`, `CussOccurrences`, com os mesmos
índices e FKs). Para continuar com seus dados, copie o `cuscuz.db` do projeto C# para a raiz deste projeto
(ou aponte `CUSCUZ_DB_PATH` para ele). Se o arquivo não existir, as tabelas são criadas na primeira execução.

Não há migrations: o `create_all` só cria o que falta. Se o schema mudar no futuro, o caminho natural é o Alembic.

## Mapa C# → Python

| C#                                   | Python                                        |
|--------------------------------------|-----------------------------------------------|
| `Program.cs`                         | `cuscuz_counter/bot.py` (`CuscuzBot`)         |
| `Commands/CussWordModule.cs`         | `commands/cuss_group.py` + `commands/pagination.py` |
| `Extras.cs`                          | `extras.py` (+ botões em `commands/pagination.py`) |
| `Detectors/CussDetector.cs`          | `detectors/cuss_detector.py`                  |
| `Services/*`                         | `services/*`                                  |
| `Data/*` (DbContext, Seeder)         | `data/database.py`, `data/seeder.py`          |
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
