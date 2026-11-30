using CuscuzCounter.Models;
using Microsoft.EntityFrameworkCore;

namespace CuscuzCounter.Data;

public class CussCounterDbContext : DbContext
{
    public const ulong DefaultGuildId = 1306423000970559539;
    public DbSet<CussWord> CussWords => Set<CussWord>();
    public DbSet<TrackedMessage> TrackedMessages => Set<TrackedMessage>();
    public DbSet<CussOccurrence> CussOccurrences => Set<CussOccurrence>();

    protected override void OnConfiguring(DbContextOptionsBuilder optionsBuilder)
    {
        if (!optionsBuilder.IsConfigured)
        {
            var databasePath = Path.Combine(
                AppContext.BaseDirectory,
                "..", "..", "..",
                "cuscuz.db"
            );

            databasePath = Path.GetFullPath(databasePath);
            optionsBuilder.UseSqlite($"Data Source={databasePath}");
        }
    }

    protected override void OnModelCreating(ModelBuilder modelBuilder)
    {
        modelBuilder.Entity<CussWord>(entity =>
        {
            entity.HasKey(x => x.Id);

            entity.Property(x => x.Word)
                .IsRequired()
                .HasMaxLength(64);

            entity.HasIndex(x => new { x.GuildId, x.Word })
                .IsUnique();
        });

        modelBuilder.Entity<TrackedMessage>(entity =>
        {
            entity.HasKey(x => x.Id);

            entity.HasMany(x => x.Occurrences)
                .WithOne(x => x.Message)
                .HasForeignKey(x => x.MessageId)
                .OnDelete(DeleteBehavior.Cascade);

            entity.HasIndex(x => new { x.GuildId, x.UserId });
            entity.HasIndex(x => new { x.GuildId, x.Timestamp });
            entity.HasIndex(x => new { x.GuildId, x.ChannelId });
        });

        modelBuilder.Entity<CussOccurrence>(entity =>
        {
            entity.HasKey(x => x.Id);

            entity.HasOne(x => x.CussWord)
                .WithMany()
                .HasForeignKey(x => x.CussWordId)
                .OnDelete(DeleteBehavior.Restrict);

            entity.HasIndex(x => x.CussWordId);
        });
    }
}