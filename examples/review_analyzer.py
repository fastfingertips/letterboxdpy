"""
Review Analyzer & Comparator

Analyzes user movie reviews from Letterboxd:
- Word frequencies and most used keywords (multilingual stopword filtering)
- Review statistics: word count, average length, rating distribution, spoiler ratio
- Comparative analysis between 2 users: vocabulary overlap, shared keywords, and distinctive signature words

Exports saved to:
- Single User: examples/exports/users/{username}/review_analysis.json
- Comparison:  examples/exports/comparisons/{user1}_vs_{user2}_reviews.json

Usage:
    python review_analyzer.py [username] [--compare-with username2] [--max-pages N] [--top-n N] [--export]
"""

__title__ = "Review Analyzer & Comparator"
__description__ = "Analyze user movie reviews, keyword frequencies, and compare writing styles between users."
__version__ = "0.1.0"
__author__ = "fastfingertips"
__author_url__ = "https://github.com/fastfingertips"
__created_at__ = "2026-11-05"

import argparse
import os
import re
import sys
import webbrowser
from collections import Counter
from datetime import datetime

from fastfingertips.terminal_utils import get_input
from jinja2 import Environment, FileSystemLoader
from rich import box
from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.table import Table
from rich.text import Text

# Add parent directory to path for local letterboxdpy
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from letterboxdpy.user import User
from letterboxdpy.utils.utils_directory import Directory
from letterboxdpy.utils.utils_file import JsonFile, build_path

# ── Paths ──────────────────────────────────────────────────────────────────────
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
EXPORTS_DIR = os.path.join(SCRIPT_DIR, "exports")
TEMPLATES_DIR = os.path.join(SCRIPT_DIR, "templates")


class ReviewAnalyzerHtmlRenderer:
    """Handles HTML report generation for review analysis using Jinja2 templates."""

    TEMPLATE_NAME = "review_analyzer.html"

    @classmethod
    def render(cls, filepath: str, context: dict) -> None:
        env = Environment(
            loader=FileSystemLoader(TEMPLATES_DIR),
            autoescape=True,
        )
        template = env.get_template(cls.TEMPLATE_NAME)
        html_content = template.render(**context)
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(html_content)


