using CuscuzCounter.Models;
using Discord;

namespace CuscuzCounter;

public static class Extras
{
    public const int PageSize = 10;

    public static Embed BuildLeaderboardEmbed(
        CussLeaderboardPage data,
        string escopo)
    {
        if (data.TotalUsers == 0)
        {
            return new EmbedBuilder()
                .WithTitle("🏆 Hall da Vergonha")
                .WithDescription("Ainda não existem ocorrências registradas neste escopo.")
                .WithColor(Color.Gold)
                .Build();
        }

        var start = data.CurrentPage * PageSize;

        var description = string.Join(
            "\n",
            data.Entries.Select((entry, index) =>
            {
                var position = start + index + 1;

                var medal = position switch
                {
                    1 => "### 🥇",
                    2 => "### 🥈",
                    3 => "### 🥉",
                    _ => $"### {position}."
                };

                return $"{medal} <@{entry.UserId}> — **{entry.Occurrences:N0}**";
            })
        );

        var first = start + 1;
        var last = start + data.Entries.Count;

        return new EmbedBuilder()
            .WithTitle(
                escopo == "global"
                    ? "🏆 Hall da Vergonha Global"
                    : "🏆 Hall da Vergonha"
            )
            .WithDescription(description)
            .WithColor(Color.Gold)
            .WithFooter(
                $"Posições {first}–{last} de {data.TotalUsers:N0} usuários | " +
                $"Página {data.CurrentPage + 1}/{data.TotalPages}"
            )
            .Build();
    }

    public static Embed BuildStatsEmbed(
        CussUserStats stats,
        ulong userId,
        string escopo,
        int page)
    {
        var totalPages = GetTotalPages(stats.Words.Count);

        var pageWords = stats.Words
            .Skip(page * PageSize)
            .Take(PageSize);

        var description = stats.Words.Count == 0
            ? "Nenhum xingamento registrado para este membro neste escopo."
            : string.Join(
                "\n",
                pageWords.Select(word =>
                {
                    string formattedWord;

                    if (escopo == "local" && word.IsActive == false)
                    {
                        formattedWord = $"~~{EscapeMarkdown(word.Word)}~~";
                    }
                    else
                    {
                        var safeWord = word.Word.Replace("`", "ˋ");
                        formattedWord = $"`{safeWord}`";
                    }

                    return $"{formattedWord} — **{word.Occurrences:N0}**";
                })
            );

        return new EmbedBuilder()
            .WithTitle("📊 Estatísticas de xingamentos")
            .WithDescription($"Membro: <@{userId}>\n\n{description}")
            .AddField(
                "Total de xingamentos",
                stats.TotalOccurrences.ToString("N0"),
                true
            )
            .AddField(
                "Palavras diferentes",
                stats.Words.Count.ToString("N0"),
                true
            )
            .WithColor(Color.Gold)
            .WithFooter(
                $"Página {page + 1}/{totalPages} | " +
                $"Escopo: {(escopo == "global" ? "Global" : "Local")}"
            )
            .Build();
    }

    public static MessageComponent? BuildPageButtons(
        string type,
        string escopo,
        ulong targetId,
        int page,
        int totalPages)
    {
        if (totalPages <= 1)
            return null;

        return new ComponentBuilder()
            .WithButton(
                "◀ Anterior",
                $"cuss:page:{type},{escopo},{targetId},{page - 1}",
                ButtonStyle.Secondary,
                disabled: page <= 0
            )
            .WithButton(
                "Próxima ▶",
                $"cuss:page:{type},{escopo},{targetId},{page + 1}",
                ButtonStyle.Secondary,
                disabled: page >= totalPages - 1
            )
            .Build();
    }

    public static int GetTotalPages(int totalItems)
    {
        return Math.Max(
            1,
            (int)Math.Ceiling(totalItems / (double)PageSize)
        );
    }

    public static bool TryParseMemberId(
        string input,
        out ulong userId)
    {
        var value = input.Trim();

        // Formato: <@123456789>
        // Também aceita: <@!123456789>
        if (value.StartsWith("<@") && value.EndsWith('>'))
        {
            value = value[2..^1];

            if (value.StartsWith("!"))
                value = value[1..];
        }

        return ulong.TryParse(value, out userId) && userId != 0;
    }

    public static string EscapeMarkdown(string value)
    {
        return value
            .Replace("\\", "\\\\")
            .Replace("*", "\\*")
            .Replace("_", "\\_")
            .Replace("~", "\\~")
            .Replace("|", "\\|")
            .Replace(">", "\\>");
    }
}