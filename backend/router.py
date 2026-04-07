import re

# ── Query Categories ──────────────────────────────────────────────────

QUERY_TYPES = {
    "live_news":        "Requires real-time information — trigger web search",
    "regulations":      "F1/motorsport rules — use PDF knowledge base",
    "general_car":      "How cars work — use general knowledge base",
    "history":          "Historical facts — use knowledge base",
    "motorsport":       "Race/championship knowledge — use knowledge base",
    "current_season":   "Current standings/results — trigger web search",
    "spec_lookup":      "Car specifications — use knowledge base",
    "conversational":   "Greeting or general chat — no retrieval needed",
}

# ── Keyword Patterns ──────────────────────────────────────────────────

PATTERNS = {
    "live_news": [
        r"\blatest\b", r"\bbreaking\b", r"\bjust\s+happened\b",
        r"\btoday\b", r"\byesterday\b", r"\bthis\s+week\b",
        r"\bnews\b", r"\brecent\b", r"\bright\s+now\b",
        r"\bcurrent\b", r"\blive\b", r"\bupdate\b",
    ],
    "current_season": [
        r"\bstandings\b", r"\bchampionship\s+leader\b",
        r"\bpoints\s+table\b", r"\blast\s+race\b",
        r"\bnext\s+race\b", r"\bgrid\b", r"\bqualifying\b",
        r"\brace\s+result\b", r"\bwho\s+won\b",
        r"\b2025\s+season\b", r"\b2026\s+season\b",
    ],
    "regulations": [
        r"\brule\b", r"\bregulation\b", r"\bregulations\b",
        r"\blegal\b", r"\billegal\b", r"\bbanned\b",
        r"\ballowed\b", r"\barticle\s+\d+\b", r"\btechnical\b",
        r"\bsporting\s+reg\b", r"\bfia\s+rule\b",
        r"\bpenalty\b", r"\bdisqualif\b",
    ],
    "history": [
        r"\bhistory\b", r"\bfirst\s+ever\b", r"\binvented\b",
        r"\borigin\b", r"\bwhen\s+was\b", r"\bwho\s+created\b",
        r"\blegend\b", r"\bclassic\b", r"\bvintage\b",
        r"\bera\b", r"\bdecade\b", r"\byears\s+ago\b",
        r"\b19\d{2}\b", r"\b20[0-1]\d\b",
    ],
    "motorsport": [
        r"\bf1\b", r"\bformula\s+1\b", r"\bformula\s+one\b",
        r"\bwec\b", r"\ble\s+mans\b", r"\bwrc\b",
        r"\bindycar\b", r"\bnascar\b", r"\bmotogp\b",
        r"\bformula\s+e\b", r"\bdtm\b", r"\bgt3\b",
        r"\bhypercar\b", r"\blmp2\b", r"\bcircuit\b",
        r"\blap\s+time\b", r"\bpit\s+stop\b", r"\bdriver\b",
        r"\bteam\b", r"\bconstructor\b",
    ],
    "spec_lookup": [
        r"\bhorsepower\b", r"\bhp\b", r"\bbhp\b",
        r"\btorque\b", r"\b0-60\b", r"\b0\s+to\s+60\b",
        r"\btop\s+speed\b", r"\brange\b", r"\bbattery\b",
        r"\bengine\s+size\b", r"\bdisplacement\b",
        r"\bspec\b", r"\bspecification\b", r"\bstat\b",
        r"\bweight\b", r"\bprice\b", r"\bcost\b",
    ],
    "conversational": [
        r"^hi\b", r"^hello\b", r"^hey\b",
        r"^thanks\b", r"^thank\s+you\b",
        r"^what\s+can\s+you\b", r"^who\s+are\s+you\b",
        r"^help\b",
    ],
    "general_car": [
        r"\bhow\s+does\b", r"\bwhat\s+is\b", r"\bexplain\b",
        r"\bdifference\s+between\b", r"\bcompare\b",
        r"\bengine\b", r"\btransmission\b", r"\bgearbox\b",
        r"\bsuspension\b", r"\bbrake\b", r"\btyre\b",
        r"\btire\b", r"\bfuel\b", r"\belectric\b",
        r"\bhybrid\b", r"\bdrivetrain\b", r"\bawd\b",
        r"\brwd\b", r"\bfwd\b", r"\b4wd\b",
    ],
}


# ── Router ────────────────────────────────────────────────────────────

def classify_query(query: str) -> dict:
    """
    Classify a user query into a type and determine
    the best retrieval strategy for it.

    Returns a dict with:
    - query_type: the detected category
    - needs_web_search: whether to trigger live search
    - needs_rag: whether to retrieve from knowledge base
    - confidence: how confident we are in the classification
    - description: human readable explanation
    """
    query_lower = query.lower().strip()

    scores = {query_type: 0 for query_type in PATTERNS}

    # Score each category based on pattern matches
    for query_type, patterns in PATTERNS.items():
        for pattern in patterns:
            if re.search(pattern, query_lower):
                scores[query_type] += 1

    # Get the top scoring category
    best_type = max(scores, key=scores.get)
    best_score = scores[best_type]

    # If no patterns matched, default to general_car
    if best_score == 0:
        best_type = "general_car"

    # Determine retrieval strategy based on type
    needs_web_search = best_type in ["live_news", "current_season"]
    needs_rag = best_type not in ["conversational"]

    # Calculate confidence
    total_matches = sum(scores.values())
    confidence = (best_score / total_matches) if total_matches > 0 else 0.5

    return {
        "query_type": best_type,
        "needs_web_search": needs_web_search,
        "needs_rag": needs_rag,
        "confidence": round(confidence, 2),
        "description": QUERY_TYPES.get(best_type, "General query"),
        "all_scores": scores
    }


def get_retrieval_strategy(query: str) -> dict:
    """
    Main function called by chat pipeline.
    Returns routing decision for a query.
    """
    classification = classify_query(query)

    print(f"  [Router] Query type: {classification['query_type']} "
          f"(confidence: {classification['confidence']})")
    print(f"  [Router] Web search: {classification['needs_web_search']} | "
          f"RAG: {classification['needs_rag']}")

    return classification