# ── Multilingual Stopwords ────────────────────────────────────────────────────
# Common English, Turkish, and generic film-review filler words
STOPWORDS = {
    # English common
    "a",
    "about",
    "above",
    "after",
    "again",
    "against",
    "all",
    "am",
    "an",
    "and",
    "any",
    "are",
    "aren't",
    "as",
    "at",
    "be",
    "because",
    "been",
    "before",
    "being",
    "below",
    "between",
    "both",
    "but",
    "by",
    "can't",
    "cannot",
    "could",
    "couldn't",
    "did",
    "didn't",
    "do",
    "does",
    "doesn't",
    "doing",
    "don't",
    "down",
    "during",
    "each",
    "few",
    "for",
    "from",
    "further",
    "had",
    "hadn't",
    "has",
    "hasn't",
    "have",
    "haven't",
    "having",
    "he",
    "he'd",
    "he'll",
    "he's",
    "her",
    "here",
    "hers",
    "herself",
    "him",
    "himself",
    "his",
    "how",
    "i",
    "i'd",
    "i'll",
    "i'm",
    "i've",
    "if",
    "in",
    "into",
    "is",
    "isn't",
    "it",
    "it's",
    "its",
    "itself",
    "let's",
    "me",
    "more",
    "most",
    "mustn't",
    "my",
    "myself",
    "no",
    "nor",
    "not",
    "of",
    "off",
    "on",
    "once",
    "only",
    "or",
    "other",
    "ought",
    "our",
    "ours",
    "ourselves",
    "out",
    "over",
    "own",
    "same",
    "shan't",
    "she",
    "she'd",
    "she'll",
    "she's",
    "should",
    "shouldn't",
    "so",
    "some",
    "such",
    "than",
    "that",
    "that's",
    "the",
    "their",
    "theirs",
    "them",
    "themselves",
    "then",
    "there",
    "there's",
    "these",
    "they",
    "they'd",
    "they'll",
    "they're",
    "they've",
    "this",
    "those",
    "through",
    "to",
    "too",
    "under",
    "until",
    "up",
    "very",
    "was",
    "wasn't",
    "we",
    "we'd",
    "we'll",
    "we're",
    "we've",
    "were",
    "weren't",
    "what",
    "what's",
    "when",
    "when's",
    "where",
    "where's",
    "which",
    "while",
    "who",
    "who's",
    "whom",
    "why",
    "why's",
    "with",
    "won't",
    "would",
    "wouldn't",
    "you",
    "you'd",
    "you'll",
    "you're",
    "you've",
    "your",
    "yours",
    "yourself",
    "yourselves",
    # English film filler words
    "film",
    "movie",
    "films",
    "movies",
    "cinema",
    "watched",
    "watching",
    "seen",
    "watch",
    "like",
    "really",
    "just",
    "one",
    "good",
    "bad",
    "time",
    "get",
    "even",
    "much",
    "also",
    "well",
    "still",
    "make",
    "made",
    "way",
    "see",
    "think",
    "first",
    "great",
    "best",
    "people",
    "know",
    "never",
    "always",
    "going",
    "many",
    "two",
    "back",
    "thing",
    "things",
    "something",
    "lot",
    "little",
    "man",
    "life",
    "new",
    "dont",
    "cant",
    "wont",
    "didnt",
    "isnt",
    "arent",
    "wasnt",
    "werent",
    "hasnt",
    "havent",
    "hadnt",
    "couldnt",
    "shouldnt",
    "wouldnt",
    "though",
    "actually",
    "probably",
    "definitely",
    "maybe",
    "pretty",
    "feel",
    "feels",
    "felt",
    "look",
    "looks",
    "looked",
    "every",
    "part",
    "give",
    "gives",
    "gave",
    "given",
    "take",
    "takes",
    "took",
    "taken",
    "come",
    "comes",
    "came",
    "whole",
    "end",
    "story",
    "plot",
    "character",
    "characters",
    "scene",
    "scenes",
    "director",
    "ever",
    # Turkish common & film filler
    "bir",
    "ve",
    "de",
    "da",
    "bu",
    "o",
    "\u015fu",
    "ile",
    "i\u00e7in",
    "\u00e7ok",
    "ama",
    "fakat",
    "ancak",
    "gibi",
    "kadar",
    "ne",
    "daha",
    "en",
    "mi",
    "mu",
    "m\u00fc",
    "m\u0131",
    "ben",
    "sen",
    "biz",
    "siz",
    "onlar",
    "var",
    "yok",
    "olan",
    "olarak",
    "beni",
    "bana",
    "sana",
    "ona",
    "bize",
    "size",
    "onlara",
    "ki",
    "ise",
    "t\u00fcm",
    "b\u00fct\u00fcn",
    "\u015fey",
    "bence",
    "yine",
    "zaten",
    "bile",
    "kendi",
    "diye",
    "hi\u00e7",
    "belki",
    "filmi",
    "filmin",
    "filme",
    "filmde",
    "filmler",
    "izledim",
    "izlemek",
    "izlerken",
    "sonra",
    "\u00f6nce",
    "g\u00f6re",
    "\u00e7\u00fcnk\u00fc",
    "nas\u0131l",
    "neden",
    "niye",
    "b\u00f6yle",
    "\u015f\u00f6yle",
    "\u00f6yle",
    "g\u00fczel",
    "iyi",
    "k\u00f6t\u00fc",
    "b\u00fcy\u00fck",
    "k\u00fc\u00e7\u00fck",
    "tam",
    "biraz",
    "fazla",
    "yani",
    "hem",
    "ya",
    "yada",
    "veya",
    "di\u011fer",
    "baz\u0131",
    "hi\u00e7bir",
    "biri",
    "biriydi",
    "olmu\u015f",
    "oldu",
    "olur",
    "oldu\u011fu",
    "olmak",
    "eden",
    "etti",
    "etti\u011fi",
    "etmek",
    "yapm\u0131\u015f",
    "yapt\u0131",
    "yap\u0131lan",
    "yapmak",
    "zaman",
    "yer",
    "\u015feyler",
    "benim",
    "senin",
    "onun",
    "bizim",
    "sizin",
    "onlar\u0131n",
    "kendisinin",
    "arada",
    "art\u0131k",
    "tek",
    "bunu",
    "\u015funu",
}


