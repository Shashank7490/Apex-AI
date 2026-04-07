import os
import re
import time
import hashlib
import json
import feedparser
import requests
from datetime import datetime
from bs4 import BeautifulSoup

# ── Configuration ─────────────────────────────────────────────────────

NEWS_OUTPUT_PATH = os.path.join(
    os.path.dirname(__file__), "../../knowledge/news"
)

# Track already ingested articles to avoid duplicates
SEEN_ARTICLES_FILE = os.path.join(
    os.path.dirname(__file__), "../../knowledge/news/.seen_articles.json"
)

# RSS feeds organised by category
RSS_FEEDS = {
    "f1": [
        {
            "name": "Autosport F1",
            "url": "https://www.autosport.com/rss/f1/news/"
        },
        {
            "name": "The Race F1",
            "url": "https://the-race.com/feed/"
        },
        {
            "name": "RaceFans F1",
            "url": "https://www.racefans.net/feed/"
        },
    ],
    "general_motorsport": [
        {
            "name": "Motorsport.com",
            "url": "https://www.motorsport.com/rss/all/news/"
        },
        {
            "name": "Autosport All",
            "url": "https://www.autosport.com/rss/news/"
        },
    ],
    "general_cars": [
        {
            "name": "Car and Driver",
            "url": "https://www.caranddriver.com/rss/all.xml/"
        },
        {
            "name": "Top Gear",
            "url": "https://www.topgear.com/car-news/rss"
        },
        {
            "name": "Autocar",
            "url": "https://www.autocar.co.uk/rss"
        },
    ],
    "ev_news": [
        {
            "name": "Electrek",
            "url": "https://electrek.co/feed/"
        },
        {
            "name": "InsideEVs",
            "url": "https://insideevs.com/feed/"
        },
    ],
}

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) "
                  "Chrome/120.0.0.0 Safari/537.36"
}

# ── Seen Articles Tracking ────────────────────────────────────────────

def load_seen_articles() -> set:
    """Load the set of already processed article IDs."""
    if os.path.exists(SEEN_ARTICLES_FILE):
        with open(SEEN_ARTICLES_FILE, "r") as f:
            return set(json.load(f))
    return set()


def save_seen_articles(seen: set):
    """Save the set of processed article IDs."""
    os.makedirs(os.path.dirname(SEEN_ARTICLES_FILE), exist_ok=True)
    with open(SEEN_ARTICLES_FILE, "w") as f:
        json.dump(list(seen), f)


def get_article_id(url: str) -> str:
    """Generate a unique ID for an article based on its URL."""
    return hashlib.md5(url.encode()).hexdigest()


# ── Content Fetching ──────────────────────────────────────────────────

def fetch_article_content(url: str) -> str:
    """
    Fetch and extract the main text content from an article URL.
    Uses BeautifulSoup to strip HTML and extract readable text.
    """
    try:
        response = requests.get(url, headers=HEADERS, timeout=15)
        response.raise_for_status()

        soup = BeautifulSoup(response.content, "html.parser")

        # Remove navigation, ads, footers, scripts
        for tag in soup(["nav", "footer", "script", "style",
                         "aside", "header", "form", "iframe",
                         "advertisement", "figure"]):
            tag.decompose()

        # Try to find the main article content
        # Different sites use different tags
        content = None
        for selector in [
            "article", "main",
            "[class*='article-body']",
            "[class*='article__body']",
            "[class*='story-body']",
            "[class*='post-content']",
            "[class*='entry-content']",
        ]:
            content = soup.select_one(selector)
            if content:
                break

        # Fall back to body if no article tag found
        if not content:
            content = soup.find("body")

        if not content:
            return ""

        # Extract clean text
        text = content.get_text(separator="\n", strip=True)

        # Clean up whitespace
        lines = [line.strip() for line in text.split("\n") if line.strip()]
        text = "\n".join(lines)

        # Limit to reasonable length
        words = text.split()
        if len(words) > 1500:
            text = " ".join(words[:1500]) + "..."

        return text

    except Exception as e:
        return ""


def clean_html_text(text: str) -> str:
    """Strip any remaining HTML tags from text."""
    if not text:
        return ""
    soup = BeautifulSoup(text, "html.parser")
    return soup.get_text(separator=" ", strip=True)


# ── RSS Feed Processing ───────────────────────────────────────────────

