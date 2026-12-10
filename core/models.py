from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional
from datetime import datetime


class Status(str, Enum):
    FOUND = "FOUND"
    NOT_FOUND = "NOT_FOUND"
    UNKNOWN = "UNKNOWN"
    ERROR = "ERROR"
    RATE_LIMITED = "RATE_LIMITED"


class ScanType(str, Enum):
    USERNAME = "username"
    EMAIL = "email"
    PHONE = "phone"
    DOMAIN = "domain"
    PERSON = "person"
    ANDROID = "android"
    IP = "ip"


@dataclass
class SiteResult:
    site_name: str
    url: str
    status: Status
    category: str = "unknown"
    response_time: float = 0.0
    http_code: int = 0
    is_nsfw: bool = False
    extra: dict = field(default_factory=dict)
    error: Optional[str] = None


@dataclass
class EmailBreachEntry:
    name: str
    domain: str
    breach_date: str
    description: str
    data_classes: list[str]


@dataclass
class EmailResult:
    email: str
    valid: bool = False
    deliverable: bool = False
    domain: str = ""
    provider: str = ""
    disposable: bool = False
    free_provider: bool = False
    gravatar_url: Optional[str] = None
    breaches: list[EmailBreachEntry] = field(default_factory=list)
    associated_usernames: list[str] = field(default_factory=list)
    social_profiles: list[SiteResult] = field(default_factory=list)
    extra: dict = field(default_factory=dict)


@dataclass
class PhoneResult:
    number: str
    formatted_e164: str = ""
    formatted_national: str = ""
    formatted_international: str = ""
    country_code: str = ""
    country_name: str = ""
    region: str = ""
    carrier: str = ""
    line_type: str = ""
    is_valid: bool = False
    is_possible: bool = False
    whatsapp: Optional[bool] = None
    telegram: Optional[bool] = None
    social_profiles: list[SiteResult] = field(default_factory=list)
    extra: dict = field(default_factory=dict)


@dataclass
class DomainRecord:
    record_type: str
    value: str
    ttl: int = 0


@dataclass
class DomainResult:
    domain: str
    ip_address: Optional[str] = None
    country: str = ""
    org: str = ""
    isp: str = ""
    registrar: str = ""
    registered_date: Optional[str] = None
    expiry_date: Optional[str] = None
    updated_date: Optional[str] = None
    name_servers: list[str] = field(default_factory=list)
    dns_records: list[DomainRecord] = field(default_factory=list)
    certificates: list[dict] = field(default_factory=list)
    technologies: list[str] = field(default_factory=list)
    web_archive_count: int = 0
    headers: dict = field(default_factory=dict)
    whois_raw: str = ""
    extra: dict = field(default_factory=dict)


@dataclass
class PersonResult:
    name: str
    location: str = ""
    age_range: str = ""
    email_patterns: list[str] = field(default_factory=list)
    social_profiles: list[SiteResult] = field(default_factory=list)
    web_mentions: list[dict] = field(default_factory=list)
    images: list[str] = field(default_factory=list)
    extra: dict = field(default_factory=dict)


@dataclass
class UsernameResult:
    username: str
    found: list[SiteResult] = field(default_factory=list)
    not_found: list[SiteResult] = field(default_factory=list)
    unknown: list[SiteResult] = field(default_factory=list)
    errors: list[SiteResult] = field(default_factory=list)
    scan_time: float = 0.0
    total_sites: int = 0


@dataclass
class ScanReport:
    target: str
    scan_type: ScanType
    timestamp: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    username_result: Optional[UsernameResult] = None
    email_result: Optional[EmailResult] = None
    phone_result: Optional[PhoneResult] = None
    domain_result: Optional[DomainResult] = None
    person_result: Optional[PersonResult] = None
    scan_duration: float = 0.0
    errors: list[str] = field(default_factory=list)
