namespace CuscuzCounter.Models;

public class CussWord
{
    public int Id { get; set; }
    public ulong GuildId { get; set; }
    public bool IsActive { get; set; } = true;

    public string Word { get; set; } = string.Empty;
}