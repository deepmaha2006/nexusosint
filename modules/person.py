from __future__ import annotations

import re
import urllib.parse
from typing import Optional

from core.models import PersonResult, SiteResult, Status
from core.scanner import AsyncScanner


EMAIL_PATTERN_FORMATS = [
    "{first}.{last}@{domain}",
    "{first}{last}@{domain}",
    "{f}{last}@{domain}",
    "{first}.{l}@{domain}",
    "{first}_{last}@{domain}",
    "{last}.{first}@{domain}",
    "{last}{first}@{domain}",
    "{first}@{domain}",
    "{last}@{domain}",
]


def generate_email_patterns(first: str, last: str, company_domain: Optional[str] = None) -> list[str]:
    first = first.lower().strip()
    last = last.lower().strip()
    f = first[0] if first else ""
    l = last[0] if last else ""

    domains = [company_domain] if company_domain else [
        "gmail.com", "yahoo.com", "hotmail.com", "outlook.com",
        f"{last}.com", f"{first}{last}.com",
    ]

    patterns = []
    for domain in domains:
        for fmt in EMAIL_PATTERN_FORMATS:
            pattern = fmt.format(
                first=first, last=last, f=f, l=l, domain=domain
            )
            patterns.append(pattern)

    return list(dict.fromkeys(patterns))


async def search_duckduckgo(query: str, scanner: AsyncScanner) -> list[dict]:
    encoded = urllib.parse.quote(query)
    url = f"https://api.duckduckgo.com/?q={encoded}&format=json&no_html=1&skip_disambig=1"
    code, _, body = await scanner.get(url)
    results: list[dict] = []
    if code == 200:
        import json
        try:
            data = json.loads(body)
            for item in data.get("RelatedTopics", [])[:10]:
                if isinstance(item, dict) and "FirstURL" in item:
                    results.append({
                        "url": item["FirstURL"],
                        "text": item.get("Text", ""),
                    })
        except Exception:
            pass
    return results


async def search_google_dork(name: str, location: str, scanner: AsyncScanner) -> list[dict]:
    query = f'"{name}"'
    if location:
        query += f' "{location}"'
    query += " site:linkedin.com OR site:twitter.com OR site:facebook.com"

    encoded = urllib.parse.quote(query)
    url = f"https://html.duckduckgo.com/html/?q={encoded}"
    code, _, body = await scanner.get(url)

    results: list[dict] = []
    if code == 200:
        from bs4 import BeautifulSoup
        try:
            soup = BeautifulSoup(body, "html.parser")
            for result in soup.find_all("div", class_="result")[:10]:
                link = result.find("a", class_="result__url")
                snippet = result.find("a", class_="result__snippet")
                if link:
                    results.append({
                        "url": "https://" + link.get_text(strip=True),
                        "text": snippet.get_text(strip=True) if snippet else "",
                    })
        except Exception:
            pass
    return results


async def scan_person(
    name: str,
    location: str = "",
    company: str = "",
    scanner: Optional[AsyncScanner] = None,
) -> PersonResult:
    result = PersonResult(name=name, location=location)

    parts = name.strip().split()
    if len(parts) >= 2:
        first = parts[0]
        last = parts[-1]
        result.email_patterns = generate_email_patterns(
            first, last,
            f"{company.lower().replace(' ', '')}.com" if company else None,
        )

    if scanner:
        web_results = await search_duckduckgo(
            f'"{name}" {location}'.strip(), scanner
        )
        result.web_mentions = web_results[:5]

        google_results = await search_google_dork(name, location, scanner)
        for r in google_results:
            if r not in result.web_mentions:
                result.web_mentions.append(r)

    return result
