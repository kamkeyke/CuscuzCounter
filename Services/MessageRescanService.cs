using CuscuzCounter.Models;
using Discord;
using Discord.Net;
using Discord.WebSocket;

namespace CuscuzCounter.Services;

public class MessageRescanService(MessageTrackingService trackingService)
{
    private const int BatchSize = 100;
    private const int ProgressUpdateInterval = 250;

    public async Task<RescanProgress> ScanAsync(SocketGuild guild, bool clearDisabled, Func<RescanProgress, Task>? onProgress = null)
    {
        var progress = new RescanProgress();

        // Canais de texto incluem canais de anúncios
        var channels = new Dictionary<ulong, IMessageChannel>();

        foreach (var channel in guild.TextChannels)
            channels.TryAdd(channel.Id, channel);

        // Threads já conhecidas pelo cliente.
        foreach (var thread in guild.ThreadChannels)
            channels.TryAdd(thread.Id, thread);

        await AddThreadsAsync(guild, channels);

        progress.ChannelsTotal = channels.Count;

        var lastProgressUpdate = 0;

        foreach (var channel in channels.Values)
        {
            progress.CurrentChannel = channel.Name;

            try
            {
                await ScanChannelAsync(
                    guild.Id,
                    channel,
                    clearDisabled,
                    progress,
                    async () =>
                    {
                        if (onProgress is null)
                            return;

                        if (progress.MessagesProcessed - lastProgressUpdate < ProgressUpdateInterval)
                            return;

                        lastProgressUpdate = progress.MessagesProcessed;
                        await onProgress(progress);
                    }
                );

                progress.ChannelsProcessed++;
            }
            catch (HttpException ex)
            {
                // Um canal inacessível não deve cancelar o scan inteiro.
                progress.ChannelsSkipped++;
                Console.WriteLine(
                    $"[MessageRescan] Canal ignorado: {channel.Name} ({ex.Message})"
                );
            }
            catch (Exception ex)
            {
                progress.ChannelsSkipped++;
                Console.WriteLine(
                    $"[MessageRescan] Erro no canal {channel.Name}: {ex}"
                );
            }

            if (onProgress is not null)
                await onProgress(progress);
        }

        return progress;
    }

    private async Task ScanChannelAsync(ulong guildId, IMessageChannel channel, bool clearDisabled, RescanProgress progress, Func<Task>? onProgress)
    {
        ulong? beforeMessageId = null;

        while (true)
        {
            var batch = beforeMessageId is null
                ? await channel.GetMessagesAsync(BatchSize).FlattenAsync()
                : await channel.GetMessagesAsync(
                    beforeMessageId.Value,
                    Direction.Before,
                    BatchSize
                ).FlattenAsync();

            if (!batch.Any())
                break;

            // Processa do mais antigo para o mais recente dentro do lote.
            var orderedMessages = batch
                .OrderBy(x => x.Id)
                .ToList();

            foreach (var message in orderedMessages)
            {
                // O Cuscuz não contabiliza mensagens de outros bots.
                // TODO: Talvez fazer contar o Markov depois.
                if (!message.Author.IsBot)
                {
                    var occurrences = await trackingService.RescanMessageAsync(
                        guildId,
                        message.Id,
                        message.Author.Id,
                        channel.Id,
                        message.Timestamp.UtcDateTime,
                        message.Content ?? string.Empty,
                        clearDisabled
                    );

                    progress.MessagesProcessed++;
                    progress.OccurrencesFound += occurrences;

                    if(onProgress != null)
                        await onProgress();
                }
            }

            // O próximo lote deve ser anterior à mensagem mais antiga deste.
            beforeMessageId = orderedMessages[0].Id;

            if (batch.Count() < BatchSize)
                break;
        }
    }

    private static async Task AddThreadsAsync(SocketGuild guild, Dictionary<ulong, IMessageChannel> channels)
    {
        // Canais de texto, anúncios e fóruns que podem conter threads.
        var containers = guild.Channels
        .Where(x => x is SocketTextChannel and not SocketVoiceChannel and not SocketThreadChannel)
        .Cast<IThreadContainerChannel>()
        .Concat(
            guild.Channels
                .OfType<SocketForumChannel>()
                .Cast<IThreadContainerChannel>()
        )
        .ToList();

        foreach (var container in containers)
        {
            var channel = (IChannel)container;

            Console.WriteLine(
                $"[MessageRescan] Container: {channel.Name} | Tipo: {channel.GetType().FullName}"
            );

            try
            {
                var activeThreads = await container.GetActiveThreadsAsync();

                foreach (var thread in activeThreads)
                    channels.TryAdd(thread.Id, thread);
            }
            catch (Exception ex) when (ex is HttpException or NotSupportedException)
            {
                Console.WriteLine(
                    $"[MessageRescan] Não foi possível listar threads ativas de {channel.Name}: {ex.Message}"
                );
            }

            try
            {
                await AddArchivedThreadsAsync(
                    channels,
                    before => container.GetPublicArchivedThreadsAsync(100, before)
                );
            }
            catch (Exception ex) when (ex is HttpException or NotSupportedException)
            {
                Console.WriteLine(
                    $"[MessageRescan] Não foi possível listar threads públicas arquivadas de {channel.Name}: {ex.Message}"
                );
            }

            try
            {
                await AddArchivedThreadsAsync(
                    channels,
                    before => container.GetPrivateArchivedThreadsAsync(100, before)
                );
            }
            catch (Exception)
            {
                try
                {
                    await AddArchivedThreadsAsync(
                        channels,
                        before => container.GetJoinedPrivateArchivedThreadsAsync(100, before)
                    );
                }
                catch (Exception ex) when (ex is HttpException or NotSupportedException)
                {
                    Console.WriteLine(
                        $"[MessageRescan] Não foi possível listar threads de {channel.Name}: {ex.Message}"
                    );
                }
            }
        }
    }

    private static async Task AddArchivedThreadsAsync(Dictionary<ulong, IMessageChannel> channels, Func<DateTimeOffset?, Task<IReadOnlyCollection<IThreadChannel>>> fetchThreads)
    {
        DateTimeOffset? before = null;

        while (true)
        {
            var threads = await fetchThreads(before);

            if (threads.Count == 0)
                break;

            foreach (var thread in threads)
                channels.TryAdd(thread.Id, thread);

            if (threads.Count < 100)
                break;

            // A próxima página começa antes da thread mais antiga desta página.
            before = threads.Min(x => x.ArchiveTimestamp);
        }
    }
}