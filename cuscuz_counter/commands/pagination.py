from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any, cast

import discord

from .. import extras

if TYPE_CHECKING:
    from ..bot import CuscuzBot


class PageButton(
    discord.ui.DynamicItem[discord.ui.Button[discord.ui.LayoutView]],
    template=r"cuss:page:(?P<kind>[^,]+),(?P<escopo>[^,]+),(?P<target>[^,]+),(?P<page>[^,]+)",
):
    """Botão de paginação persistente (sobrevive a reinícios do bot).

    Equivale ao `[ComponentInteraction("cuss:page:*,*,*,*")]` do C#: o estado
    todo vai no custom_id `cuss:page:{tipo},{escopo},{alvo},{página}`.
    """

    def __init__(
        self,
        kind: str,
        escopo: str,
        target_id: int | str,
        page: int | str,
        *,
        label: str = "",
        disabled: bool = False,
    ) -> None:
        self._kind = kind
        self._escopo = escopo
        self._target_text = str(target_id)
        self._page_text = str(page)

        super().__init__(
            discord.ui.Button(
                label=label,
                style=discord.ButtonStyle.secondary,
                custom_id=f"cuss:page:{kind},{escopo},{target_id},{page}",
                disabled=disabled,
            )
        )

    @classmethod
    async def from_custom_id(
        cls,
        interaction: discord.Interaction,
        item: discord.ui.Item[Any],
        match: re.Match[str],
        /,
    ) -> PageButton:
        del interaction, item
        return cls(match["kind"], match["escopo"], match["target"], match["page"])

    async def callback(self, interaction: discord.Interaction) -> None:  # type: ignore[override]
        bot: CuscuzBot = interaction.client  # type: ignore[assignment]

        try:
            requested_page = int(self._page_text)
        except ValueError:
            requested_page = -1

        if requested_page < 0:
            await interaction.response.send_message("Página inválida.", ephemeral=True)
            return

        if self._escopo not in ("local", "global"):
            await interaction.response.send_message("Escopo inválido.", ephemeral=True)
            return

        guild_id = None if self._escopo == "global" else interaction.guild_id

        if self._escopo == "local" and guild_id is None:
            await interaction.response.send_message(
                "Este comando só pode ser usado em servidores.", ephemeral=True
            )
            return

        if self._kind == "leaderboard":
            data = await bot.statistics_service.get_leaderboard_page(
                guild_id, requested_page, extras.PAGE_SIZE
            )

            container = extras.build_leaderboard_container(data, self._escopo)
            view = build_page_view(
                container,
                self._kind,
                self._escopo,
                0,
                data.current_page,
                data.total_pages,
            )

            await interaction.response.edit_message(
                content=None,
                embed=None,
                attachments=[],
                view=view,
                allowed_mentions=discord.AllowedMentions.none(),
            )
            return

        if self._kind == "stats":
            try:
                user_id = int(self._target_text)
            except ValueError:
                user_id = 0

            if user_id <= 0:
                await interaction.response.send_message("Membro inválido.", ephemeral=True)
                return

            stats = await bot.statistics_service.get_user_stats(user_id, guild_id)

            total_pages = extras.get_total_pages(len(stats.words))
            page = max(0, min(requested_page, total_pages - 1))

            container = extras.build_stats_container(stats, user_id, self._escopo, page)
            view = build_page_view(
                container, self._kind, self._escopo, user_id, page, total_pages
            )

            await interaction.response.edit_message(
                content=None,
                embed=None,
                attachments=[],
                view=view,
                allowed_mentions=discord.AllowedMentions.none(),
            )
            return

        await interaction.response.send_message(
            "Tipo de paginação desconhecido.", ephemeral=True
        )


def build_page_view(
    container: discord.ui.Container,
    kind: str,
    escopo: str,
    target_id: int,
    page: int,
    total_pages: int,
) -> discord.ui.LayoutView:
    """Monta uma mensagem Components V2 com o conteúdo e os botões de página."""
    view = discord.ui.LayoutView(timeout=None)

    if total_pages > 1:
        # DynamicItem is typed for both View variants; these buttons belong to this LayoutView.
        container.add_item(
            discord.ui.ActionRow(
                cast(
                    discord.ui.Item[discord.ui.LayoutView],
                    PageButton(
                        kind,
                        escopo,
                        target_id,
                        page - 1,
                        label="◀ Anterior",
                        disabled=page <= 0,
                    ),
                ),
                cast(
                    discord.ui.Item[discord.ui.LayoutView],
                    PageButton(
                        kind,
                        escopo,
                        target_id,
                        page + 1,
                        label="Próxima ▶",
                        disabled=page >= total_pages - 1,
                    ),
                ),
            )
        )

    view.add_item(container)
    return view


async def send_paged(
    interaction: discord.Interaction, view: discord.ui.LayoutView
) -> None:
    await interaction.response.send_message(
        view=view,
        allowed_mentions=discord.AllowedMentions.none(),
    )