# ── Text Analysis Helpers ─────────────────────────────────────────────────────


def clean_and_tokenize(text: str) -> list[str]:
    """Tokenizes review text, stripping punctuation and filtering stopwords."""
    if not text:
        return []

    # Strip URLs and HTML tags
    cleaned = re.sub(r"https?://\S+|www\.\S+", " ", text)
    cleaned = re.sub(r"<[^>]+>", " ", cleaned)

    # Match alphanumeric words including Turkish characters
    pattern = r"\b[a-zA-Z\u00e7\u011f\u0131\u00f6\u015f\u00fc\u00c7\u011e\u0130\u00d6\u015e\u00dc0-9'-]+\b"
    tokens = re.findall(pattern, cleaned.lower())

    valid_words = []
    for token in tokens:
        word = token.strip("'-")
        if len(word) >= 3 and not word.isdigit() and word not in STOPWORDS:
            valid_words.append(word)

    return valid_words


def extract_bigrams(words: list[str]) -> list[str]:
    """Extracts consecutive word pairs (bigrams)."""
    return [f"{words[i]} {words[i + 1]}" for i in range(len(words) - 1)]


def analyze_user_reviews(username: str, reviews_data: dict) -> dict:
    """Computes comprehensive statistics and keyword frequencies for a user."""
    reviews_map = reviews_data.get("reviews", {})
    total_reviews = len(reviews_map)

    if total_reviews == 0:
        return {
            "username": username,
            "total_reviews": 0,
            "total_words": 0,
            "avg_words_per_review": 0.0,
            "spoilers_count": 0,
            "spoilers_percentage": 0.0,
            "avg_rating": 0.0,
            "rated_reviews_count": 0,
            "unique_vocabulary_size": 0,
            "longest_review": None,
            "shortest_review": None,
            "top_keywords": [],
            "top_bigrams": [],
            "all_word_counts": Counter(),
        }

    all_tokens = []
    all_bigrams = []
    ratings = []
    spoiler_count = 0
    review_lengths = []

    longest_review = None
    shortest_review = None

    for r_id, r in reviews_map.items():
        content = r.get("review", {}).get("content", "") or ""
        is_spoiler = bool(r.get("review", {}).get("spoiler", False))
        rating = r.get("rating")
        movie_name = r.get("movie", {}).get("name", "Unknown")

        if is_spoiler:
            spoiler_count += 1
        if rating is not None:
            ratings.append(float(rating))

        # Total raw words count for length stats
        raw_words = content.split()
        word_count = len(raw_words)
        review_lengths.append(word_count)

        review_info = {
            "id": r_id,
            "movie": movie_name,
            "words": word_count,
            "rating": rating,
            "snippet": (content[:90] + "...") if len(content) > 90 else content,
            "link": r.get("link"),
        }

        if longest_review is None or word_count > longest_review["words"]:
            longest_review = review_info
        if word_count > 0 and (
            shortest_review is None or word_count < shortest_review["words"]
        ):
            shortest_review = review_info

        # Filtered tokens for vocabulary & frequency
        tokens = clean_and_tokenize(content)
        all_tokens.extend(tokens)
        all_bigrams.extend(extract_bigrams(tokens))

    total_words = sum(review_lengths)
    avg_words = round(total_words / total_reviews, 1) if total_reviews else 0.0
    spoiler_pct = (
        round(spoiler_count / total_reviews * 100, 1) if total_reviews else 0.0
    )
    avg_rating = round(sum(ratings) / len(ratings), 2) if ratings else 0.0

    word_counter = Counter(all_tokens)
    bigram_counter = Counter(all_bigrams)

    top_keywords = [
        {
            "word": word,
            "count": count,
            "frequency": round(count / len(all_tokens) * 100, 2),
        }
        for word, count in word_counter.most_common(30)
    ]

    top_bigrams = [
        {"phrase": phrase, "count": count}
        for phrase, count in bigram_counter.most_common(20)
    ]

    return {
        "username": username,
        "total_reviews": total_reviews,
        "total_words": total_words,
        "avg_words_per_review": avg_words,
        "spoilers_count": spoiler_count,
        "spoilers_percentage": spoiler_pct,
        "avg_rating": avg_rating,
        "rated_reviews_count": len(ratings),
        "unique_vocabulary_size": len(word_counter),
        "longest_review": longest_review,
        "shortest_review": shortest_review,
        "top_keywords": top_keywords,
        "top_bigrams": top_bigrams,
        "all_word_counts": word_counter,
    }


