"""
NOVA Assistant — Module 8: Web Search Engine
=============================================
Performs offline-first web searches using DuckDuckGo's free API.
No API key required. Results are fetched and summarised for voice output.

Primary:  duckduckgo-search (ddgs) library
Fallback: HTTP scrape of DuckDuckGo Lite
"""

from __future__ import annotations

import html
import re
import textwrap
import urllib.parse
import urllib.request
from typing import Optional

from config.settings import WEB_SEARCH_MAX_RESULTS, WEB_SEARCH_REGION
from utils.logger import get_logger

logger = get_logger(__name__)

# Try the preferred ddg-search library
try:
    from duckduckgo_search import DDGS  # type: ignore
    _DDGS_AVAILABLE = True
    logger.info("duckduckgo-search library loaded.")
except ImportError:
    _DDGS_AVAILABLE = False
    logger.warning(
        "duckduckgo-search not installed. Using HTTP fallback. "
        "Install with: pip install duckduckgo-search"
    )


class WebSearchEngine:
    """
    Fetches web search results and formats them for voice output.

    Usage
    -----
    engine = WebSearchEngine()
    answer = engine.search("latest news India")
    print(answer)
    """

    def __init__(
        self,
        max_results: int = WEB_SEARCH_MAX_RESULTS,
        region: str = WEB_SEARCH_REGION,
    ) -> None:
        self.max_results = max_results
        self.region = region

    # ── Public API ────────────────────────────────────────────────────────

    def search(self, query: str) -> str:
        """
        Search the web and return a voice-friendly summary.

        Args:
            query: The search query string.

        Returns:
            A short spoken-language summary of top results.
        """
        if not query.strip():
            return "Please provide a search query."

        logger.info("Web search query: '%s'", query)

        results = self._fetch_results(query)

        if not results:
            return (
                f"I couldn't find results for '{query}'. "
                "Please check your internet connection."
            )

        return self._format_results(query, results)

    def search_news(self, query: str) -> str:
        """Search for news articles."""
        if _DDGS_AVAILABLE:
            return self._ddgs_news_search(query)
        return self.search(f"latest news {query}")

    def get_quick_answer(self, query: str) -> Optional[str]:
        """
        Try to get a direct answer (DuckDuckGo instant answer).

        Returns:
            Direct answer string, or None if not available.
        """
        if _DDGS_AVAILABLE:
            try:
                with DDGS() as ddgs:
                    results = list(ddgs.answers(query))
                    if results:
                        answer = results[0].get("text", "")
                        if answer:
                            # Clean up the answer
                            answer = self._clean_text(answer)
                            logger.info("Instant answer found for '%s'", query)
                            return answer[:400]
            except Exception as e:
                logger.debug("Instant answer lookup failed: %s", e)
        return None

    # ── Fetch methods ─────────────────────────────────────────────────────

    def _fetch_results(self, query: str) -> list[dict]:
        """Fetch results using the best available method."""
        if _DDGS_AVAILABLE:
            results = self._ddgs_text_search(query)
            if results:
                return results

        return self._http_fallback_search(query)

    def _ddgs_text_search(self, query: str) -> list[dict]:
        """Fetch results using duckduckgo-search library."""
        try:
            with DDGS() as ddgs:
                raw = list(
                    ddgs.text(
                        query,
                        region=self.region,
                        safesearch="off",
                        max_results=self.max_results,
                    )
                )
            results = [
                {
                    "title": r.get("title", ""),
                    "body":  r.get("body", ""),
                    "url":   r.get("href", ""),
                }
                for r in raw
            ]
            logger.debug("DDGS returned %d results.", len(results))
            return results
        except Exception as e:
            logger.warning("DDGS search error: %s — trying fallback", e)
            return []

    def _ddgs_news_search(self, query: str) -> str:
        """Fetch news results via DDGS."""
        try:
            with DDGS() as ddgs:
                raw = list(
                    ddgs.news(
                        query,
                        region=self.region,
                        safesearch="off",
                        max_results=self.max_results,
                    )
                )
            if not raw:
                return f"No news found for '{query}'."

            snippets = []
            for item in raw[:3]:
                title = self._clean_text(item.get("title", ""))
                body = self._clean_text(item.get("body", ""))
                if title:
                    snippets.append(f"{title}. {body}" if body else title)

            summary = " Next story: ".join(snippets)
            return f"Here are the latest news about {query}. {summary}"

        except Exception as e:
            logger.error("DDGS news search error: %s", e)
            return self.search(f"latest news {query}")

    def _http_fallback_search(self, query: str) -> list[dict]:
        """Scrape DuckDuckGo Lite as a last resort (no JS required)."""
        try:
            encoded = urllib.parse.quote_plus(query)
            url = f"https://lite.duckduckgo.com/lite/?q={encoded}"
            req = urllib.request.Request(
                url,
                headers={"User-Agent": "Mozilla/5.0 (compatible; NOVA/1.0)"},
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                html_content = resp.read().decode("utf-8", errors="replace")

            return self._parse_ddg_lite(html_content)
        except Exception as e:
            logger.error("HTTP fallback search failed: %s", e)
            return []

    @staticmethod
    def _parse_ddg_lite(html_content: str) -> list[dict]:
        """Extract search snippets from DuckDuckGo Lite HTML."""
        results = []
        # Extract text between <a class="result-link"> and <td class="result-snippet">
        snippet_pattern = re.compile(
            r'class="result-snippet"[^>]*>(.*?)</td>', re.DOTALL
        )
        title_pattern = re.compile(
            r'class="result-link"[^>]*>(.*?)</a>', re.DOTALL
        )

        titles = [html.unescape(re.sub(r"<[^>]+>", "", t)).strip()
                  for t in title_pattern.findall(html_content)]
        snippets = [html.unescape(re.sub(r"<[^>]+>", "", s)).strip()
                    for s in snippet_pattern.findall(html_content)]

        for i, (title, body) in enumerate(zip(titles, snippets)):
            if title or body:
                results.append({"title": title, "body": body, "url": ""})

        return results[:5]

    # ── Formatters ────────────────────────────────────────────────────────

    def _format_results(self, query: str, results: list[dict]) -> str:
        """Format search results into a voice-friendly spoken response."""
        # Try to pick the most relevant snippet
        best_body = ""
        for r in results:
            body = self._clean_text(r.get("body", ""))
            if len(body) > len(best_body):
                best_body = body

        if best_body:
            # Truncate to ~2 sentences for spoken output
            sentences = re.split(r"(?<=[.!?])\s+", best_body)
            summary = " ".join(sentences[:2]).strip()
            summary = textwrap.shorten(summary, width=300, placeholder="…")
            return f"Here's what I found about {query}: {summary}"

        # Title-only fallback
        titles = [self._clean_text(r.get("title", "")) for r in results[:3] if r.get("title")]
        if titles:
            return (
                f"I found some results for {query}. "
                + " Also: ".join(titles[:2])
            )

        return f"I found some results for '{query}' but couldn't summarize them."

    @staticmethod
    def _clean_text(text: str) -> str:
        """Remove HTML tags, extra whitespace, and decode entities."""
        text = html.unescape(text)
        text = re.sub(r"<[^>]+>", "", text)
        text = re.sub(r"\s+", " ", text)
        return text.strip()
