import re
from ddgs import DDGS
from datetime import datetime


def search_web(query: str, max_results: int = 5) -> list:
    """
    Search the web using DuckDuckGo.
    Returns a list of results with title, url, and snippet.
    """
    try:
        with DDGS() as ddgs:
            results = list(ddgs.text(
                query,
                max_results=max_results,
                timelimit="w"  # Last week only for freshness
            ))
        return results
    except Exception as e:
        print(f"  [WebSearch] Error: {e}")
        return []


def format_search_results(results: list, query: str) -> str:
    """
    Format search results into a clean context block
    for injection into the model prompt.
    """
    if not results:
        return ""

    formatted = f"WEB SEARCH RESULTS for: '{query}'\n"
    formatted += f"Retrieved: {datetime.now().strftime('%Y-%m-%d %H:%M')}\n\n"

    for i, result in enumerate(results, 1):
        title = result.get("title", "No title")
        url = result.get("href", "")
        snippet = result.get("body", "")

        # Clean snippet
        snippet = re.sub(r'\s+', ' ', snippet).strip()
        if len(snippet) > 400:
            snippet = snippet[:400] + "..."

        formatted += f"[{i}] {title}\n"
        formatted += f"Source: {url}\n"
        formatted += f"{snippet}\n\n"

    formatted += "---\n"
    formatted += "Use the above search results to answer accurately. "
    formatted += "Always mention the source when citing specific facts. "
    formatted += "If results are unclear or conflicting, say so.\n"

    return formatted


def web_search_for_query(query: str) -> str:
    """
    Main function called by chat pipeline.
    Searches web and returns formatted context string.
    """
    print(f"  [WebSearch] Searching: {query}")
    results = search_web(query, max_results=5)

    if not results:
        print(f"  [WebSearch] No results found")
        return ""

    print(f"  [WebSearch] Found {len(results)} results")
    return format_search_results(results, query)