def compare_two_users(stats1: dict, stats2: dict, top_n: int = 15) -> dict:
    """Compares writing styles, vocabulary overlap, and distinct signature words between 2 users."""
    words1 = stats1["all_word_counts"]
    words2 = stats2["all_word_counts"]

    set1 = set(words1.keys())
    set2 = set(words2.keys())

    # Jaccard similarity index on vocabulary
    intersection = set1.intersection(set2)
    union = set1.union(set2)
    jaccard_similarity = (
        round(len(intersection) / len(union) * 100, 1) if union else 0.0
    )

    # Shared keywords scored by combined usage
    shared_scored = []
    for w in intersection:
        c1 = words1[w]
        c2 = words2[w]
        shared_scored.append(
            {"word": w, "count_user1": c1, "count_user2": c2, "total": c1 + c2}
        )
    shared_scored.sort(key=lambda x: x["total"], reverse=True)

    # Distinctive words (used heavily by one user and rare/absent in the other)
    distinctive_u1 = []
    for w, c1 in words1.items():
        if c1 >= 2:
            c2 = words2.get(w, 0)
            score = round(c1 / (c2 + 1), 2)
            distinctive_u1.append(
                {"word": w, "count": c1, "other_count": c2, "score": score}
            )
    distinctive_u1.sort(key=lambda x: (x["score"], x["count"]), reverse=True)

    distinctive_u2 = []
    for w, c2 in words2.items():
        if c2 >= 2:
            c1 = words1.get(w, 0)
            score = round(c2 / (c1 + 1), 2)
            distinctive_u2.append(
                {"word": w, "count": c2, "other_count": c1, "score": score}
            )
    distinctive_u2.sort(key=lambda x: (x["score"], x["count"]), reverse=True)

    return {
        "user1": stats1["username"],
        "user2": stats2["username"],
        "jaccard_similarity": jaccard_similarity,
        "shared_vocabulary_count": len(intersection),
        "shared_keywords": shared_scored[:top_n],
        "distinctive_user1": distinctive_u1[:top_n],
        "distinctive_user2": distinctive_u2[:top_n],
    }


# ── Rich Display Functions ───────────────────────────────────────────────────


def render_bar(count: int, max_count: int, max_len: int = 15) -> str:
    """Renders a neat visual block bar."""
    if max_count <= 0:
        return ""
    bar_size = max(1, int((count / max_count) * max_len))
    return "█" * bar_size


