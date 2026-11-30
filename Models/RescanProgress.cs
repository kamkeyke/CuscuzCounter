namespace CuscuzCounter.Models;

public class RescanProgress
{
    public int ChannelsProcessed { get; set; }
    public int ChannelsTotal { get; set; }
    public int ChannelsSkipped { get; set; }
    public int MessagesProcessed { get; set; }
    public int OccurrencesFound { get; set; }
    public string CurrentChannel { get; set; } = string.Empty;
}