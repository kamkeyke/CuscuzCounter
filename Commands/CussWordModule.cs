using CuscuzCounter.Models;
using CuscuzCounter.Services;
using Discord;
using Discord.Interactions;

namespace CuscuzCounter.Commands;

[Group("cuss", "Gerenciamento do vocabulário do Cuscuz.")]
[RequireContext(ContextType.Guild)]
public class CussWordModule(CussWordService cussWordService, MessageRescanService rescanService, CussStatisticsService statisticsService) : InteractionModuleBase<SocketInteractionContext>
{
    [SlashCommand("leaderboard", "Mostra o ranking de xingamentos.")]
    public async Task Leaderboard(
        [Summary("escopo", "Define se o ranking será local ou global.")]
        [Choice("Local", "local")]
        [Choice("Global", "global")]
        string escopo = "local")
    {
        ulong? guildId = escopo == "global"
            ? null
            : Context.Guild.Id;

        var data = await statisticsService.GetLeaderboardPageAsync(
            guildId
        );

        var embed = Extras.BuildLeaderboardEmbed(data, escopo);

        var components = Extras.BuildPageButtons(
            "leaderboard",
            escopo,
            0,
            data.CurrentPage,
            data.TotalPages
        );

        await RespondAsync(
            embed: embed,
            components: components,
            allowedMentions: AllowedMentions.None
        );
    }

    [SlashCommand("stats", "Mostra as estatísticas de xingamentos de um membro.")]
    public async Task Stats(
        [Summary("escopo", "Define se as estatísticas serão locais ou globais.")]
        [Choice("Local", "local")]
        [Choice("Global", "global")]
        string escopo = "local",

        [Summary("membro", "Membro mencionado ou ID. Deixe vazio para consultar a si mesmo.")]
        string? membro = null)
    {
        ulong userId;

        if (string.IsNullOrWhiteSpace(membro))
        {
            userId = Context.User.Id;
        }
        else if (!Extras.TryParseMemberId(membro, out userId))
        {
            await RespondAsync(
                "Não consegui identificar esse membro. Informe uma menção válida ou um ID numérico.",
                ephemeral: true
            );

            return;
        }

        ulong? guildId = escopo == "global"
            ? null
            : Context.Guild.Id;

        var stats = await statisticsService.GetUserStatsAsync(
            userId,
            guildId
        );

        var totalPages = Extras.GetTotalPages(stats.Words.Count);
        var page = 0;

        var embed = Extras.BuildStatsEmbed(
            stats,
            userId,
            escopo,
            page
        );

        var components = Extras.BuildPageButtons(
            "stats",
            escopo,
            userId,
            page,
            totalPages
        );

        await RespondAsync(
            embed: embed,
            components: components,
            allowedMentions: AllowedMentions.None
        );
    }

    [SlashCommand("add", "Adiciona uma palavra ao vocabulário.")]
    [RequireUserPermission(GuildPermission.ManageGuild)]
    public async Task Add(string palavra)
    {
        palavra = palavra.Trim().ToLowerInvariant();

        if (string.IsNullOrWhiteSpace(palavra) || palavra.Length > 64)
        {
            await RespondAsync(
                "A palavra precisa ter entre 1 e 64 caracteres.",
                ephemeral: true
            );
            return;
        }

        var added = await cussWordService.AddAsync(Context.Guild.Id, palavra);

        if (!added)
        {
            await RespondAsync(
                $"A palavra `{palavra}` já está ativa.",
                ephemeral: true
            );
            return;
        }

        await RespondAsync($"A palavra `{palavra}` foi adicionada ao vocabulário!");
    }

    [SlashCommand("remove", "Remove ou desativa uma palavra do vocabulário.")]
    [RequireUserPermission(GuildPermission.ManageGuild)]
    public async Task Remove(string palavra)
    {
        var result = await cussWordService.RemoveAsync(Context.Guild.Id, palavra);

        var response = result switch
        {
            CussWordRemovalResult.NotFound =>
                $"Não encontrei a palavra `{palavra}` no vocabulário ativo.",

            CussWordRemovalResult.Deactivated =>
                $"A palavra `{palavra}` foi desativada, mas seu histórico foi preservado.",

            CussWordRemovalResult.Deleted =>
                $"A palavra `{palavra}` foi removida permanentemente do banco.",

            _ => "Ocorreu um erro inesperado."
        };

        await RespondAsync(response, ephemeral: true);
    }

    [SlashCommand("list", "Lista as palavras ativas do vocabulário.")]
    [RequireUserPermission(GuildPermission.ManageGuild)]
    public async Task List()
    {
        var words = await cussWordService.GetAllAsync(Context.Guild.Id);

        if (words.Count == 0)
        {
            await RespondAsync("O vocabulário está vazio.", ephemeral: true);
            return;
        }

        var description = string.Join(
            "\n",
            words.Select(x => $"• `{x.Word}`")
        );

        var embed = new EmbedBuilder()
            .WithTitle("Vocabulário do Cuscuz")
            .WithDescription(description)
            .WithColor(Color.Gold)
            .WithFooter($"{words.Count} palavra(s) ativa(s)")
            .Build();

        await RespondAsync(embed: embed, ephemeral: true);
    }

