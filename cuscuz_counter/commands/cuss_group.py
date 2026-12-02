from __future__ import annotations

import asyncio
import contextlib
import logging

import discord
from discord import app_commands

from .. import extras
from ..models import RescanProgress
from ..services import (
    CussStatisticsService,
    CussWordRemovalResult,
    CussWordService,
    MessageRescanService,
)
from .pagination import build_page_view, send_paged

log = logging.getLogger("cuscuz")

ESCOPO_CHOICES = [
    app_commands.Choice(name="Local", value="local"),
    app_commands.Choice(name="Global", value="global"),
]

DOTS = [".", "..", "..."]


class CussGroup(app_commands.Group):
    """Grupo `/cuss` — Gerenciamento do vocabulário do Cuscuz."""

    def __init__(
        self,
        cuss_word_service: CussWordService,
        rescan_service: MessageRescanService,
        statistics_service: CussStatisticsService,
    ) -> None:
        super().__init__(
            name="cuss",
            description="Gerenciamento do vocabulário do Cuscuz.",
            guild_only=True,
        )
        self._cuss_word_service = cuss_word_service
        self._rescan_service = rescan_service
        self._statistics_service = statistics_service

    # ---------- Ranking / estatísticas ----------

    @app_commands.command(name="leaderboard", description="Mostra o ranking de xingamentos.")
    @app_commands.describe(escopo="Define se o ranking será local ou global.")
    @app_commands.choices(escopo=ESCOPO_CHOICES)
    async def leaderboard(self, interaction: discord.Interaction, escopo: str = "local") -> None:
        guild_id = None if escopo == "global" else interaction.guild_id

        data = await self._statistics_service.get_leaderboard_page(guild_id)

        container = extras.build_leaderboard_container(data, escopo)
        view = build_page_view(
            container, "leaderboard", escopo, 0, data.current_page, data.total_pages
        )

        await send_paged(interaction, view)

    @app_commands.command(
        name="stats", description="Mostra as estatísticas de xingamentos de um membro."
    )
    @app_commands.describe(
        escopo="Define se as estatísticas serão locais ou globais.",
        membro="Membro mencionado ou ID. Deixe vazio para consultar a si mesmo.",
    )
    @app_commands.choices(escopo=ESCOPO_CHOICES)
    async def stats(
        self,
        interaction: discord.Interaction,
        escopo: str = "local",
        membro: str | None = None,
    ) -> None:
        if not membro or not membro.strip():
            user_id = interaction.user.id
        else:
            parsed = extras.try_parse_member_id(membro)
            if parsed is None:
                await interaction.response.send_message(
                    "Não consegui identificar esse membro. "
                    "Informe uma menção válida ou um ID numérico.",
                    ephemeral=True,
                )
                return
            user_id = parsed

        guild_id = None if escopo == "global" else interaction.guild_id

        stats = await self._statistics_service.get_user_stats(user_id, guild_id)

        total_pages = extras.get_total_pages(len(stats.words))
        page = 0

        container = extras.build_stats_container(stats, user_id, escopo, page)
        view = build_page_view(container, "stats", escopo, user_id, page, total_pages)

        await send_paged(interaction, view)

    # ---------- Vocabulário ----------

    @app_commands.command(name="add", description="Adiciona uma palavra ao vocabulário.")
    @app_commands.describe(palavra="A palavra a ser adicionada ao vocabulário.")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def add(self, interaction: discord.Interaction, palavra: str) -> None:
        palavra = palavra.strip().lower()

        if not palavra or len(palavra) > 64:
            await interaction.response.send_message(
                "A palavra precisa ter entre 1 e 64 caracteres.", ephemeral=True
            )
            return

        guild_id = interaction.guild_id
        if guild_id is None:
            await interaction.response.send_message(
                "Este comando só pode ser usado em um servidor.", ephemeral=True
            )
            return

        added = await self._cuss_word_service.add(guild_id, palavra)

        if not added:
            await interaction.response.send_message(
                f"A palavra `{palavra}` já está ativa.", ephemeral=True
            )
            return

        await interaction.response.send_message(
            f"A palavra `{palavra}` foi adicionada ao vocabulário!"
        )

    @app_commands.command(
        name="remove", description="Remove ou desativa uma palavra do vocabulário."
    )
    @app_commands.describe(palavra="A palavra a ser removida do vocabulário.")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def remove(self, interaction: discord.Interaction, palavra: str) -> None:
        guild_id = interaction.guild_id
        if guild_id is None:
            await interaction.response.send_message(
                "Este comando só pode ser usado em um servidor.", ephemeral=True
            )
            return

        result = await self._cuss_word_service.remove(guild_id, palavra)

        match result:
            case CussWordRemovalResult.NOT_FOUND:
                response = f"Não encontrei a palavra `{palavra}` no vocabulário ativo."
            case CussWordRemovalResult.DEACTIVATED:
                response = f"A palavra `{palavra}` foi desativada, mas seu histórico foi preservado."
            case CussWordRemovalResult.DELETED:
                response = f"A palavra `{palavra}` foi removida permanentemente do banco."
            case _:
                response = "Ocorreu um erro inesperado."

        await interaction.response.send_message(response, ephemeral=False)

    @app_commands.command(name="list", description="Lista as palavras ativas do vocabulário.")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def list_words(self, interaction: discord.Interaction) -> None:
        guild_id = interaction.guild_id
        if guild_id is None:
            await interaction.response.send_message(
                "Este comando só pode ser usado em um servidor.", ephemeral=True
            )
            return

        words = await self._cuss_word_service.get_all(guild_id)

        if not words:
            await interaction.response.send_message("O vocabulário está vazio.", ephemeral=True)
            return

        embed = discord.Embed(
            title="Vocabulário do Cuscuz",
            description="\n".join(f"• `{w.word}`" for w in words),
            color=discord.Color.gold(),
        )
        embed.set_footer(text=f"{len(words)} palavra(s) ativa(s)")

        await interaction.response.send_message(embed=embed, ephemeral=True)

    # ---------- Re-scan ----------

    @app_commands.command(
        name="rescan", description="Reanalisa o histórico de mensagens do servidor."
    )
    @app_commands.describe(
        limpar_desativados="Apaga ocorrências de palavras desativadas do histórico."
    )
    @app_commands.checks.has_permissions(manage_guild=True)
    async def rescan(
        self, interaction: discord.Interaction, limpar_desativados: bool = False
    ) -> None:
        guild = interaction.guild
        channel = interaction.channel
        if guild is None:
            await interaction.response.send_message(
                "Este comando só pode ser usado em um servidor.", ephemeral=True
            )
            return
        if not isinstance(channel, discord.abc.Messageable):
            await interaction.response.send_message(
                "Este comando precisa ser usado em um canal que aceite mensagens.",
                ephemeral=True,
            )
            return

        await interaction.response.defer(ephemeral=False)

        modo = (
            "limpar ocorrências desativadas"
            if limpar_desativados
            else "preservar ocorrências desativadas"
        )

        # A resposta da interação só vive 15 min, então ela serve só de aviso inicial.
        await interaction.edit_original_response(
            content="🔎 Re-scan iniciado! Acompanhe o progresso na mensagem abaixo."
        )

        # Mensagem normal do canal: editada com o token do bot, sem limite de tempo.
        status_message = await channel.send(f"## 🔎 Iniciando re-scan.\nModo: {modo}")

        current: RescanProgress | None = None

        async def on_progress(progress: RescanProgress) -> None:
            nonlocal current
            current = progress

        async def animate() -> None:
            frame = 0
            while True:
                await asyncio.sleep(1)

                p = current
                dots = DOTS[frame % len(DOTS)]
                frame += 1

                if p is None:
                    content = f"## 🔎 Iniciando re-scan{dots}\nModo: {modo}"
                else:
                    content = (
                        f"## 🔎 Re-scan em andamento{dots}\n"
                        f"Canal: **{p.current_channel}**\n"
                        f"Canais: {p.channels_processed}/{p.channels_total}\n"
                        f"Mensagens analisadas: {extras.n0(p.messages_processed)}\n"
                        f"Ocorrências ativas encontradas: {extras.n0(p.occurrences_found)}\n"
                        f"Canais ignorados: {p.channels_skipped}"
                    )

                try:
                    await status_message.edit(content=content)
                except Exception as ex:
                    # Uma edição que falha não pode matar a animação.
                    log.warning("[Rescan] Falha ao editar progresso: %s", ex)

        animation_task = asyncio.create_task(animate())

        async def stop_animation() -> None:
            animation_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await animation_task

        async def finish(content: str) -> None:
            try:
                await status_message.edit(content=content)
            except Exception as ex:
                # Plano B: se a edição falhar, manda uma mensagem nova para o resultado não se perder.
                log.warning("[Rescan] Falha ao editar mensagem final: %s", ex)
                await channel.send(content)

        try:
            result = await self._rescan_service.scan(guild, limpar_desativados, on_progress)

            await stop_animation()

            await finish(
                "## ✅ Re-scan concluído!\n"
                f"Canais processados: {result.channels_processed}/{result.channels_total}\n"
                f"Mensagens analisadas: {extras.n0(result.messages_processed)}\n"
                f"Ocorrências ativas encontradas: {extras.n0(result.occurrences_found)}\n"
                f"Canais ignorados: {result.channels_skipped}"
            )
        except Exception:
            log.exception("[Rescan] Erro geral")

            await stop_animation()

            await finish(
                "## ❌ O re-scan foi interrompido por um erro.\n"
                "Confira o console para mais detalhes."
            )
