namespace CuscuzCounter.Models;

public class CussOccurrence
{
    public int Id { get; set; }

    // Mensagem onde o xingamento foi encontrado
    public ulong MessageId { get; set; }
    public TrackedMessage Message { get; set; } = null!;

    // Xingamento identificado
    public int CussWordId { get; set; }
    public CussWord CussWord { get; set; } = null!;
}