def process_feed(feed_config: dict, category: str, seen: set) -> list:
    """
    Fetch and process a single RSS feed.
    Returns list of new article documents.
    """
    new_articles = []
    name = feed_config["name"]
    url = feed_config["url"]

    try:
        print(f"    Fetching: {name}")
        feed = feedparser.parse(url)

        if not feed.entries:
            print(f"    ⚠ No entries found in {name}")
            return []

        print(f"    Found {len(feed.entries)} entries")

        for entry in feed.entries[:10]:  # Process max 10 per feed per run
            article_url = entry.get("link", "")
            if not article_url:
                continue

            # Skip if already processed
            article_id = get_article_id(article_url)
            if article_id in seen:
                continue

            # Get basic info from RSS
            title = clean_html_text(entry.get("title", "No title"))
            summary = clean_html_text(entry.get("summary", ""))
            published = entry.get("published", datetime.now().isoformat())

            # Try to fetch full article content
            full_content = fetch_article_content(article_url)

            # Use summary if full content fetch failed
            content = full_content if len(full_content) > 200 else summary

            if not content or len(content) < 100:
                continue

            new_articles.append({
                "id": article_id,
                "title": title,
                "url": article_url,
                "source": name,
                "category": category,
                "published": published,
                "content": content
            })

            seen.add(article_id)
            time.sleep(0.5)  # Polite delay

        return new_articles

    except Exception as e:
        print(f"    ✗ Error processing {name}: {e}")
        return []


# ── Document Formatting ───────────────────────────────────────────────

def format_news_document(article: dict) -> str:
    """Format a news article as a knowledge document."""
    return f"""TOPIC: {article['title']}
PHASE: 4 - Current Happenings
SUBTOPIC: {article['category'].replace('_', ' ').title()} News
SOURCE: {article['source']}
URL: {article['url']}
PUBLISHED: {article['published']}
SCRAPED: {datetime.now().isoformat()}

---

{article['title']}

{article['content']}
"""


def save_news_document(article: dict, output_path: str) -> str:
    """Save a news article as a knowledge document."""
    # Organise by category
    category_path = os.path.join(output_path, article["category"])
    os.makedirs(category_path, exist_ok=True)

    # Create filename from article ID and sanitised title
    clean_title = re.sub(r'[^\w\s-]', '', article['title'].lower())
    clean_title = re.sub(r'\s+', '_', clean_title)[:50]
    filename = f"{article['id'][:8]}_{clean_title}.txt"

    filepath = os.path.join(category_path, filename)
    document = format_news_document(article)

    with open(filepath, "w", encoding="utf-8") as f:
        f.write(document)

    return filepath


# ── Main Pipeline ─────────────────────────────────────────────────────

def run_news_pipeline(categories: list = None):
    """
    Main news ingestion pipeline.
    Fetches all RSS feeds, saves new articles as knowledge documents.

    categories: list of category keys to process, or None for all
    """
    print("\n=== MOTORHEAD News Pipeline ===")
    print(f"Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")

    os.makedirs(NEWS_OUTPUT_PATH, exist_ok=True)

    # Load seen articles to avoid duplicates
    seen = load_seen_articles()
    print(f"Previously seen articles: {len(seen)}")

    feeds_to_process = RSS_FEEDS
    if categories:
        feeds_to_process = {
            k: v for k, v in RSS_FEEDS.items()
            if k in categories
        }

    total_new = 0

    for category, feeds in feeds_to_process.items():
        print(f"\n── Category: {category.replace('_', ' ').upper()} ──")

        for feed_config in feeds:
            new_articles = process_feed(feed_config, category, seen)

            for article in new_articles:
                filepath = save_news_document(article, NEWS_OUTPUT_PATH)
                print(f"    ✓ Saved: {article['title'][:60]}...")
                total_new += 1

            time.sleep(1)  # Delay between feeds

    # Save updated seen articles
    save_seen_articles(seen)

    print(f"\n=== News Pipeline Complete ===")
    print(f"New articles ingested: {total_new}")
    print(f"Total seen articles: {len(seen)}")

    if total_new > 0:
        print(f"\nRun embedder to index new articles:")
        print(f"cd backend && python3 embedder.py")

    return total_new


# ── Scheduler ─────────────────────────────────────────────────────────

def start_scheduler(interval_hours: int = 12):
    """
    Run the news pipeline on a schedule.
    Default: every 12 hours.
    """
    import schedule

    print(f"Starting news scheduler — running every {interval_hours} hours")
    print("Press Ctrl+C to stop\n")

    # Run immediately on start
    run_news_pipeline()

    # Then schedule
    schedule.every(interval_hours).hours.do(run_news_pipeline)

    while True:
        schedule.run_pending()
        time.sleep(60)


# ── Run ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    # Run once immediately
    run_news_pipeline()