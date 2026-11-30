namespace CuscuzCounter.Models;

public class TrackedMessage
{
    // ID da mensagem no Discord
    public ulong Id { get; set; }

    // ID do servidor na qual a mensagem foi mandada
    public ulong GuildId { get; set; }

    // ID do autor
    public ulong UserId { get; set; }

    // ID do canal
    public ulong ChannelId { get; set; }

    // Data e hora da mensagem
    public DateTime Timestamp { get; set; }

    // Ocorrências encontradas nessa mensagem
    public ICollection<CussOccurrence> Occurrences { get; set; } = [];
}