from __future__ import annotations

import asyncio
import sys
import time
from typing import Optional, Callable, Any

import aiohttp
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn

from core.models import SiteResult, Status


USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_1) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 Safari/605.1.15",
]

DEFAULT_HEADERS = {
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Accept-Encoding": "gzip, deflate",
    "DNT": "1",
    "Connection": "keep-alive",
    "Upgrade-Insecure-Requests": "1",
}

_UA_INDEX = 0


def get_user_agent() -> str:
    global _UA_INDEX
    ua = USER_AGENTS[_UA_INDEX % len(USER_AGENTS)]
    _UA_INDEX += 1
    return ua


class AsyncScanner:
    def __init__(
        self,
        max_concurrent: int = 50,
        timeout: int = 10,
        delay: float = 0.0,
        proxy: Optional[str] = None,
        retries: int = 1,
    ):
        self.max_concurrent = max_concurrent
        self.timeout = timeout
        self.delay = delay
        self.proxy = proxy
        self.retries = retries
        self._semaphore = asyncio.Semaphore(max_concurrent)
        self._session: Optional[aiohttp.ClientSession] = None

    async def __aenter__(self) -> "AsyncScanner":
        connector = aiohttp.TCPConnector(ssl=False, limit=self.max_concurrent, limit_per_host=5)
        timeout = aiohttp.ClientTimeout(total=self.timeout, connect=5)
        self._session = aiohttp.ClientSession(
            connector=connector,
            timeout=timeout,
            headers={**DEFAULT_HEADERS, "User-Agent": get_user_agent()},
        )
        return self

    async def __aexit__(self, *args: Any) -> None:
        if self._session:
            await self._session.close()
        await asyncio.sleep(0.1)

    async def get(
        self,
        url: str,
        allow_redirects: bool = True,
        extra_headers: Optional[dict] = None,
    ) -> tuple[int, str, str]:
        """Returns (status_code, final_url, body)."""
        if not self._session:
            raise RuntimeError("Scanner not started — use async with")

        headers = {"User-Agent": get_user_agent()}
        if extra_headers:
            headers.update(extra_headers)

        for attempt in range(self.retries + 1):
            try:
                async with self._semaphore:
                    if self.delay > 0:
                        await asyncio.sleep(self.delay)
                    async with self._session.get(
                        url,
                        headers=headers,
                        allow_redirects=allow_redirects,
                        proxy=self.proxy,
                    ) as resp:
                        try:
                            body = await resp.text(errors="replace")
                        except Exception:
                            body = ""
                        return resp.status, str(resp.url), body
            except asyncio.TimeoutError:
                if attempt == self.retries:
                    return 0, url, "TIMEOUT"
            except (aiohttp.ClientError, aiohttp.ClientResponseError) as e:
                if attempt == self.retries:
                    return 0, url, f"ERROR:{e}"
            except Exception as e:
                return 0, url, f"ERROR:{e}"
            await asyncio.sleep(0.5 * (attempt + 1))

        return 0, url, "FAILED"

    async def check_site(
        self,
        site_name: str,
        url: str,
        url_probe: Optional[str],
        error_type: str,
        error_code: Optional[int],
        error_msg: Optional[str],
        category: str,
        is_nsfw: bool,
        regex_check: Optional[str],
    ) -> SiteResult:
        start = time.monotonic()
        check_url = url_probe or url

        status_code, final_url, body = await self.get(check_url)
        elapsed = time.monotonic() - start

        result_status = Status.UNKNOWN

        if status_code == 0:
            if "TIMEOUT" in body:
                result_status = Status.ERROR
                return SiteResult(
                    site_name=site_name, url=url, status=result_status,
                    category=category, response_time=elapsed, http_code=0,
                    is_nsfw=is_nsfw, error="Timeout",
                )
            result_status = Status.ERROR
            return SiteResult(
                site_name=site_name, url=url, status=result_status,
                category=category, response_time=elapsed, http_code=0,
                is_nsfw=is_nsfw, error=body,
            )

        if status_code == 429:
            result_status = Status.RATE_LIMITED
            return SiteResult(
                site_name=site_name, url=url, status=result_status,
                category=category, response_time=elapsed, http_code=429, is_nsfw=is_nsfw,
            )

        if error_type == "status_code":
            if error_code and status_code == error_code:
                result_status = Status.NOT_FOUND
            elif status_code < 300:
                if regex_check:
                    import re
                    result_status = Status.FOUND if re.search(regex_check, body, re.IGNORECASE) else Status.NOT_FOUND
                else:
                    result_status = Status.FOUND
            else:
                result_status = Status.UNKNOWN

        elif error_type == "message":
            if error_msg and error_msg.lower() in body.lower():
                result_status = Status.NOT_FOUND
            elif status_code < 300:
                result_status = Status.FOUND
            else:
                result_status = Status.NOT_FOUND

        elif error_type == "response_url":
            if error_msg and error_msg.lower() in final_url.lower():
                result_status = Status.NOT_FOUND
            elif final_url.rstrip("/") != check_url.rstrip("/"):
                result_status = Status.NOT_FOUND
            else:
                result_status = Status.FOUND

        elif error_type == "profilePresence":
            if error_msg and error_msg.lower() in body.lower():
                result_status = Status.FOUND
            else:
                result_status = Status.NOT_FOUND

        return SiteResult(
            site_name=site_name,
            url=url,
            status=result_status,
            category=category,
            response_time=elapsed,
            http_code=status_code,
            is_nsfw=is_nsfw,
        )

    async def scan_sites(
        self,
        tasks: list[dict],
        progress_callback: Optional[Callable[[SiteResult], None]] = None,
        show_progress: bool = True,
    ) -> list[SiteResult]:
        """Run all site checks concurrently with progress display."""
        results: list[SiteResult] = []

        async def run_one(task: dict) -> SiteResult:
            result = await self.check_site(**task)
            if progress_callback:
                progress_callback(result)
            return result

        if show_progress:
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                BarColumn(),
                TaskProgressColumn(),
                transient=True,
            ) as progress:
                prog_task = progress.add_task("[cyan]Scanning...", total=len(tasks))

                async def run_and_track(task: dict) -> SiteResult:
                    r = await run_one(task)
                    progress.advance(prog_task)
                    return r

                results = await asyncio.gather(*[run_and_track(t) for t in tasks])
        else:
            results = await asyncio.gather(*[run_one(t) for t in tasks])

        return list(results)


def run_async(coro: Any) -> Any:
    """Cross-platform async runner."""
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    return asyncio.run(coro)