def display_single_user_summary(stats: dict, console: Console, top_n: int = 15) -> None:
    """Prints single user review analytics to the terminal."""
    user = stats["username"]

    # 1. Overview Table
    ov_table = Table(
        title=f"Review Metrics for [bold cyan]@{user}[/bold cyan]", box=box.ROUNDED
    )
    ov_table.add_column("Metric", style="bold")
    ov_table.add_column("Value", justify="right", style="green")

    ov_table.add_row("Total Reviews Scraped", str(stats["total_reviews"]))
    ov_table.add_row("Total Words Written", f"{stats['total_words']:,}")
    ov_table.add_row("Average Words / Review", f"{stats['avg_words_per_review']}")
    ov_table.add_row(
        "Unique Vocabulary Size", f"{stats['unique_vocabulary_size']:,} words"
    )
    ov_table.add_row("Average Rating Given", f"{stats['avg_rating']} ★")
    ov_table.add_row(
        "Spoiler Reviews",
        f"{stats['spoilers_count']} ({stats['spoilers_percentage']}%)",
    )

    console.print(ov_table)

    # 2. Top Keywords Table
    keywords = stats["top_keywords"][:top_n]
    if keywords:
        max_c = keywords[0]["count"]
        kw_table = Table(
            title=f"Top {len(keywords)} Most Frequent Keywords", box=box.ROUNDED
        )
        kw_table.add_column("#", justify="right", style="dim")
        kw_table.add_column("Keyword", style="bold yellow")
        kw_table.add_column("Count", justify="right")
        kw_table.add_column("Frequency", style="cyan")

        for idx, item in enumerate(keywords, 1):
            bar = render_bar(item["count"], max_c, max_len=18)
            kw_table.add_row(
                str(idx),
                item["word"],
                str(item["count"]),
                f"[magenta]{bar}[/magenta] {item['frequency']}%",
            )
        console.print(kw_table)

    # 3. Top Bigrams Table
    bigrams = stats["top_bigrams"][:8]
    if bigrams:
        bg_table = Table(title="Frequent 2-Word Phrases (Bigrams)", box=box.ROUNDED)
        bg_table.add_column("#", justify="right", style="dim")
        bg_table.add_column("Phrase", style="bold green")
        bg_table.add_column("Count", justify="right")

        for idx, item in enumerate(bigrams, 1):
            bg_table.add_row(str(idx), item["phrase"], str(item["count"]))
        console.print(bg_table)

    # 4. Longest & Shortest Reviews
    long_r = stats["longest_review"]
    short_r = stats["shortest_review"]
    if long_r and short_r:
        ex_table = Table(title="Review Length Extremes", box=box.ROUNDED)
        ex_table.add_column("Type", style="bold")
        ex_table.add_column("Film", style="yellow")
        ex_table.add_column("Length", justify="right")
        ex_table.add_column("Sample", style="dim")

        ex_table.add_row(
            "Longest",
            long_r["movie"],
            f"{long_r['words']} words",
            f'"{long_r["snippet"]}"',
        )
        ex_table.add_row(
            "Shortest",
            short_r["movie"],
            f"{short_r['words']} words",
            f'"{short_r["snippet"]}"',
        )
        console.print(ex_table)


