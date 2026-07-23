"""
Quotes API
A REST API serving famous quotes, filterable by author, category, and keyword.
"""

import json
import random
import re
from pathlib import Path
from typing import Optional

import requests
from fastapi import FastAPI, HTTPException, Query

WIKI_SEARCH_URL = "https://en.wikipedia.org/w/api.php"
WIKI_SUMMARY_URL = "https://en.wikipedia.org/api/rest_v1/page/summary/"
WIKI_HEADERS = {
    "User-Agent": "QuotesAPI/1.0 (educational project)"
}
WIKIQUOTE_API_URL = "https://en.wikiquote.org/w/api.php"


def extract_sentences(full_text: str) -> list:
    """Break a full Wikipedia article's plain text into clean individual sentence-facts."""
    lines = full_text.split("\n")
    paragraph_lines = [line.strip() for line in lines if len(line.strip()) > 40]
    combined = " ".join(paragraph_lines)
    raw_sentences = re.split(r'(?<=[.!?])\s+', combined)
    sentences = [s.strip() for s in raw_sentences if 30 <= len(s.strip()) <= 500]
    return sentences


def get_wiki_image(topic: str) -> dict:
    """Fetch a live thumbnail image URL for a topic from Wikipedia's summary API."""
    try:
        resp = requests.get(WIKI_SUMMARY_URL + topic.replace(" ", "_"), headers=WIKI_HEADERS, timeout=10)
        resp.raise_for_status()
        data = resp.json()
    except requests.RequestException:
        return {"image_url": None, "wikipedia_url": None}
    thumbnail = (data.get("thumbnail") or {}).get("source")
    page_url = (data.get("content_urls") or {}).get("desktop", {}).get("page")
    return {"image_url": thumbnail, "wikipedia_url": page_url}

app = FastAPI(
    title="Quotes API",
    description="A REST API serving famous quotes across categories like Motivation, Wisdom, Life, Love, Success, Happiness, and Perseverance.",
    version="1.0.0"
)

DATA_FILE = Path(__file__).parent / "data" / "quotes.json"

with open(DATA_FILE, "r", encoding="utf-8") as f:
    quotes = json.load(f)


@app.get("/", tags=["Root"])
def root():
    """Welcome message and quick guide."""
    return {
        "message": "Welcome to the Quotes API",
        "total_quotes": len(quotes),
        "docs": "/docs",
        "endpoints": [
            "/quotes",
            "/quotes/{quote_id}",
            "/quotes/random",
            "/quotes/search?q=keyword",
            "/authors",
            "/categories"
        ]
    }


@app.get("/quotes", tags=["Quotes"])
def get_quotes(
    page: int = Query(1, ge=1, description="Page number, starting from 1"),
    limit: int = Query(10, ge=1, le=100, description="Number of results per page"),
    author: Optional[str] = Query(None, description="Filter by author name"),
    category: Optional[str] = Query(None, description="Filter by category e.g. Motivation, Wisdom, Life, Love")
):
    """Get a paginated list of quotes, optionally filtered by author or category."""
    result = quotes

    if author:
        result = [q for q in result if author.lower() in q["author"].lower()]
    if category:
        result = [q for q in result if q["category"].lower() == category.lower()]

    total = len(result)
    start = (page - 1) * limit
    end = start + limit
    paginated = result[start:end]

    return {
        "total": total,
        "page": page,
        "limit": limit,
        "results": paginated
    }


@app.get("/quotes/random", tags=["Quotes"])
def random_quote():
    """Get a single random quote."""
    return random.choice(quotes)


@app.get("/quotes/search", tags=["Quotes"])
def search_quotes(q: str = Query(..., min_length=1, description="Keyword to search across text, author, category, tags")):
    """Search quotes by keyword across text, author, category, and tags."""
    query = q.lower()
    result = [
        item for item in quotes
        if query in item["text"].lower()
        or query in item["author"].lower()
        or query in item["category"].lower()
        or any(query in tag.lower() for tag in item["tags"])
    ]
    return {"query": q, "total": len(result), "results": result}


