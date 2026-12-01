from __future__ import annotations

import asyncio
import logging

import discord
from discord import app_commands

from .commands import CussGroup, PageButton
from .config import get_database_path, load_token
from .data import Database, seed_guild
from .detectors.cuss_detector import CussDetector
from .services import (
    CussStatisticsService,
    CussWordService,
    MessageRescanService,
    MessageTrackingService,
)

log = logging.getLogger("cuscuz")


class CuscuzBot(discord.Client):
    def __init__(self, database: Database) -> None:
        intents = discord.Intents.none()
        intents.guilds = True
        intents.guild_messages = True
        intents.message_content = True

        super().__init__(intents=intents)

        self.database = database
        self.tree = app_commands.CommandTree(self)
        self.tree.on_error = self._on_tree_error  # type: ignore[method-assign]

        self.detector = CussDetector()
        self.cuss_word_service = CussWordService(database.session_factory, self.detector)
        self.tracking_service = MessageTrackingService(database.session_factory, self.detector)
        self.rescan_service = MessageRescanService(self.tracking_service)
        self.statistics_service = CussStatisticsService(database.session_factory)

        self._initialized_guilds: set[int] = set()
        self._guild_init_lock = asyncio.Lock()

    # ---------- Ciclo de vida ----------

    async def setup_hook(self) -> None:
        await self.database.create_schema()

        self.add_dynamic_items(PageButton)
        self.tree.add_command(
            CussGroup(self.cuss_word_service, self.rescan_service, self.statistics_service)
        )

        # Registra os slash commands globalmente.
        await self.tree.sync()
        log.info("[DiscordLog] Comandos Slash registrados!")

    async def close(self) -> None:
        await super().close()
        await self.database.dispose()

    async def initialize_guild(self, guild: discord.Guild) -> None:
        async with self._guild_init_lock:
            if guild.id in self._initialized_guilds:
                return

            async with self.database.session_factory() as session:
                await seed_guild(session, guild.id)

            await self.cuss_word_service.refresh_detector(guild.id)

            # Só marca como inicializado se tudo deu certo (permite tentar de novo).
            self._initialized_guilds.add(guild.id)

            log.info("[Guild] Vocabulário inicializado: %s (%s)", guild.name, guild.id)

    # ---------- Eventos ----------

    async def on_ready(self) -> None:
        for guild in self.guilds:
            await self.initialize_guild(guild)

    async def on_guild_available(self, guild: discord.Guild) -> None:
        await self.initialize_guild(guild)

    async def on_guild_join(self, guild: discord.Guild) -> None:
        # O bot foi adicionado a um servidor novo: semeia o vocabulário dele também.
        await self.initialize_guild(guild)

    async def on_message(self, message: discord.Message) -> None:
        if message.author.bot:
            return

        if self.user is not None and any(u.id == self.user.id for u in message.mentions):
            await message.channel.send("Konichiwa oni-chaaannnn :3")

        channel_name = getattr(message.channel, "name", None) or "DM"
        log.info("[%s] %s: %s", channel_name, message.author.name, message.content)

        # Só monitora mensagens de servidores.
        if message.guild is None:
            return

        guild_id = message.guild.id

        await self.tracking_service.track_message(
            guild_id,
            message.id,
            message.author.id,
            message.channel.id,
            message.created_at,
            message.content,
        )

        log.info(
            "[MessageReceived] %d xingamentos detectados!",
            len(self.detector.detect(guild_id, message.content)),
        )

    async def on_raw_message_edit(self, payload: discord.RawMessageUpdateEvent) -> None:
        # Usa o evento "raw" para pegar edições de mensagens fora do cache.
        if payload.guild_id is None:
            return

        data = payload.data

        # Atualizações sem conteúdo (ex.: embed de link carregando) não são edições.
        if "content" not in data:
            return

        if data.get("author", {}).get("bot"):
            return

        log.info("[MessageUpdated] Mensagem %s editada.", payload.message_id)

        await self.tracking_service.update_message(
            payload.guild_id, payload.message_id, data["content"]
        )

    async def on_raw_message_delete(self, payload: discord.RawMessageDeleteEvent) -> None:
        log.info("[MessageDeleted] Mensagem %s apagada.", payload.message_id)

        await self.tracking_service.delete_message(payload.message_id)

    # ---------- Erros dos slash commands ----------

    async def _on_tree_error(
        self, interaction: discord.Interaction, error: app_commands.AppCommandError
    ) -> None:
        if isinstance(error, app_commands.MissingPermissions):
            await self._reply_ephemeral(
                interaction, "Você precisa da permissão **Gerenciar Servidor** para usar este comando."
            )
            return

        command_name = interaction.command.name if interaction.command else "desconhecido"
        log.error(
            "[InteractionService-ERROR] Comando: %s\nErro: %s",
            command_name,
            error,
            exc_info=error,
        )

        await self._reply_ephemeral(interaction, "Ocorreu um erro inesperado.")

    @staticmethod
    async def _reply_ephemeral(interaction: discord.Interaction, content: str) -> None:
        try:
            if interaction.response.is_done():
                await interaction.followup.send(content, ephemeral=True)
            else:
                await interaction.response.send_message(content, ephemeral=True)
        except discord.HTTPException:
            pass


def run() -> None:
    token = load_token()
    bot = CuscuzBot(Database(get_database_path()))
    bot.run(token)