def display_comparison_summary(
    stats1: dict, stats2: dict, comp: dict, console: Console, top_n: int = 15
) -> None:
    """Prints comparative review analytics for two users."""
    u1 = stats1["username"]
    u2 = stats2["username"]

    console.print(
        Panel(
            Text(f"Comparing @{u1}  vs  @{u2}", justify="center", style="bold cyan"),
            box=box.DOUBLE,
            subtitle=f"Vocabulary Similarity: [bold green]{comp['jaccard_similarity']}%[/bold green]",
        )
    )

    # 1. Side-by-side Metrics
    m_table = Table(title="Side-by-Side Writing Style Comparison", box=box.ROUNDED)
    m_table.add_column("Metric", style="bold")
    m_table.add_column(f"@{u1}", justify="right", style="cyan")
    m_table.add_column(f"@{u2}", justify="right", style="magenta")
    m_table.add_column("Observation", style="italic")

    def diff_note(v1, v2, unit="", higher_is="more"):
        if v1 > v2:
            return f"@{u1} +{round(v1 - v2, 1)}{unit} ({higher_is})"
        elif v2 > v1:
            return f"@{u2} +{round(v2 - v1, 1)}{unit} ({higher_is})"
        return "Tied"

    m_table.add_row(
        "Reviews Scraped",
        str(stats1["total_reviews"]),
        str(stats2["total_reviews"]),
        "",
    )
    m_table.add_row(
        "Avg Words / Review",
        str(stats1["avg_words_per_review"]),
        str(stats2["avg_words_per_review"]),
        diff_note(
            stats1["avg_words_per_review"],
            stats2["avg_words_per_review"],
            " words",
            "longer reviews",
        ),
    )
    m_table.add_row(
        "Unique Vocabulary",
        f"{stats1['unique_vocabulary_size']:,}",
        f"{stats2['unique_vocabulary_size']:,}",
        diff_note(
            stats1["unique_vocabulary_size"],
            stats2["unique_vocabulary_size"],
            " words",
            "richer vocab",
        ),
    )
    m_table.add_row(
        "Average Rating",
        f"{stats1['avg_rating']} ★",
        f"{stats2['avg_rating']} ★",
        diff_note(stats1["avg_rating"], stats2["avg_rating"], " ★", "higher rating"),
    )
    m_table.add_row(
        "Spoiler Ratio",
        f"{stats1['spoilers_percentage']}%",
        f"{stats2['spoilers_percentage']}%",
        diff_note(
            stats1["spoilers_percentage"],
            stats2["spoilers_percentage"],
            "%",
            "more spoilers",
        ),
    )

    console.print(m_table)

    # 2. Shared Top Keywords
    shared = comp["shared_keywords"][:top_n]
    if shared:
        sh_table = Table(
            title="Shared Vocabulary (Words Both Reviewers Love)", box=box.ROUNDED
        )
        sh_table.add_column("Keyword", style="bold yellow")
        sh_table.add_column(f"@{u1} Usage", justify="right", style="cyan")
        sh_table.add_column(f"@{u2} Usage", justify="right", style="magenta")
        sh_table.add_column("Combined", justify="right", style="bold green")

        for item in shared:
            sh_table.add_row(
                item["word"],
                str(item["count_user1"]),
                str(item["count_user2"]),
                str(item["total"]),
            )
        console.print(sh_table)

    # 3. Distinctive / Signature Words
    d1 = comp["distinctive_user1"][:8]
    d2 = comp["distinctive_user2"][:8]

    dist_table = Table(title="Distinctive Signature Vocabulary", box=box.ROUNDED)
    dist_table.add_column(f"Distinctive to @{u1}", style="bold cyan")
    dist_table.add_column("Count", justify="right")
    dist_table.add_column(f"Distinctive to @{u2}", style="bold magenta")
    dist_table.add_column("Count", justify="right")

    max_rows = max(len(d1), len(d2))
    for i in range(max_rows):
        w1_str = d1[i]["word"] if i < len(d1) else ""
        c1_str = str(d1[i]["count"]) if i < len(d1) else ""
        w2_str = d2[i]["word"] if i < len(d2) else ""
        c2_str = str(d2[i]["count"]) if i < len(d2) else ""
        dist_table.add_row(w1_str, c1_str, w2_str, c2_str)

    console.print(dist_table)


# ── Main Entrypoint ───────────────────────────────────────────────────────────


