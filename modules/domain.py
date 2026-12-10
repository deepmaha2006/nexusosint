from __future__ import annotations

import json
import re
import socket
from typing import Optional
from urllib.parse import urlparse

import aiohttp

from core.models import DomainResult, DomainRecord
from core.scanner import AsyncScanner

try:
    import whois as pywhois
    HAS_WHOIS = True
except ImportError:
    HAS_WHOIS = False

try:
    import dns.resolver
    import dns.exception
    HAS_DNS = True
except ImportError:
    HAS_DNS = False


def normalize_domain(target: str) -> str:
    target = target.strip()
    if "://" not in target:
        target = "https://" + target
    parsed = urlparse(target)
    domain = parsed.hostname or target
    return domain.lower().lstrip("www.") if domain.startswith("www.") else domain.lower()


async def get_ip_info(ip: str, scanner: AsyncScanner) -> dict:
    url = f"https://ipinfo.io/{ip}/json"
    code, _, body = await scanner.get(url, extra_headers={"Accept": "application/json"})
    if code == 200:
        try:
            return json.loads(body)
        except Exception:
            pass
    return {}


async def get_dns_records(domain: str) -> list[DomainRecord]:
    records: list[DomainRecord] = []
    if not HAS_DNS:
        return records

    record_types = ["A", "AAAA", "MX", "NS", "TXT", "CNAME", "SOA"]
    for rtype in record_types:
        try:
            answers = dns.resolver.resolve(domain, rtype, lifetime=5)
            for rdata in answers:
                records.append(
                    DomainRecord(
                        record_type=rtype,
                        value=str(rdata),
                        ttl=answers.rrset.ttl if answers.rrset else 0,
                    )
                )
        except (dns.exception.DNSException, Exception):
            pass
    return records


async def get_crt_certificates(domain: str, scanner: AsyncScanner) -> list[dict]:
    url = f"https://crt.sh/?q={domain}&output=json"
    code, _, body = await scanner.get(url, extra_headers={"Accept": "application/json"})
    if code != 200:
        return []
    try:
        data = json.loads(body)
        seen = set()
        certs = []
        for entry in data[:20]:
            common_name = entry.get("common_name", "")
            if common_name not in seen:
                seen.add(common_name)
                certs.append(
                    {
                        "common_name": common_name,
                        "issuer": entry.get("issuer_name", ""),
                        "not_before": entry.get("not_before", ""),
                        "not_after": entry.get("not_after", ""),
                    }
                )
        return certs[:10]
    except Exception:
        return []


async def get_whois_info(domain: str) -> dict:
    if not HAS_WHOIS:
        return {}
    try:
        w = pywhois.whois(domain)
        def _str(val):
            if isinstance(val, list):
                val = val[0] if val else None
            return str(val) if val else ""
        return {
            "registrar": _str(w.registrar),
            "creation_date": _str(w.creation_date),
            "expiration_date": _str(w.expiration_date),
            "updated_date": _str(w.updated_date),
            "name_servers": [str(ns).lower() for ns in (w.name_servers or [])],
            "raw": str(w.text)[:2000] if hasattr(w, "text") else "",
        }
    except Exception:
        return {}


async def detect_technologies(body: str, headers: dict) -> list[str]:
    techs: list[str] = []
    body_lower = body.lower()
    headers_lower = {k.lower(): v.lower() for k, v in headers.items()}

    signatures = {
        "WordPress": ["wp-content", "wp-includes", "wordpress"],
        "Shopify": ["cdn.shopify.com", "shopify"],
        "React": ["__react", "data-reactroot", "_next"],
        "Next.js": ["__next", "_next/static"],
        "Vue.js": ["vue.js", "__vue__", "data-v-"],
        "Angular": ["ng-version", "angular"],
        "Bootstrap": ["bootstrap.min.css", "bootstrap.css"],
        "jQuery": ["jquery.min.js", "jquery.js"],
        "PHP": ["x-powered-by: php"],
        "Nginx": ["nginx"],
        "Apache": ["apache"],
        "Cloudflare": ["cloudflare", "cf-ray"],
        "AWS": ["amazonaws.com", "x-amzn-requestid"],
        "Google Analytics": ["google-analytics.com", "gtag("],
        "Facebook Pixel": ["connect.facebook.net/en_US/fbevents"],
        "Tailwind CSS": ["tailwind"],
        "Wix": ["wixsite.com", "_wix"],
        "Squarespace": ["squarespace.com"],
    }

    for tech, patterns in signatures.items():
        for pattern in patterns:
            if pattern in body_lower or any(pattern in v for v in headers_lower.values()):
                techs.append(tech)
                break

    server = headers_lower.get("server", "")
    if server and server not in [t.lower() for t in techs]:
        techs.append(f"Server: {headers.get('Server', server)}")

    x_powered = headers.get("X-Powered-By") or headers.get("x-powered-by", "")
    if x_powered:
        techs.append(f"X-Powered-By: {x_powered}")

    return list(dict.fromkeys(techs))


async def check_web_archive(domain: str, scanner: AsyncScanner) -> int:
    url = f"https://web.archive.org/cdx/search/cdx?url={domain}&output=json&limit=1&fl=timestamp"
    code, _, body = await scanner.get(url)
    if code == 200:
        try:
            data = json.loads(body)
            return max(0, len(data) - 1)
        except Exception:
            pass
    return 0


async def scan_domain(
    target: str,
    scanner: AsyncScanner,
) -> DomainResult:
    domain = normalize_domain(target)
    result = DomainResult(domain=domain)

    try:
        result.ip_address = socket.gethostbyname(domain)
    except socket.gaierror:
        pass

    if result.ip_address:
        ip_info = await get_ip_info(result.ip_address, scanner)
        result.country = ip_info.get("country", "")
        result.org = ip_info.get("org", "")
        result.isp = ip_info.get("org", "").split(" ", 1)[-1] if " " in ip_info.get("org", "") else ""

    whois_info = await get_whois_info(domain)
    if whois_info:
        result.registrar = whois_info.get("registrar", "")
        result.registered_date = whois_info.get("creation_date", "")
        result.expiry_date = whois_info.get("expiration_date", "")
        result.updated_date = whois_info.get("updated_date", "")
        result.name_servers = whois_info.get("name_servers", [])
        result.whois_raw = whois_info.get("raw", "")

    result.dns_records = await get_dns_records(domain)
    result.certificates = await get_crt_certificates(domain, scanner)

    code, _, body = await scanner.get(f"https://{domain}")
    if code > 0:
        import aiohttp
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(f"https://{domain}", timeout=aiohttp.ClientTimeout(total=10)) as resp:
                    headers_dict = dict(resp.headers)
                    body_text = await resp.text(errors="replace")
            result.headers = {k: v for k, v in headers_dict.items() if k.lower() in [
                "server", "x-powered-by", "content-type", "x-frame-options",
                "strict-transport-security", "content-security-policy", "x-content-type-options",
                "permissions-policy", "referrer-policy", "cf-ray", "x-cache",
            ]}
            result.technologies = await detect_technologies(body_text, headers_dict)
        except Exception:
            pass

    result.web_archive_count = await check_web_archive(domain, scanner)

    return result
