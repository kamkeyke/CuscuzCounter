using System.Collections.Concurrent;
using System.Text.RegularExpressions;

namespace CuscuzCounter.Detectors;

public class CussDetector
{
    private readonly ConcurrentDictionary<ulong, Regex> _patterns = new();

    public void UpdateVocabulary(ulong guildId, IEnumerable<string> words)
    {
        var alternatives = string.Join("|",
            words.Where(word => !string.IsNullOrWhiteSpace(word))
                .Distinct(StringComparer.OrdinalIgnoreCase)
                .OrderByDescending(word => word.Length)
                .Select(Regex.Escape));

        var pattern = new Regex(
            string.IsNullOrEmpty(alternatives)
                ? @"(?!)"
                : $@"\b(?:{alternatives})\b",
            RegexOptions.IgnoreCase | RegexOptions.Compiled
        );

        _patterns[guildId] = pattern;
    }

    public IReadOnlyList<string> Detect(ulong guildId, string message)
    {
        if (!_patterns.TryGetValue(guildId, out var pattern))
            return [];

        return [.. pattern.Matches(message).Select(match => match.Value.ToLowerInvariant())];
    }
}