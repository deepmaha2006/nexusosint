from __future__ import annotations

import re
from typing import Optional

try:
    import phonenumbers
    from phonenumbers import geocoder, carrier, timezone
    HAS_PHONENUMBERS = True
except ImportError:
    HAS_PHONENUMBERS = False

from core.models import PhoneResult, SiteResult, Status
from core.scanner import AsyncScanner


def clean_number(number: str) -> str:
    return re.sub(r"[\s\-\(\)\.]", "", number)


async def check_whatsapp(number_e164: str, scanner: AsyncScanner) -> Optional[bool]:
    """Check if a WhatsApp account exists for this number."""
    number_clean = number_e164.lstrip("+")
    url = f"https://wa.me/{number_clean}"
    code, final_url, body = await scanner.get(url, allow_redirects=True)
    if "wa.me/send" in final_url or "api.whatsapp.com" in final_url:
        return True
    if code == 200 and "whatsapp" in body.lower():
        return None
    return None


async def check_telegram_by_phone(number: str, scanner: AsyncScanner) -> Optional[bool]:
    """
    Telegram doesn't expose a public API endpoint for phone lookup.
    Can only be checked via official API with authentication.
    """
    return None


async def reverse_lookup_free(number: str, scanner: AsyncScanner) -> dict:
    """Try free reverse lookup sources."""
    info: dict = {}
    number_clean = clean_number(number)
    urls = [
        f"https://www.truepeoplesearch.com/results?phoneno={number_clean}",
        f"https://www.whitepages.com/phone/{number_clean}",
    ]
    for url in urls:
        code, _, body = await scanner.get(url)
        if code == 200 and len(body) > 500:
            info["web_lookup"] = url
            break
    return info


async def scan_phone(
    number: str,
    scanner: AsyncScanner,
    country_hint: str = "US",
) -> PhoneResult:
    if not HAS_PHONENUMBERS:
        clean = clean_number(number)
        return PhoneResult(
            number=number,
            formatted_e164=f"+{clean}" if not clean.startswith("+") else clean,
            is_valid=bool(re.match(r"^\+?[1-9]\d{6,14}$", clean)),
        )

    try:
        parsed = phonenumbers.parse(number, country_hint)
    except Exception:
        try:
            parsed = phonenumbers.parse(f"+{number.lstrip('+')}", None)
        except Exception:
            return PhoneResult(number=number, is_valid=False)

    is_valid = phonenumbers.is_valid_number(parsed)
    is_possible = phonenumbers.is_possible_number(parsed)

    e164 = phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)
    national = phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.NATIONAL)
    international = phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.INTERNATIONAL)

    country_code = phonenumbers.region_code_for_number(parsed) or ""
    country_name = geocoder.description_for_number(parsed, "en") or ""
    region = geocoder.description_for_number(parsed, "en") or ""

    carrier_name = carrier.name_for_number(parsed, "en") or ""

    num_type = phonenumbers.number_type(parsed)
    type_map = {
        phonenumbers.PhoneNumberType.MOBILE: "Mobile",
        phonenumbers.PhoneNumberType.FIXED_LINE: "Fixed Line",
        phonenumbers.PhoneNumberType.FIXED_LINE_OR_MOBILE: "Fixed Line or Mobile",
        phonenumbers.PhoneNumberType.TOLL_FREE: "Toll Free",
        phonenumbers.PhoneNumberType.PREMIUM_RATE: "Premium Rate",
        phonenumbers.PhoneNumberType.SHARED_COST: "Shared Cost",
        phonenumbers.PhoneNumberType.VOIP: "VoIP",
        phonenumbers.PhoneNumberType.PAGER: "Pager",
        phonenumbers.PhoneNumberType.UAN: "UAN",
        phonenumbers.PhoneNumberType.VOICEMAIL: "Voicemail",
    }
    line_type = type_map.get(num_type, "Unknown")

    result = PhoneResult(
        number=number,
        formatted_e164=e164,
        formatted_national=national,
        formatted_international=international,
        country_code=country_code,
        country_name=country_name,
        region=region,
        carrier=carrier_name,
        line_type=line_type,
        is_valid=is_valid,
        is_possible=is_possible,
    )

    if is_valid:
        result.whatsapp = await check_whatsapp(e164, scanner)

    return result
