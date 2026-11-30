using CuscuzCounter.Data;
using CuscuzCounter.Detectors;
using CuscuzCounter.Models;
using Microsoft.EntityFrameworkCore;

namespace CuscuzCounter.Services;

public class MessageTrackingService(IDbContextFactory<CussCounterDbContext> dbContextFactory, CussDetector detector)
{
    public async Task TrackMessageAsync(
        ulong guildId,
        ulong messageId,
        ulong userId,
        ulong channelId,
        DateTime timestamp,
        string content)
    {
        await using var dbContext = await dbContextFactory.CreateDbContextAsync();

        var existing = await dbContext.TrackedMessages
            .AnyAsync(x => x.Id == messageId);

        if (existing)
        {
            await UpdateMessageAsync(guildId, messageId, content);
            return;
        }

        var message = new TrackedMessage
        {
            Id = messageId,
            GuildId = guildId,
            UserId = userId,
            ChannelId = channelId,
            Timestamp = timestamp
        };

        var occurrences = await GetOccurrencesAsync(dbContext, guildId, content);

        foreach (var occurrence in occurrences)
            message.Occurrences.Add(occurrence);

        dbContext.TrackedMessages.Add(message);

        await dbContext.SaveChangesAsync();
    }

    public async Task UpdateMessageAsync(
        ulong guildId,
        ulong messageId,
        string content)
    {
        await using var dbContext = await dbContextFactory.CreateDbContextAsync();

        var message = await dbContext.TrackedMessages
            .Include(x => x.Occurrences)
            .FirstOrDefaultAsync(x =>
                x.Id == messageId &&
                x.GuildId == guildId);

        if (message is null)
            return;

        // Remove todas as ocorrências antigas.
        dbContext.CussOccurrences.RemoveRange(message.Occurrences);
        message.Occurrences.Clear();

        // Registra novamente as ocorrências encontradas.
        var occurrences = await GetOccurrencesAsync(dbContext, guildId, content);

        foreach (var occurrence in occurrences)
            message.Occurrences.Add(occurrence);

        await dbContext.SaveChangesAsync();
    }

    public async Task DeleteMessageAsync(ulong messageId)
    {
        await using var dbContext = await dbContextFactory.CreateDbContextAsync();

        var message = await dbContext.TrackedMessages
            .FirstOrDefaultAsync(x => x.Id == messageId);

        if (message is null)
            return;

        dbContext.TrackedMessages.Remove(message);
        await dbContext.SaveChangesAsync();
    }

    private async Task<List<CussOccurrence>> GetOccurrencesAsync(
        CussCounterDbContext dbContext,
        ulong guildId,
        string content)
    {
        var detectedWords = detector.Detect(guildId, content);

        if (detectedWords.Count == 0)
            return [];

        var words = await dbContext.CussWords
            .Where(x => x.GuildId == guildId && x.IsActive)
            .ToDictionaryAsync(x => x.Word, x => x.Id);

        var occurrences = new List<CussOccurrence>();

        foreach (var word in detectedWords)
        {
            if (!words.TryGetValue(word, out var wordId))
                continue;

            occurrences.Add(new CussOccurrence
            {
                CussWordId = wordId
            });
        }

        return occurrences;
    }

    public async Task<int> RescanMessageAsync(
        ulong guildId,
        ulong messageId,
        ulong userId,
        ulong channelId,
        DateTime timestamp,
        string content,
        bool clearDisabled)
    {
        await using var dbContext = await dbContextFactory.CreateDbContextAsync();

        var message = await dbContext.TrackedMessages
            .Include(x => x.Occurrences)
            .FirstOrDefaultAsync(x => x.Id == messageId);

        if (message is null)
        {
            message = new TrackedMessage
            {
                Id = messageId,
                GuildId = guildId,
                UserId = userId,
                ChannelId = channelId,
                Timestamp = timestamp
            };

            dbContext.TrackedMessages.Add(message);
        }
        else
        {
            message.GuildId = guildId;
            message.UserId = userId;
            message.ChannelId = channelId;
            message.Timestamp = timestamp;

            if (clearDisabled)
            {
                dbContext.CussOccurrences.RemoveRange(message.Occurrences);
                message.Occurrences.Clear();
            }
            else
            {
                var activeWordIds = await dbContext.CussWords
                    .Where(x => x.GuildId == guildId && x.IsActive)
                    .Select(x => x.Id)
                    .ToHashSetAsync();

                var activeOccurrences = message.Occurrences
                    .Where(x => activeWordIds.Contains(x.CussWordId))
                    .ToList();

                dbContext.CussOccurrences.RemoveRange(activeOccurrences);

                foreach (var occurrence in activeOccurrences)
                    message.Occurrences.Remove(occurrence);
            }
        }

        var newOccurrences = await GetOccurrencesAsync(dbContext, guildId, content);

        foreach (var occurrence in newOccurrences)
            message.Occurrences.Add(occurrence);

        await dbContext.SaveChangesAsync();

        return newOccurrences.Count;
    }
}