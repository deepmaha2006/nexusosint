from __future__ import annotations

import re
import urllib.parse
from dataclasses import dataclass, field
from typing import Optional

from core.scanner import AsyncScanner


@dataclass
class AndroidApp:
    package_id: str
    name: str = ""
    developer: str = ""
    developer_url: str = ""
    rating: str = ""
    installs: str = ""
    version: str = ""
    description: str = ""
    icon_url: str = ""
    play_url: str = ""
    fdroid_url: str = ""
    apkpure_url: str = ""
    permissions: list[str] = field(default_factory=list)


@dataclass
class AndroidSearchResult:
    query: str
    developer_apps: list[AndroidApp] = field(default_factory=list)
    package_apps: list[AndroidApp] = field(default_factory=list)
    keyword_apps: list[AndroidApp] = field(default_factory=list)
    developer_email: str = ""
    developer_website: str = ""


async def search_play_store_by_developer(developer: str, scanner: AsyncScanner) -> list[AndroidApp]:
    encoded = urllib.parse.quote(developer)
    url = f"https://play.google.com/store/apps/developer?id={encoded}"
    code, _, body = await scanner.get(url)
    apps: list[AndroidApp] = []
    if code != 200:
        return apps

    from bs4 import BeautifulSoup
    try:
        soup = BeautifulSoup(body, "html.parser")
        for item in soup.find_all("div", {"data-docid": True})[:20]:
            pkg_id = item.get("data-docid", "")
            name_el = item.find("a", class_="title")
            name = name_el.get_text(strip=True) if name_el else ""
            apps.append(AndroidApp(
                package_id=pkg_id,
                name=name,
                developer=developer,
                play_url=f"https://play.google.com/store/apps/details?id={pkg_id}",
            ))
    except Exception:
        pass

    return apps


async def lookup_package(package_id: str, scanner: AsyncScanner) -> Optional[AndroidApp]:
    url = f"https://play.google.com/store/apps/details?id={package_id}"
    code, _, body = await scanner.get(url)
    if code != 200:
        return None

    app = AndroidApp(
        package_id=package_id,
        play_url=url,
    )

    from bs4 import BeautifulSoup
    try:
        soup = BeautifulSoup(body, "html.parser")

        title = soup.find("h1", itemprop="name")
        if title:
            app.name = title.get_text(strip=True)

        author = soup.find("span", itemprop="name")
        if author:
            app.developer = author.get_text(strip=True)

        rating_el = soup.find("div", class_="BHMmbe")
        if rating_el:
            app.rating = rating_el.get_text(strip=True)

        for meta in soup.find_all("meta"):
            if meta.get("property") == "og:image":
                app.icon_url = meta.get("content", "")
            if meta.get("name") == "description":
                app.description = meta.get("content", "")[:300]

    except Exception:
        pass

    fdroid_code, _, _ = await scanner.get(f"https://f-droid.org/en/packages/{package_id}/")
    if fdroid_code == 200:
        app.fdroid_url = f"https://f-droid.org/en/packages/{package_id}/"

    apkpure_code, _, _ = await scanner.get(f"https://apkpure.com/app/{package_id}")
    if apkpure_code == 200:
        app.apkpure_url = f"https://apkpure.com/app/{package_id}"

    return app


async def search_android(
    query: str,
    scanner: AsyncScanner,
    search_type: str = "developer",
) -> AndroidSearchResult:
    result = AndroidSearchResult(query=query)

    if search_type == "package":
        app = await lookup_package(query, scanner)
        if app:
            result.package_apps.append(app)

    elif search_type == "developer":
        apps = await search_play_store_by_developer(query, scanner)
        result.developer_apps.extend(apps)

        encoded = urllib.parse.quote(query)
        url = f"https://play.google.com/store/search?q={encoded}&c=apps"
        code, _, body = await scanner.get(url)
        if code == 200:
            from bs4 import BeautifulSoup
            try:
                soup = BeautifulSoup(body, "html.parser")
                for item in soup.find_all("div", {"data-docid": True})[:5]:
                    pkg_id = item.get("data-docid", "")
                    name_el = item.find("a", class_="title")
                    result.keyword_apps.append(AndroidApp(
                        package_id=pkg_id,
                        name=name_el.get_text(strip=True) if name_el else "",
                        play_url=f"https://play.google.com/store/apps/details?id={pkg_id}",
                    ))
            except Exception:
                pass

    return result
