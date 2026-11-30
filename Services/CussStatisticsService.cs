using CuscuzCounter.Data;
using CuscuzCounter.Models;
using Microsoft.EntityFrameworkCore;

namespace CuscuzCounter.Services;

public class CussStatisticsService(
    IDbContextFactory<CussCounterDbContext> dbContextFactory)
{
    public async Task<CussLeaderboardPage> GetLeaderboardPageAsync(
        ulong? guildId,
        int page = 0,
        int pageSize = 10)
    {
        await using var dbContext = await dbContextFactory.CreateDbContextAsync();

        IQueryable<CussOccurrence> query = dbContext.CussOccurrences
            .AsNoTracking();

        // GuildId nulo significa Global.
        if (guildId.HasValue)
            query = query.Where(x => x.Message.GuildId == guildId.Value);

        var totalUsers = await query
            .Select(x => x.Message.UserId)
            .Distinct()
            .CountAsync();

        var totalPages = Math.Max(
            1,
            (int)Math.Ceiling(totalUsers / (double)pageSize)
        );

        page = Math.Clamp(page, 0, totalPages - 1);

        // Primeiro materializamos os resultados em objetos anônimos.
        var groupedUsers = await query
            .GroupBy(x => x.Message.UserId)
            .Select(group => new
            {
                UserId = group.Key,
                Occurrences = group.Count()
            })
            .OrderByDescending(x => x.Occurrences)
            .ThenBy(x => (long)x.UserId)
            .Skip(page * pageSize)
            .Take(pageSize)
            .ToListAsync();

        // Depois convertemos para nossos modelos.
        var entries = groupedUsers
            .Select(x => new CussLeaderboardEntry(
                x.UserId,
                x.Occurrences
            ))
            .ToList();

        return new CussLeaderboardPage(
            totalUsers,
            page,
            totalPages,
            entries
        );
    }

    public async Task<CussUserStats> GetUserStatsAsync(
        ulong userId,
        ulong? guildId)
    {
        await using var dbContext = await dbContextFactory.CreateDbContextAsync();

        IQueryable<CussOccurrence> query = dbContext.CussOccurrences
            .AsNoTracking()
            .Where(x => x.Message.UserId == userId);

        if (guildId.HasValue)
            query = query.Where(x => x.Message.GuildId == guildId.Value);

        var totalOccurrences = await query.CountAsync();

        List<CussWordCount> words;

        if (guildId.HasValue)
        {
            // Local: agrupamos pela palavra e seu estado de ativação.
            var groupedWords = await query
                .GroupBy(x => new
                {
                    x.CussWord.Word,
                    x.CussWord.IsActive
                })
                .Select(group => new
                {
                    Word = group.Key.Word,
                    Occurrences = group.Count(),
                    IsActive = group.Key.IsActive
                })
                .OrderByDescending(x => x.Occurrences)
                .ThenBy(x => x.Word)
                .ToListAsync();

            words = groupedWords
                .Select(x => new CussWordCount(
                    x.Word,
                    x.Occurrences,
                    x.IsActive
                ))
                .ToList();
        }
        else
        {
            // Global: agrupamos apenas pelo nome da palavra.
            // O estado de ativação pode variar entre servidores.
            var groupedWords = await query
                .GroupBy(x => x.CussWord.Word)
                .Select(group => new
                {
                    Word = group.Key,
                    Occurrences = group.Count()
                })
                .OrderByDescending(x => x.Occurrences)
                .ThenBy(x => x.Word)
                .ToListAsync();

            words = groupedWords
                .Select(x => new CussWordCount(
                    x.Word,
                    x.Occurrences,
                    null
                ))
                .ToList();
        }

        return new CussUserStats(
            totalOccurrences,
            words
        );
    }
}