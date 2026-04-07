import os
import re
import time
import requests
from bs4 import BeautifulSoup
from datetime import datetime

# ── Configuration ─────────────────────────────────────────────────────

KNOWLEDGE_OUTPUT_PATH = os.path.join(
    os.path.dirname(__file__), "../../knowledge/phase1_general"
)

WIKIPEDIA_API = "https://en.wikipedia.org/w/api.php"

# These are the articles we want to scrape for Phase 1
# Organised by topic — we'll expand this list phase by phase
PHASE1_ARTICLES = {
    "engine_and_powertrain": [
        "Internal combustion engine",
        "Electric motor",
        "Hybrid electric vehicle",
        "Diesel engine",
        "Petrol engine",
        "Turbocharger",
        "Supercharger",
        "Engine displacement",
        "Fuel injection",
    ],
    "transmission": [
        "Manual transmission",
        "Automatic transmission",
        "Continuously variable transmission",
        "Dual-clutch transmission",
        "Clutch",
        "Torque converter",
    ],
    "drivetrain": [
        "Front-wheel drive",
        "Rear-wheel drive",
        "Four-wheel drive",
        "All-wheel drive",
        "Differential (mechanical device)",
        "Driveshaft",
    ],
    "chassis_and_body": [
        "Automobile",
        "Car body style",
        "Monocoque",
        "Ladder frame",
        "Suspension (vehicle)",
        "Shock absorber",
        "Anti-roll bar",
        "MacPherson strut",
        "Double wishbone suspension",
        "Multi-link suspension",
    ],
    "brakes_and_safety": [
        "Disc brake",
        "Drum brake",
        "Anti-lock braking system",
        "Electronic stability control",
        "Airbag",
        "Crumple zone",
        "NCAP",
    ],
    "tyres": [
        "Tire",
        "Radial tire",
        "Run-flat tire",
        "Traction (engineering)",
    ],
    "fuel_and_energy": [
        "Gasoline",
        "Diesel fuel",
        "Electric vehicle battery",
        "Lithium-ion battery",
        "Hydrogen vehicle",
        "Liquefied petroleum gas",
        "Biofuel",
        "Octane rating",
    ],
    "car_technology": [
        "Advanced driver-assistance systems",
        "Adaptive cruise control",
        "Lane departure warning system",
        "Automatic emergency braking",
        "Parking sensor",
        "Heads-up display (automotive)",
        "Controller area network",
        "Engine control unit",
    ],
}


# ── Wikipedia API Functions ───────────────────────────────────────────

def get_wikipedia_content(title: str) -> dict:
    """
    Fetch the full text content of a Wikipedia article using the API.
    Returns a dict with title, content, url, and categories.
    """
    params = {
        "action": "query",
        "format": "json",
        "titles": title,
        "prop": "extracts|info|categories",
        "exintro": False,        # Get full article, not just intro
        "explaintext": True,     # Plain text, no HTML markup
        "inprop": "url",
        "cllimit": 20,
        "redirects": 1,          # Follow redirects automatically
    }

    headers = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }

    try:
        response = requests.get(WIKIPEDIA_API, params=params, headers=headers, timeout=15)
        response.raise_for_status()
        data = response.json()

        pages = data.get("query", {}).get("pages", {})
        page = list(pages.values())[0]

        # -1 means page not found
        if page.get("pageid") == -1:
            print(f"  ⚠ Page not found: {title}")
            return None

        return {
            "title": page.get("title", title),
            "content": page.get("extract", ""),
            "url": page.get("fullurl", f"https://en.wikipedia.org/wiki/{title}"),
            "categories": [
                c["title"].replace("Category:", "")
                for c in page.get("categories", [])
            ],
            "scraped_at": datetime.now().isoformat()
        }

    except requests.RequestException as e:
        print(f"  ✗ Network error fetching {title}: {e}")
        return None
    except Exception as e:
        print(f"  ✗ Error fetching {title}: {e}")
        return None


