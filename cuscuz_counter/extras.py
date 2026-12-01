from __future__ import annotations

import math

import discord

from .models import CussLeaderboardPage, CussUserStats

PAGE_SIZE = 10


def n0(value: int) -> str:
    """Equivalente ao formato "N0" do C#, com ponto como separador de milhar (pt-BR)."""
    return f"{value:,}".replace(",", ".")


def get_total_pages(total_items: int) -> int:
    return max(1, math.ceil(total_items / PAGE_SIZE))


def build_leaderboard_container(
    data: CussLeaderboardPage, escopo: str
) -> discord.ui.Container:
    title = "Hall da Vergonha Global" if escopo == "global" else "Hall da Vergonha"
    children: list[discord.ui.Item] = [
        discord.ui.TextDisplay(f"# 🏆 {title}"),
        discord.ui.Separator(),
    ]

    if data.total_users == 0:
        children.append(
            discord.ui.TextDisplay(
                "Ainda não existem ocorrências registradas neste escopo."
            )
        )
    else:
        start = data.current_page * PAGE_SIZE
        medals = {1: "🥇", 2: "🥈", 3: "🥉"}

        lines = []
        for index, entry in enumerate(data.entries):
            position = start + index + 1
            marker = medals.get(position, f"**{position}.**")
            lines.append(f"{marker} <@{entry.user_id}> — **{n0(entry.occurrences)}**")

        first = start + 1
        last = start + len(data.entries)

        children.extend(
            [
                discord.ui.TextDisplay("\n".join(lines)),
                discord.ui.Separator(),
                discord.ui.TextDisplay(
                    f"-# Posições {first}–{last} de {n0(data.total_users)} usuários"
                    f" · Página {data.current_page + 1}/{data.total_pages}"
                ),
            ]
        )

    return discord.ui.Container(*children, accent_colour=discord.Color.gold())


def build_stats_container(
    stats: CussUserStats, user_id: int, escopo: str, page: int
) -> discord.ui.Container:
    total_pages = get_total_pages(len(stats.words))
    page_words = stats.words[page * PAGE_SIZE : (page + 1) * PAGE_SIZE]

    children: list[discord.ui.Item] = [
        discord.ui.TextDisplay("# 📊 Estatísticas de xingamentos"),
        discord.ui.TextDisplay(f"**Membro:** <@{user_id}>"),
        discord.ui.Separator(),
        discord.ui.TextDisplay(
            f"**Total de xingamentos:** {n0(stats.total_occurrences)}\n"
            f"**Palavras diferentes:** {n0(len(stats.words))}"
        ),
        discord.ui.Separator(),
    ]

    if not stats.words:
        children.append(
            discord.ui.TextDisplay(
                "Nenhum xingamento registrado para este membro neste escopo."
            )
        )
    else:
        lines = []
        for word in page_words:
            if escopo == "local" and word.is_active is False:
                formatted = f"~~{escape_markdown(word.word)}~~"
            else:
                formatted = f"`{word.word.replace('`', 'ˋ')}`"

            lines.append(f"{formatted} — **{n0(word.occurrences)}**")

        children.append(discord.ui.TextDisplay("\n".join(lines)))

    children.extend(
        [
            discord.ui.Separator(),
            discord.ui.TextDisplay(
                f"-# Página {page + 1}/{total_pages} · "
                f"Escopo: {'Global' if escopo == 'global' else 'Local'}"
            ),
        ]
    )

    return discord.ui.Container(*children, accent_colour=discord.Color.gold())


def try_parse_member_id(text: str) -> int | None:
    """Aceita `<@123>`, `<@!123>` ou só o ID numérico. Retorna None se inválido."""
    value = text.strip()

    if value.startswith("<@") and value.endswith(">"):
        value = value[2:-1]
        if value.startswith("!"):
            value = value[1:]

    if not (value.isascii() and value.isdigit()):
        return None

    user_id = int(value)
    # SQLite guarda inteiros com sinal de 64 bits; snowflakes cabem em 63.
    return user_id if 0 < user_id < 2**63 else None


def escape_markdown(value: str) -> str:
    return (
        value.replace("\\", "\\\\")
        .replace("*", "\\*")
        .replace("_", "\\_")
        .replace("~", "\\~")
        .replace("|", "\\|")
        .replace(">", "\\>")
    )
