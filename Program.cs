using System.Reflection;
using CuscuzCounter.Data;
using CuscuzCounter.Detectors;
using CuscuzCounter.Services;
using Discord;
using Discord.Interactions;
using Discord.WebSocket;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;

var configuration = new ConfigurationBuilder()
    .AddUserSecrets<Program>()
    .Build();

var token = configuration["Discord:Token"] ?? throw new InvalidOperationException("Discord token not configured.");

using var client = new DiscordSocketClient(new DiscordSocketConfig
{
    GatewayIntents = GatewayIntents.Guilds | GatewayIntents.GuildMessages | GatewayIntents.MessageContent
});

var interactionService = new InteractionService(client.Rest);

interactionService.Log += message =>
{
    Console.WriteLine("[InteractionService] " + message);

    if (message.Exception is not null)
        Console.WriteLine(message.Exception);

    return Task.CompletedTask;
};

interactionService.InteractionExecuted += (command, context, result) =>
{
    if (!result.IsSuccess)
    {
        Console.WriteLine(
            $"[InteractionService-ERROR] Comando: {command?.Name ?? "desconhecido"}\n" +
            $"Erro: {result.Error}\n" +
            $"Motivo: {result.ErrorReason}"
        );
    }

    return Task.CompletedTask;
};

var services = new ServiceCollection();

services.AddDbContextFactory<CussCounterDbContext>();
services.AddSingleton<CussDetector>();
services.AddSingleton(interactionService);
services.AddTransient<CussWordService>();
services.AddTransient<MessageTrackingService>();
services.AddTransient<MessageRescanService>();
services.AddTransient<CussStatisticsService>();

var serviceProvider = services.BuildServiceProvider();

await interactionService.AddModulesAsync(Assembly.GetEntryAssembly(), serviceProvider);

var initializedGuilds = new HashSet<ulong>();
var guildInitializationLock = new SemaphoreSlim(1, 1);

async Task InitializeGuildAsync(SocketGuild guild)
{
    await guildInitializationLock.WaitAsync();

    try
    {
        if (initializedGuilds.Contains(guild.Id))
            return;

        await using var scope = serviceProvider.CreateAsyncScope();

        var dbFactory = scope.ServiceProvider
            .GetRequiredService<IDbContextFactory<CussCounterDbContext>>();

        await using var dbContext = await dbFactory.CreateDbContextAsync();

        await DatabaseSeeder.SeedAsync(dbContext, guild.Id);

        var cussWordService = scope.ServiceProvider
            .GetRequiredService<CussWordService>();

        await cussWordService.RefreshDetectorAsync(guild.Id);

        initializedGuilds.Add(guild.Id);

        Console.WriteLine(
            $"[Guild] Vocabulário inicializado: {guild.Name} ({guild.Id})"
        );
    }
    catch
    {
        // Permite tentar novamente se a inicialização falhar.
        initializedGuilds.Remove(guild.Id);
        throw;
    }
    finally
    {
        guildInitializationLock.Release();
    }
}


// --- Eventos ----------

client.Log += message =>
{
    Console.WriteLine("[DiscordLog] " + message);
    return Task.CompletedTask;
};

client.Ready += async () =>
{
    await interactionService.RegisterCommandsGloballyAsync();

    foreach (var guild in client.Guilds)
        await InitializeGuildAsync(guild);

    Console.WriteLine("[DiscordLog] Comandos Slash registrados!");
};

client.InteractionCreated += async interaction =>
{
    var context = new SocketInteractionContext(client, interaction);

    try
    {
        var result = await interactionService.ExecuteCommandAsync(
            context,
            serviceProvider
        );

        if (!result.IsSuccess)
        {
            Console.WriteLine(
                $"[InteractionService-ERROR] Tipo: {interaction.Type}\n" +
                $"Erro: {result.Error}\n" +
                $"Motivo: {result.ErrorReason}"
            );
        }
    }
    catch (Exception ex)
    {
        Console.WriteLine($"[InteractionService-ERROR] {ex}");
    }
};

client.GuildAvailable += InitializeGuildAsync;

client.MessageReceived += async message =>
{
    if (message.Author.IsBot) return;

    if(message.MentionedUserIds.Contains(client.CurrentUser.Id))
        await message.Channel.SendMessageAsync("Konichiwa oni-chaaannnn :3");

    Console.WriteLine($"[{message.Channel.Name}] {message.Author.Username}: {message.Content}");

    // Só monitora mensagens de servidores.
    if (message.Channel is not SocketGuildChannel guildChannel)
        return;

    var guildId = guildChannel.Guild.Id;

    await using var scope = serviceProvider.CreateAsyncScope();

    var trackingService = scope.ServiceProvider
        .GetRequiredService<MessageTrackingService>();

    var detector = scope.ServiceProvider
        .GetRequiredService<CussDetector>();

    await trackingService.TrackMessageAsync(
        guildId,
        message.Id,
        message.Author.Id,
        message.Channel.Id,
        message.Timestamp.UtcDateTime,
        message.Content
    );

    Console.WriteLine(
        $"[MessageReceived] {detector.Detect(guildId, message.Content).Count} xingamentos detectados!"
    );
};

client.MessageUpdated += async (cachedMessage, message, channel) =>
{
    if (message.Author.IsBot)
        return;

    if (channel is not SocketGuildChannel guildChannel)
        return;

    Console.WriteLine(
        $"[MessageUpdated] {message.Author.Username} editou uma mensagem."
    );

    await using var scope = serviceProvider.CreateAsyncScope();

    var trackingService = scope.ServiceProvider
        .GetRequiredService<MessageTrackingService>();

    await trackingService.UpdateMessageAsync(
        guildChannel.Guild.Id,
        message.Id,
        message.Content
    );
};

client.MessageDeleted += async (cachedMessage, channel) =>
{
    Console.WriteLine(
        $"[MessageDeleted] Mensagem {cachedMessage.Id} apagada."
    );

    await using var scope = serviceProvider.CreateAsyncScope();

    var trackingService = scope.ServiceProvider.GetRequiredService<MessageTrackingService>();

    await trackingService.DeleteMessageAsync(cachedMessage.Id);
};


// --- Outras paradas aí ----------

await client.LoginAsync(TokenType.Bot, token);
await client.StartAsync();

await Task.Delay(Timeout.Infinite);
