from __future__ import annotations

import logging
from collections.abc import AsyncIterator, Awaitable, Callable

import discord

from ..models import RescanProgress
from .message_tracking_service import MessageTrackingService

log = logging.getLogger("cuscuz")

PROGRESS_UPDATE_INTERVAL = 250

ProgressCallback = Callable[[RescanProgress], Awaitable[None]]


class MessageRescanService:
    def __init__(self, tracking_service: MessageTrackingService) -> None:
        self._tracking_service = tracking_service

    async def scan(
        self,
        guild: discord.Guild,
        clear_disabled: bool,
        on_progress: ProgressCallback | None = None,
    ) -> RescanProgress:
        progress = RescanProgress()

        # Canais de texto/anúncios + o chat de canais de voz e palco
        # (o on_message do bot também contabiliza mensagens desses chats).
        channels: dict[int, discord.abc.Messageable] = {}

        for channel in (*guild.text_channels, *guild.voice_channels, *guild.stage_channels):
            channels.setdefault(channel.id, channel)

        # Threads já conhecidas pelo cliente.
        for thread in guild.threads:
            channels.setdefault(thread.id, thread)

        await self._add_threads(guild, channels)

        progress.channels_total = len(channels)
        last_progress_update = 0

        async def throttled_progress() -> None:
            nonlocal last_progress_update

            if on_progress is None:
                return

            if progress.messages_processed - last_progress_update < PROGRESS_UPDATE_INTERVAL:
                return

            last_progress_update = progress.messages_processed
            await on_progress(progress)

        for channel in list(channels.values()):
            progress.current_channel = channel.name  # type: ignore[attr-defined]

            try:
                await self._scan_channel(
                    guild.id, channel, clear_disabled, progress, throttled_progress
                )
                progress.channels_processed += 1
            except discord.HTTPException as ex:
                # Um canal inacessível não deve cancelar o scan inteiro.
                progress.channels_skipped += 1
                log.warning("[MessageRescan] Canal ignorado: %s (%s)", progress.current_channel, ex)
            except Exception:
                progress.channels_skipped += 1
                log.exception("[MessageRescan] Erro no canal %s", progress.current_channel)

            if on_progress is not None:
                await on_progress(progress)

        return progress

    async def _scan_channel(
        self,
        guild_id: int,
        channel: discord.abc.Messageable,
        clear_disabled: bool,
        progress: RescanProgress,
        on_progress: Callable[[], Awaitable[None]],
    ) -> None:
        # O history() já pagina de 100 em 100 (do mais novo para o mais antigo).
        async for message in channel.history(limit=None):  # type: ignore[attr-defined]
            # O Cuscuz não contabiliza mensagens de outros bots.
            # TODO: Talvez fazer contar o Markov depois.
            if message.author.bot:
                continue

            occurrences = await self._tracking_service.rescan_message(
                guild_id,
                message.id,
                message.author.id,
                channel.id,  # type: ignore[attr-defined]
                message.created_at,
                message.content or "",
                clear_disabled,
            )

            progress.messages_processed += 1
            progress.occurrences_found += occurrences

            await on_progress()

    @staticmethod
    async def _add_threads(
        guild: discord.Guild, channels: dict[int, discord.abc.Messageable]
    ) -> None:
        # Canais de texto, anúncios e fóruns que podem conter threads.
        containers: list[discord.TextChannel | discord.ForumChannel] = [
            *guild.text_channels,
            *guild.forums,
        ]

        # Threads ativas do servidor inteiro (uma única chamada na API).
        try:
            for thread in await guild.active_threads():
                channels.setdefault(thread.id, thread)
        except discord.HTTPException as ex:
            log.warning("[MessageRescan] Não foi possível listar threads ativas: %s", ex)

        async def collect(iterator: AsyncIterator[discord.Thread]) -> None:
            async for thread in iterator:
                channels.setdefault(thread.id, thread)

        for container in containers:
            log.info(
                "[MessageRescan] Container: %s | Tipo: %s",
                container.name,
                type(container).__name__,
            )

            try:
                await collect(container.archived_threads(limit=None))
            except discord.HTTPException as ex:
                log.warning(
                    "[MessageRescan] Não foi possível listar threads públicas arquivadas de %s: %s",
                    container.name,
                    ex,
                )

            # Fóruns só têm threads públicas arquivadas.
            if not isinstance(container, discord.TextChannel):
                continue

            try:
                await collect(container.archived_threads(private=True, limit=None))
            except discord.HTTPException:
                # Sem "Gerenciar Threads": tenta só as privadas em que o bot entrou.
                try:
                    await collect(
                        container.archived_threads(private=True, joined=True, limit=None)
                    )
                except discord.HTTPException as ex:
                    log.warning(
                        "[MessageRescan] Não foi possível listar threads de %s: %s",
                        container.name,
                        ex,
                    )