def main():
    parser = argparse.ArgumentParser(
        description=__description__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("username", nargs="?", help="Primary Letterboxd username")
    parser.add_argument("--user", help="Alias for primary username")
    parser.add_argument(
        "--compare-with",
        "--user2",
        dest="compare_with",
        help="Second username to compare with",
    )
    parser.add_argument(
        "--max-pages",
        type=int,
        default=None,
        help="Optional limit for number of review pages to scrape (default: None, scrapes all)",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Scrape all review pages without any limit",
    )
    parser.add_argument(
        "--top-n",
        type=int,
        default=15,
        help="Number of top keywords to display (default: 15)",
    )
    parser.add_argument(
        "--export",
        action="store_true",
        help="Export results to JSON and HTML report in examples/exports/",
    )
    parser.add_argument(
        "--open",
        action="store_true",
        help="Automatically open the generated HTML report in the browser",
    )

    args = parser.parse_args()
    console = Console()

    console.print(
        Panel(
            Text(f"{__title__} v{__version__}\n{__description__}", justify="center"),
            box=box.ROUNDED,
            style="cyan",
        )
    )

    # Resolve primary username
    user1 = args.username or args.user
    if not user1:
        user1 = get_input("Enter primary Letterboxd username: ").strip()

    if not user1:
        console.print("[red]Error: Username is required.[/red]")
        sys.exit(1)

    user2 = args.compare_with

    # If no second user via CLI and interactive terminal without CLI args, prompt optionally
    if not user2 and sys.stdin.isatty() and not (args.username or args.user):
        ans = get_input(
            "Enter a second username to compare (or press Enter for single analysis): "
        ).strip()
        user2 = ans if ans else None

    max_p = (
        None
        if (args.all or not args.max_pages or args.max_pages <= 0)
        else args.max_pages
    )

    # Scrape user 1
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        task1 = progress.add_task(f"Fetching reviews for @{user1}...", total=None)

        def on_u1_page(pg, count):
            progress.update(
                task1,
                description=f"Fetching reviews for @{user1}... (page {pg}, {count} reviews)",
            )

        u1_instance = User(user1)
        u1_reviews = u1_instance.get_reviews(max_pages=max_p, on_page=on_u1_page)
        total_u1 = len(u1_reviews.get("reviews", {}))
        progress.update(
            task1,
            completed=True,
            description=f"Reviews for @{user1} fetched! ({total_u1} total)",
        )

    stats1 = analyze_user_reviews(user1, u1_reviews)

    if not user2:
        # Single user analysis
        display_single_user_summary(stats1, console, top_n=args.top_n)

        if args.export or args.open:
            metadata = {
                "title": __title__,
                "description": __description__,
                "version": __version__,
                "author": __author__,
                "author_url": __author_url__,
                "created_at": __created_at__,
                "file_name": os.path.basename(__file__),
            }
            export_payload = {
                "generated_at": datetime.now().isoformat(),
                "user": user1,
                "metrics": {
                    "total_reviews": stats1["total_reviews"],
                    "total_words": stats1["total_words"],
                    "avg_words_per_review": stats1["avg_words_per_review"],
                    "avg_rating": stats1["avg_rating"],
                    "spoilers_count": stats1["spoilers_count"],
                    "spoilers_percentage": stats1["spoilers_percentage"],
                    "unique_vocabulary_size": stats1["unique_vocabulary_size"],
                },
                "top_keywords": stats1["top_keywords"],
                "top_bigrams": stats1["top_bigrams"],
                "longest_review": stats1["longest_review"],
                "shortest_review": stats1["shortest_review"],
            }
            user_dir = os.path.join(EXPORTS_DIR, "users", user1)
            Directory.check(user_dir)
            out_json = build_path(user_dir, "review_analysis.json")
            out_html = build_path(user_dir, "review_analysis.html")

            JsonFile.save(out_json, export_payload)
            ReviewAnalyzerHtmlRenderer.render(
                out_html,
                {
                    "metadata": metadata,
                    "is_comparison": False,
                    "username": user1,
                    "generated_at": export_payload["generated_at"],
                    "metrics": export_payload["metrics"],
                    "top_keywords": export_payload["top_keywords"],
                    "top_bigrams": export_payload["top_bigrams"],
                    "longest_review": export_payload["longest_review"],
                    "shortest_review": export_payload["shortest_review"],
                },
            )
            console.print(f"\n[green]Saved JSON to:[/] [cyan]{out_json}[/]")
            console.print(f"[green]Saved HTML report to:[/] [cyan]{out_html}[/]")

            if args.open:
                webbrowser.open(f"file:///{out_html.replace(os.sep, '/')}")

    else:
        # Comparison mode
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console,
        ) as progress:
            task2 = progress.add_task(f"Fetching reviews for @{user2}...", total=None)

            def on_u2_page(pg, count):
                progress.update(
                    task2,
                    description=f"Fetching reviews for @{user2}... (page {pg}, {count} reviews)",
                )

            u2_instance = User(user2)
            u2_reviews = u2_instance.get_reviews(max_pages=max_p, on_page=on_u2_page)
            total_u2 = len(u2_reviews.get("reviews", {}))
            progress.update(
                task2,
                completed=True,
                description=f"Reviews for @{user2} fetched! ({total_u2} total)",
            )

        stats2 = analyze_user_reviews(user2, u2_reviews)
        comp = compare_two_users(stats1, stats2, top_n=args.top_n)

        display_comparison_summary(stats1, stats2, comp, console, top_n=args.top_n)

        if args.export or args.open:
            metadata = {
                "title": __title__,
                "description": __description__,
                "version": __version__,
                "author": __author__,
                "author_url": __author_url__,
                "created_at": __created_at__,
                "file_name": os.path.basename(__file__),
            }
            export_payload = {
                "generated_at": datetime.now().isoformat(),
                "users": [user1, user2],
                "comparison": {
                    "jaccard_similarity": comp["jaccard_similarity"],
                    "shared_vocabulary_count": comp["shared_vocabulary_count"],
                    "shared_keywords": comp["shared_keywords"],
                    "distinctive_user1": comp["distinctive_user1"],
                    "distinctive_user2": comp["distinctive_user2"],
                },
                "stats_user1": {
                    "username": user1,
                    "total_reviews": stats1["total_reviews"],
                    "total_words": stats1["total_words"],
                    "avg_words_per_review": stats1["avg_words_per_review"],
                    "avg_rating": stats1["avg_rating"],
                    "spoilers_percentage": stats1["spoilers_percentage"],
                    "unique_vocabulary_size": stats1["unique_vocabulary_size"],
                    "top_keywords": stats1["top_keywords"],
                },
                "stats_user2": {
                    "username": user2,
                    "total_reviews": stats2["total_reviews"],
                    "total_words": stats2["total_words"],
                    "avg_words_per_review": stats2["avg_words_per_review"],
                    "avg_rating": stats2["avg_rating"],
                    "spoilers_percentage": stats2["spoilers_percentage"],
                    "unique_vocabulary_size": stats2["unique_vocabulary_size"],
                    "top_keywords": stats2["top_keywords"],
                },
            }
            comp_dir = os.path.join(EXPORTS_DIR, "comparisons")
            Directory.check(comp_dir)
            out_json = build_path(comp_dir, f"{user1}_vs_{user2}_reviews.json")
            out_html = build_path(comp_dir, f"{user1}_vs_{user2}_reviews.html")

            JsonFile.save(out_json, export_payload)
            ReviewAnalyzerHtmlRenderer.render(
                out_html,
                {
                    "metadata": metadata,
                    "is_comparison": True,
                    "username": f"{user1} vs {user2}",
                    "user1": user1,
                    "user2": user2,
                    "generated_at": export_payload["generated_at"],
                    "comparison": export_payload["comparison"],
                    "stats_user1": export_payload["stats_user1"],
                    "stats_user2": export_payload["stats_user2"],
                },
            )
            console.print(f"\n[green]Saved JSON to:[/] [cyan]{out_json}[/]")
            console.print(f"[green]Saved HTML report to:[/] [cyan]{out_html}[/]")

            if args.open:
                webbrowser.open(f"file:///{out_html.replace(os.sep, '/')}")


if __name__ == "__main__":
    main()