@app.get("/quotes/{quote_id}", tags=["Quotes"])
def get_quote(quote_id: int):
    """Get a single quote by its ID."""
    for item in quotes:
        if item["id"] == quote_id:
            return item
    raise HTTPException(status_code=404, detail=f"Quote with id {quote_id} not found")


@app.get("/authors", tags=["Metadata"])
def get_authors():
    """List all distinct authors."""
    authors = sorted(set(q["author"] for q in quotes))
    return {"total": len(authors), "authors": authors}


@app.get("/categories", tags=["Metadata"])
def get_categories():
    """List all distinct categories."""
    categories = sorted(set(q["category"] for q in quotes))
    return {"total": len(categories), "categories": categories}


@app.get("/wiki/search", tags=["Dynamic"])
def wiki_search(
    q: str = Query(..., min_length=1, description="Any topic to look up live on Wikipedia, not limited to your local dataset"),
    page: int = Query(1, ge=1, description="Page number - increase this and hit Execute again to get more facts"),
    limit: int = Query(50, ge=1, le=2000, description="Number of facts to return per page")
):
    """
    Search Wikipedia LIVE and return the FULL article broken into individual sentence-facts,
    plus a live image. Unlike /quotes/search (local dataset only), this calls Wikipedia in
    real time and can return hundreds of real facts about any topic, paginated.
    """
    search_params = {"action": "query", "list": "search", "srsearch": q, "format": "json", "srlimit": 1}
    try:
        search_resp = requests.get(WIKI_SEARCH_URL, params=search_params, headers=WIKI_HEADERS, timeout=10)
        search_resp.raise_for_status()
        search_data = search_resp.json()
    except requests.RequestException as e:
        raise HTTPException(status_code=503, detail=f"Could not reach Wikipedia: {str(e)}")

    results = search_data.get("query", {}).get("search", [])
    if not results:
        raise HTTPException(status_code=404, detail=f"No Wikipedia results found for '{q}'")

    title = results[0]["title"]
    extract_params = {"action": "query", "prop": "extracts", "explaintext": 1, "titles": title, "format": "json"}

    try:
        extract_resp = requests.get(WIKI_SEARCH_URL, params=extract_params, headers=WIKI_HEADERS, timeout=10)
        extract_resp.raise_for_status()
        extract_data = extract_resp.json()
    except requests.RequestException as e:
        raise HTTPException(status_code=503, detail=f"Could not fetch Wikipedia article: {str(e)}")

    pages = extract_data.get("query", {}).get("pages", {})
    full_text = next(iter(pages.values()), {}).get("extract", "")

    all_facts = extract_sentences(full_text)
    total = len(all_facts)
    start = (page - 1) * limit
    end = start + limit
    paginated_facts = all_facts[start:end]

    if not paginated_facts and page > 1:
        raise HTTPException(status_code=404, detail=f"No more facts available - '{title}' only has {total} facts total")

    image_data = get_wiki_image(title)

    return {
        "query": q,
        "title": title,
        "page": page,
        "limit": limit,
        "total_facts_available": total,
        "facts": paginated_facts,
        "image_url": image_data["image_url"],
        "wikipedia_url": f"https://en.wikipedia.org/wiki/{title.replace(' ', '_')}",
        "source": "Wikipedia (live)"
    }