def clean_wikipedia_content(content: str) -> str:
    """
    Clean raw Wikipedia text.
    Removes noise like citation markers, edit links, and excessive whitespace.
    """
    if not content:
        return ""

    # Remove citation-style markers like [1], [2], [citation needed]
    content = re.sub(r'\[\d+\]', '', content)
    content = re.sub(r'\[citation needed\]', '', content)
    content = re.sub(r'\[edit\]', '', content)
    content = re.sub(r'\[note \d+\]', '', content)

    # Remove lines that are just section markers or too short to be useful
    lines = content.split('\n')
    cleaned_lines = []
    for line in lines:
        stripped = line.strip()
        # Skip empty lines clusters and very short fragment lines
        if len(stripped) > 20 or stripped == "":
            cleaned_lines.append(stripped)

    # Collapse multiple empty lines into single empty line
    content = '\n'.join(cleaned_lines)
    content = re.sub(r'\n{3,}', '\n\n', content)

    return content.strip()


def format_as_knowledge_document(article: dict, topic_category: str) -> str:
    """
    Format a scraped Wikipedia article as a structured
    knowledge document matching our existing format.
    """
    title = article["title"]
    content = clean_wikipedia_content(article["content"])
    url = article["url"]
    scraped_at = article["scraped_at"]

    document = f"""TOPIC: {title}
PHASE: 1 - General Knowledge
SUBTOPIC: {topic_category.replace('_', ' ').title()}
SOURCE: Wikipedia
URL: {url}
SCRAPED: {scraped_at}

---

{content}
"""
    return document


def save_knowledge_document(content: str, filename: str, output_path: str):
    """Save a knowledge document to the knowledge folder."""
    os.makedirs(output_path, exist_ok=True)
    filepath = os.path.join(output_path, filename)

    with open(filepath, "w", encoding="utf-8") as f:
        f.write(content)

    return filepath


# ── Main Scraping Functions ───────────────────────────────────────────

def scrape_article(title: str, category: str, output_path: str) -> bool:
    """
    Scrape a single Wikipedia article and save it.
    Returns True if successful.
    """
    print(f"  Fetching: {title}")

    article = get_wikipedia_content(title)
    if not article:
        return False

    if len(article["content"]) < 200:
        print(f"  ⚠ Content too short, skipping: {title}")
        return False

    # Create a clean filename from the article title
    filename = re.sub(r'[^\w\s-]', '', title.lower())
    filename = re.sub(r'[\s]+', '_', filename)
    filename = f"wiki_{filename}.txt"

    # Format and save
    document = format_as_knowledge_document(article, category)
    filepath = save_knowledge_document(document, filename, output_path)

    word_count = len(article["content"].split())
    print(f"  ✓ Saved: {filename} ({word_count} words)")

    return True


def scrape_phase(phase_articles: dict, output_path: str, delay: float = 1.5):
    """
    Scrape all articles for a given phase.

    delay: seconds to wait between requests (be polite to Wikipedia)
    """
    total = sum(len(articles) for articles in phase_articles.values())
    success = 0
    failed = []

    print(f"\nTotal articles to scrape: {total}")
    print(f"Output path: {output_path}")
    print(f"Request delay: {delay}s\n")

    for category, articles in phase_articles.items():
        print(f"\n── Category: {category.replace('_', ' ').upper()} ──")

        for title in articles:
            result = scrape_article(title, category, output_path)
            if result:
                success += 1
            else:
                failed.append(title)

            # Polite delay between requests
            time.sleep(delay)

    print(f"\n=== Scraping Complete ===")
    print(f"✓ Successfully scraped: {success}/{total}")

    if failed:
        print(f"✗ Failed ({len(failed)}):")
        for f in failed:
            print(f"  - {f}")

    return success, failed


def scrape_custom_articles(titles: list, category: str, output_path: str):
    """
    Scrape a custom list of Wikipedia articles.
    Useful for adding specific topics on demand.
    """
    print(f"\nScraping {len(titles)} custom articles...")
    success = 0
    for title in titles:
        if scrape_article(title, category, output_path):
            success += 1
        time.sleep(1.5)
    print(f"Done: {success}/{len(titles)} successful")


# ── Run ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("=== MOTORHEAD Wikipedia Scraper ===")
    print("Phase 1 — General Car Knowledge\n")

    # Create a separate folder for scraped content
    # to keep it distinct from hand-written documents
    scraped_output = os.path.join(
        os.path.dirname(__file__),
        "../../knowledge/phase1_scraped"
    )

    success, failed = scrape_phase(
        PHASE1_ARTICLES,
        scraped_output,
        delay=1.5  # 1.5 seconds between requests
    )

    print("\nNext step: run embedder.py to index the new documents")
    print("Command: python3 backend/embedder.py")