    [SlashCommand("rescan", "Reanalisa o histórico de mensagens do servidor.")]
    [RequireUserPermission(GuildPermission.ManageGuild)]
    public async Task Rescan(
        [Summary("limpar_desativados", "Apaga ocorrências de palavras desativadas do histórico.")]
        bool limparDesativados = false)
    {
        await DeferAsync(ephemeral: false);

        var guild = Context.Guild;
        var modo = limparDesativados ? "limpar ocorrências desativadas" : "preservar ocorrências desativadas";

        // A resposta da interação só vive 15 min, então ela serve só de aviso inicial.
        await ModifyOriginalResponseAsync(m => m.Content = "🔎 Re-scan iniciado! Acompanhe o progresso na mensagem abaixo.");

        // Mensagem normal do canal: editada com o token do bot, sem limite de tempo.
        var statusMessage = await Context.Channel.SendMessageAsync(
            $"## 🔎 Iniciando re-scan.\nModo: {modo}");

        RescanProgress? current = null;
        string[] dots = [".", "..", "..."];
        using var cts = new CancellationTokenSource();

        var animationTask = Task.Run(async () =>
        {
            using var timer = new PeriodicTimer(TimeSpan.FromSeconds(1));
            var frame = 0;

            try
            {
                while (await timer.WaitForNextTickAsync(cts.Token))
                {
                    var p = current;
                    var currentDots = dots[frame++ % dots.Length];

                    var content = p is null
                        ? $"## 🔎 Iniciando re-scan{currentDots}\nModo: {modo}"
                        : $"## 🔎 Re-scan em andamento{currentDots}\n" +
                        $"Canal: **{p.CurrentChannel}**\n" +
                        $"Canais: {p.ChannelsProcessed}/{p.ChannelsTotal}\n" +
                        $"Mensagens analisadas: {p.MessagesProcessed:N0}\n" +
                        $"Ocorrências ativas encontradas: {p.OccurrencesFound:N0}\n" +
                        $"Canais ignorados: {p.ChannelsSkipped}";

                    try
                    {
                        await statusMessage.ModifyAsync(m => m.Content = content);
                    }
                    catch (Exception ex)
                    {
                        // Uma edição que falha não pode matar a animação.
                        Console.WriteLine($"[Rescan] Falha ao editar progresso: {ex.Message}");
                    }
                }
            }
            catch (OperationCanceledException) { }
        });

        async Task StopAnimationAsync()
        {
            await cts.CancelAsync();
            await animationTask;
        }

        async Task FinishAsync(string content)
        {
            try
            {
                await statusMessage.ModifyAsync(m => m.Content = content);
            }
            catch (Exception ex)
            {
                // Plano B: se a edição falhar, manda uma mensagem nova para o resultado não se perder.
                Console.WriteLine($"[Rescan] Falha ao editar mensagem final: {ex.Message}");
                await Context.Channel.SendMessageAsync(content);
            }
        }

        try
        {
            var result = await rescanService.ScanAsync(
                guild,
                limparDesativados,
                progress =>
                {
                    current = progress;
                    return Task.CompletedTask;
                });

            await StopAnimationAsync();

            await FinishAsync(
                "## ✅ Re-scan concluído!\n" +
                $"Canais processados: {result.ChannelsProcessed}/{result.ChannelsTotal}\n" +
                $"Mensagens analisadas: {result.MessagesProcessed:N0}\n" +
                $"Ocorrências ativas encontradas: {result.OccurrencesFound:N0}\n" +
                $"Canais ignorados: {result.ChannelsSkipped}");
        }
        catch (Exception ex)
        {
            Console.WriteLine($"[Rescan] Erro geral: {ex}");

            await StopAnimationAsync();

            await FinishAsync(
                "## ❌ O re-scan foi interrompido por um erro.\n" +
                "Confira o console para mais detalhes.");
        }
    }

    [ComponentInteraction("cuss:page:*,*,*,*", ignoreGroupNames: true)]
    public async Task ChangePage(
        string type,
        string escopo,
        string targetIdText,
        string pageText)
    {
        if (!int.TryParse(pageText, out var requestedPage) ||
            requestedPage < 0)
        {
            await RespondAsync("Página inválida.", ephemeral: true);
            return;
        }

        if (escopo != "local" && escopo != "global")
        {
            await RespondAsync("Escopo inválido.", ephemeral: true);
            return;
        }

        var component = (IComponentInteraction)Context.Interaction;

        ulong? guildId = escopo == "global"
            ? null
            : Context.Guild.Id;

        if (type == "leaderboard")
        {
            var data = await statisticsService.GetLeaderboardPageAsync(
                guildId,
                requestedPage,
                Extras.PageSize
            );

            var embed = Extras.BuildLeaderboardEmbed(data, escopo);

            var components = Extras.BuildPageButtons(
                type,
                escopo,
                0,
                data.CurrentPage,
                data.TotalPages
            );

            await component.UpdateAsync(properties =>
            {
                properties.Embed = embed;
                properties.Components = components;
                properties.AllowedMentions = AllowedMentions.None;
            });

            return;
        }

        if (type == "stats")
        {
            if (!ulong.TryParse(targetIdText, out var userId) || userId == 0)
            {
                await RespondAsync("Membro inválido.", ephemeral: true);
                return;
            }

            var stats = await statisticsService.GetUserStatsAsync(
                userId,
                guildId
            );

            var totalPages = Extras.GetTotalPages(stats.Words.Count);
            var page = Math.Clamp(requestedPage, 0, totalPages - 1);

            var embed = Extras.BuildStatsEmbed(
                stats,
                userId,
                escopo,
                page
            );

            var components = Extras.BuildPageButtons(
                type,
                escopo,
                userId,
                page,
                totalPages
            );

            await component.UpdateAsync(properties =>
            {
                properties.Embed = embed;
                properties.Components = components;
                properties.AllowedMentions = AllowedMentions.None;
            });

            return;
        }

        await RespondAsync("Tipo de paginação desconhecido.", ephemeral: true);
    }
}