@app.get("/wiki/random", tags=["Dynamic"])
def wiki_random(limit: int = Query(20, ge=1, le=2000, description="Number of facts to return from the random article")):
    """
    Get facts and an image from a RANDOM Wikipedia article - no search term needed.
    Hit Execute again for a completely different article and facts each time.
    """
    random_params = {"action": "query", "list": "random", "rnnamespace": 0, "rnlimit": 1, "format": "json"}
    try:
        random_resp = requests.get(WIKI_SEARCH_URL, params=random_params, headers=WIKI_HEADERS, timeout=10)
        random_resp.raise_for_status()
        random_data = random_resp.json()
    except requests.RequestException as e:
        raise HTTPException(status_code=503, detail=f"Could not reach Wikipedia: {str(e)}")

    random_pages = random_data.get("query", {}).get("random", [])
    if not random_pages:
        raise HTTPException(status_code=503, detail="Wikipedia did not return a random article")

    title = random_pages[0]["title"]
    extract_params = {"action": "query", "prop": "extracts", "explaintext": 1, "titles": title, "format": "json"}

    try:
        extract_resp = requests.get(WIKI_SEARCH_URL, params=extract_params, headers=WIKI_HEADERS, timeout=10)
        extract_resp.raise_for_status()
        extract_data = extract_resp.json()
    except requests.RequestException as e:
        raise HTTPException(status_code=503, detail=f"Could not fetch Wikipedia article: {str(e)}")

    pages = extract_data.get("query", {}).get("pages", {})
    full_text = next(iter(pages.values()), {}).get("extract", "")

    all_facts = extract_sentences(full_text)
    image_data = get_wiki_image(title)

    return {
        "title": title,
        "total_facts_available": len(all_facts),
        "facts": all_facts[:limit],
        "image_url": image_data["image_url"],
        "wikipedia_url": f"https://en.wikipedia.org/wiki/{title.replace(' ', '_')}",
        "source": "Wikipedia (live, random article)"
    }


@app.get("/wikiquote/search", tags=["Dynamic"])
def wikiquote_search(
    person: str = Query(..., min_length=1, description="Name of any person to fetch real quotes for, e.g. 'Marie Curie', 'Nelson Mandela'"),
    limit: int = Query(5, ge=1, le=20, description="Max number of quotes to return")
):
    """
    Fetch REAL quotes live from Wikiquote for any person - not limited to your local 50 quotes.
    Wikiquote is Wikipedia's sister site dedicated entirely to quotations, so this works
    for virtually any notable person, not just the authors in your local dataset.
    """
    search_params = {"action": "query", "list": "search", "srsearch": person, "format": "json", "srlimit": 1}

    try:
        search_resp = requests.get(WIKIQUOTE_API_URL, params=search_params, headers=WIKI_HEADERS, timeout=10)
        search_resp.raise_for_status()
        search_data = search_resp.json()
    except requests.RequestException as e:
        raise HTTPException(status_code=503, detail=f"Could not reach Wikiquote: {str(e)}")

    results = search_data.get("query", {}).get("search", [])
    if not results:
        raise HTTPException(status_code=404, detail=f"No Wikiquote page found for '{person}'")

    page_title = results[0]["title"]

    extract_params = {
        "action": "query",
        "prop": "extracts",
        "explaintext": 1,
        "titles": page_title,
        "format": "json"
    }

    try:
        extract_resp = requests.get(WIKIQUOTE_API_URL, params=extract_params, headers=WIKI_HEADERS, timeout=10)
        extract_resp.raise_for_status()
        extract_data = extract_resp.json()
    except requests.RequestException as e:
        raise HTTPException(status_code=503, detail=f"Could not fetch Wikiquote content: {str(e)}")

    pages = extract_data.get("query", {}).get("pages", {})
    page_text = next(iter(pages.values()), {}).get("extract", "")

    # Wikiquote pages list quotes as plain lines under headings.
    # Filter out headings, short fragments, and metadata lines to keep genuine quote-like lines.
    candidate_lines = [line.strip() for line in page_text.split("\n")]
    quotes_found = [
        line for line in candidate_lines
        if 20 <= len(line) <= 400
        and not line.endswith(":")
        and "quote" not in line.lower()[:15]
    ]

    if not quotes_found:
        raise HTTPException(status_code=404, detail=f"No usable quotes could be extracted for '{page_title}'")

    return {
        "person": page_title,
        "total_found": len(quotes_found[:limit]),
        "quotes": quotes_found[:limit],
        "wikiquote_url": f"https://en.wikiquote.org/wiki/{page_title.replace(' ', '_')}",
        "source": "Wikiquote (live)"
    }
