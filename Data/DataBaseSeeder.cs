using CuscuzCounter.Models;
using Microsoft.EntityFrameworkCore;

namespace CuscuzCounter.Data;

public static class DatabaseSeeder
{
    private static readonly string[] InitialWords =
    [
        "porra",
        "caralho",
        "merda",
        "puta",
        "puto",
        "foda",
        "fodase",
        "foder",
        "cacete",
        "buceta",
        "cu",
        "desgraça",
        "piranha",
        "inferno"
    ];

    public static async Task SeedAsync(
        CussCounterDbContext dbContext,
        ulong guildId)
    {
        foreach (var word in InitialWords)
        {
            var exists = await dbContext.CussWords
                .AnyAsync(x => x.GuildId == guildId && x.Word == word);

            if (exists)
                continue;

            dbContext.CussWords.Add(new CussWord
            {
                GuildId = guildId,
                Word = word
            });
        }

        await dbContext.SaveChangesAsync();
    }
}