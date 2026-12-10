from __future__ import annotations

import hashlib
import re
from typing import Optional

import aiohttp

from core.models import EmailResult, EmailBreachEntry, SiteResult, Status
from core.scanner import AsyncScanner, get_user_agent

FREE_PROVIDERS = {
    "gmail.com", "yahoo.com", "hotmail.com", "outlook.com", "live.com",
    "icloud.com", "me.com", "mac.com", "protonmail.com", "proton.me",
    "tutanota.com", "zoho.com", "aol.com", "yandex.com", "yandex.ru",
    "mail.ru", "gmx.com", "gmx.net", "web.de", "inbox.com", "rediffmail.com",
    "fastmail.com", "hushmail.com", "mailfence.com", "guerrillamail.com",
    "sharklasers.com", "guerrillamailblock.com", "grr.la", "guerrillamail.info",
    "dispostable.com", "yopmail.com", "emailondeck.com", "mailinator.com",
    "trashmail.com", "getairmail.com", "mailnull.com", "spamgourmet.com",
}

DISPOSABLE_PROVIDERS = {
    "mailinator.com", "guerrillamail.com", "tempmail.com", "10minutemail.com",
    "throwam.com", "yopmail.com", "dispostable.com", "trashmail.com",
    "sharklasers.com", "guerrillamailblock.com", "grr.la", "guerrillamail.info",
    "emailondeck.com", "mailnull.com", "spamgourmet.com", "fakeinbox.com",
    "maildrop.cc", "nada.email", "discard.email", "tempinbox.com",
    "mailnesia.com", "throwaway.email", "tempail.com",
}

EMAIL_REGEX = re.compile(
    r"^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$"
)


def validate_email_format(email: str) -> bool:
    return bool(EMAIL_REGEX.match(email))


def get_email_domain(email: str) -> str:
    return email.split("@")[-1].lower() if "@" in email else ""


def is_disposable(domain: str) -> bool:
    return domain.lower() in DISPOSABLE_PROVIDERS


def is_free_provider(domain: str) -> bool:
    return domain.lower() in FREE_PROVIDERS


def get_gravatar_url(email: str) -> str:
    email_hash = hashlib.md5(email.strip().lower().encode()).hexdigest()
    return f"https://www.gravatar.com/avatar/{email_hash}?d=404&s=200"


async def check_gravatar(email: str, scanner: AsyncScanner) -> Optional[str]:
    url = get_gravatar_url(email)
    code, _, _ = await scanner.get(url)
    if code == 200:
        return url.replace("?d=404&s=200", "?s=200")
    return None


async def check_hibp(email: str, api_key: Optional[str] = None) -> list[EmailBreachEntry]:
    """Check Have I Been Pwned. Requires API key for v3 API."""
    breaches: list[EmailBreachEntry] = []
    if not api_key:
        return breaches

    url = f"https://haveibeenpwned.com/api/v3/breachedaccount/{email}?truncateResponse=false"
    headers = {
        "hibp-api-key": api_key,
        "User-Agent": "NexusOSINT/1.0",
    }

    async with aiohttp.ClientSession() as session:
        try:
            async with session.get(url, headers=headers, timeout=aiohttp.ClientTimeout(total=10)) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    for breach in data:
                        breaches.append(
                            EmailBreachEntry(
                                name=breach.get("Name", ""),
                                domain=breach.get("Domain", ""),
                                breach_date=breach.get("BreachDate", ""),
                                description=breach.get("Description", ""),
                                data_classes=breach.get("DataClasses", []),
                            )
                        )
        except Exception:
            pass

    return breaches


async def check_email_on_platforms(
    email: str,
    scanner: AsyncScanner,
) -> list[SiteResult]:
    """Check email existence on various platforms (registration/forgot-password endpoints)."""
    platforms = [
        {
            "name": "GitHub",
            "url": "https://github.com/password_reset",
            "method": "post",
            "payload": {"authenticity_token": "", "email": email},
            "found_msg": "If your email address exists in our database",
            "category": "tech",
        },
    ]

    results: list[SiteResult] = []
    for platform in platforms:
        try:
            code, _, body = await scanner.get(platform["url"])
            if platform.get("found_msg", "").lower() in body.lower():
                results.append(
                    SiteResult(
                        site_name=platform["name"],
                        url=platform["url"],
                        status=Status.FOUND,
                        category=platform["category"],
                        http_code=code,
                    )
                )
        except Exception:
            pass

    return results


async def hunt_email_username(email: str) -> list[str]:
    """Extract possible usernames from email address."""
    local = email.split("@")[0]
    candidates: list[str] = [local]

    local_clean = re.sub(r"[^a-zA-Z0-9]", "", local)
    if local_clean and local_clean != local:
        candidates.append(local_clean)

    parts = re.split(r"[._\-]", local)
    if len(parts) >= 2:
        candidates.append("".join(parts))
        candidates.append(parts[0])
        if len(parts) > 1:
            candidates.append(f"{parts[0]}{parts[-1]}")

    return list(dict.fromkeys(candidates))


async def scan_email(
    email: str,
    scanner: AsyncScanner,
    hibp_api_key: Optional[str] = None,
) -> EmailResult:
    if not validate_email_format(email):
        return EmailResult(email=email, valid=False)

    domain = get_email_domain(email)
    result = EmailResult(
        email=email,
        valid=True,
        domain=domain,
        disposable=is_disposable(domain),
        free_provider=is_free_provider(domain),
        associated_usernames=await hunt_email_username(email),
    )

    gravatar = await check_gravatar(email, scanner)
    if gravatar:
        result.gravatar_url = gravatar

    if hibp_api_key:
        result.breaches = await check_hibp(email, hibp_api_key)

    result.social_profiles = await check_email_on_platforms(email, scanner)

    common_providers = {
        "gmail.com": "Google",
        "yahoo.com": "Yahoo",
        "hotmail.com": "Microsoft",
        "outlook.com": "Microsoft",
        "icloud.com": "Apple",
        "protonmail.com": "ProtonMail",
        "proton.me": "ProtonMail",
    }
    result.provider = common_providers.get(domain, domain.split(".")[0].capitalize())

    return result
