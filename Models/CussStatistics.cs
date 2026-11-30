namespace CuscuzCounter.Models;

public sealed record CussLeaderboardEntry(
    ulong UserId,
    int Occurrences
);

public sealed record CussLeaderboardPage(
    int TotalUsers,
    int CurrentPage,
    int TotalPages,
    List<CussLeaderboardEntry> Entries
);

public sealed record CussWordCount(
    string Word,
    int Occurrences,
    bool? IsActive
);

public sealed record CussUserStats(
    int TotalOccurrences,
    List<CussWordCount> Words
);