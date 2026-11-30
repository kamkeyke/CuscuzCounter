using CuscuzCounter.Data;
using CuscuzCounter.Detectors;
using CuscuzCounter.Models;
using Microsoft.EntityFrameworkCore;

namespace CuscuzCounter.Services;

public class CussWordService(IDbContextFactory<CussCounterDbContext> dbContextFactory, CussDetector detector)
{
    public async Task<List<CussWord>> GetAllAsync(ulong guildId)
    {
        await using var dbContext = await dbContextFactory.CreateDbContextAsync();

        return await dbContext.CussWords
            .Where(x => x.GuildId == guildId && x.IsActive)
            .OrderBy(x => x.Word)
            .ToListAsync();
    }

    public async Task<bool> AddAsync(ulong guildId, string word)
    {
        await using var dbContext = await dbContextFactory.CreateDbContextAsync();

        word = word.Trim().ToLowerInvariant();

        if (string.IsNullOrWhiteSpace(word))
            return false;

        var existing = await dbContext.CussWords
            .FirstOrDefaultAsync(x => x.GuildId == guildId && x.Word == word);

        if (existing is not null)
        {
            if (existing.IsActive)
                return false;

            existing.IsActive = true;
        }
        else
        {
            dbContext.CussWords.Add(new CussWord
            {
                GuildId = guildId,
                Word = word
            });
        }

        await dbContext.SaveChangesAsync();
        await RefreshDetectorAsync(guildId);

        return true;
    }

    public async Task<CussWordRemovalResult> RemoveAsync(ulong guildId, string word)
    {
        await using var dbContext = await dbContextFactory.CreateDbContextAsync();

        word = word.Trim().ToLowerInvariant();

        if (string.IsNullOrWhiteSpace(word))
            return CussWordRemovalResult.NotFound;

        var cussWord = await dbContext.CussWords
            .FirstOrDefaultAsync(x =>
                x.GuildId == guildId &&
                x.Word == word &&
                x.IsActive);

        if (cussWord is null)
            return CussWordRemovalResult.NotFound;

        var isBeingUsed = await dbContext.CussOccurrences
            .AnyAsync(x => x.CussWordId == cussWord.Id);

        if (isBeingUsed)
        {
            cussWord.IsActive = false;
            await dbContext.SaveChangesAsync();

            await RefreshDetectorAsync(guildId);
            return CussWordRemovalResult.Deactivated;
        }

        dbContext.CussWords.Remove(cussWord);
        await dbContext.SaveChangesAsync();

        await RefreshDetectorAsync(guildId);
        return CussWordRemovalResult.Deleted;
    }

    public async Task RefreshDetectorAsync(ulong guildId)
    {
        var words = await GetAllAsync(guildId);
        detector.UpdateVocabulary(guildId, words.Select(x => x.Word));
    }
}