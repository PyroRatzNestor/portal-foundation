"""Conservative sensitive-content screening for records proposed for public export.

Screening recognizes common patterns only. It is an aid for human review and cannot
establish that a record is free of confidential information.
"""

from __future__ import annotations

import ipaddress
import re
from dataclasses import dataclass
from typing import Any, Iterator

PRIVATE_SHARING_LINK = "PRIVATE_SHARING_LINK"
PRIVATE_FILE_PATH = "PRIVATE_FILE_PATH"
CREDENTIAL = "CREDENTIAL"
PRIVATE_KEY = "PRIVATE_KEY"
CONNECTION_STRING = "CONNECTION_STRING"
RESTRICTION_MARKER = "RESTRICTION_MARKER"
GIS_COORDINATES = "GIS_COORDINATES"
FINANCIAL_DETAIL = "FINANCIAL_DETAIL"
NETWORK_CONFIGURATION = "NETWORK_CONFIGURATION"

_SECRET_ACTION = (
    "Remove the value from the record and keep it only in secure private storage. If it may be real, "
    "rotate or revoke it and check repository history before any push."
)
RECOMMENDED_ACTIONS = {
    PRIVATE_SHARING_LINK: (
        "Remove the private sharing link; cite the document by stable source-document ID or a public "
        "reference, and keep the original link only in secure private storage."
    ),
    PRIVATE_FILE_PATH: "Remove the private or personal account path; replace it with a neutral, non-identifying reference.",
    CREDENTIAL: _SECRET_ACTION,
    PRIVATE_KEY: _SECRET_ACTION,
    CONNECTION_STRING: _SECRET_ACTION,
    RESTRICTION_MARKER: "Remove the restricted content or reclassify the record as non-PUBLIC.",
    GIS_COORDINATES: "Remove precise coordinates or generalize them to a non-identifying area.",
    FINANCIAL_DETAIL: "Remove internal pricing, quotation, cost, or margin details.",
    NETWORK_CONFIGURATION: "Remove site-specific network or device configuration details.",
}
REVIEW_ACTION = (
    "Human review required: confirm this content is public information before export; "
    "edit or reclassify the record if it is not."
)

_PLACEHOLDERS = {"null", "none", "n/a", "na", "unknown", "redacted", "[redacted]", "<redacted>", "tbd", "withheld"}

_SHARING_LINK = re.compile(
    r"(?<![\w.-])(?:[a-z0-9-]+\.)*(?:1drv\.ms|onedrive\.live\.com|onedrive\.com|docs\.live\.net|"
    r"sharepoint\.com|drive\.google\.com|docs\.google\.com|dropbox\.com)(?![\w-])",
    re.IGNORECASE,
)
_PERSONAL_PATH = re.compile(
    r"(?<![A-Za-z0-9])[A-Za-z]:[\\/]+(?:Users|Documents and Settings)[\\/]"
    r"|(?<![\w.:/-])/(?:Users|home)/[^/\s]+"
    r"|(?<![\w/\\])~[\\/]"
    r"|(?<![\w\\])\\\\[A-Za-z0-9._$-]+\\[^\\\s]"
    r"|\bfile:/"
    r"|%(?:USERPROFILE|HOMEPATH|OneDrive|OneDriveCommercial|OneDriveConsumer)%"
    r"|(?<![\w.])OneDrive(?:[ \t]*-[ \t]*[^\\/\r\n.;,]{1,60})?[\\/]",
    re.IGNORECASE,
)
_DRIVE_PATH = re.compile(r"(?<![A-Za-z0-9])[A-Za-z]:[\\/]+")
_SYSTEM_LOCATION = re.compile(r"(?:Program Files(?: \(x86\))?|ProgramData|Windows)(?:[\\/]|$)", re.IGNORECASE)

_PRIVATE_KEY = re.compile(r"-----BEGIN[A-Z0-9 ]*PRIVATE KEY(?: BLOCK)?-----")
_TOKEN = re.compile(
    r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"
    r"|\bgh[pousr]_[A-Za-z0-9]{30,}"
    r"|\bgithub_pat_[A-Za-z0-9_]{20,}"
    r"|\bxox[abposr]-[A-Za-z0-9-]{10,}"
    r"|\b[rs]k_(?:live|test)_[A-Za-z0-9]{10,}"
    r"|\bAIza[0-9A-Za-z_-]{30,}"
    r"|\beyJ[A-Za-z0-9_-]{5,}\.eyJ[A-Za-z0-9_-]{5,}\.[A-Za-z0-9_-]{5,}"
)
_AUTH_HEADER = re.compile(r"\b(?:bearer|basic)\s+(?=[A-Za-z0-9._~+/-]*\d)[A-Za-z0-9._~+/-]{12,}=*", re.IGNORECASE)
_SECRET_NAME = (
    r"(?:pass(?:word|wd|phrase|code)|pwd|client[_ -]?secret|secret(?:[_ -]?key)?|api[_ -]?key|access[_ -]?key|"
    r"private[_ -]?key|(?:auth(?:entication)?|access|refresh|session|id|api|bearer)[_ -]?token|token|psk|"
    r"wpa[_ -]?key|shared[_ -]?access[_ -]?key|account[_ -]?key)"
)
_SECRET_ASSIGNMENT = re.compile(
    rf"(?<![A-Za-z0-9]){_SECRET_NAME}\s*[:=]\s*[\"']?(?P<value>[^\s\"',;]{{4,}})",
    re.IGNORECASE,
)
_PASSWORD_STATEMENT = re.compile(
    r"\b(?:password|passcode|pwd)\s+(?:is|was|set\s+to)\s+[\"']?(?P<value>[^\s\"',;.]{3,})",
    re.IGNORECASE,
)
_PASSWORD_STATEMENT_STOPWORDS = {
    "required", "needed", "stored", "case-sensitive", "changed", "reset", "not", "unknown", "the", "set",
    "configured", "managed", "available", "provided", "shown", "displayed", "entered", "expired", "incorrect",
    "invalid", "optional", "blank", "empty", "redacted", "withheld", "kept", "held", "never", "only",
}
_CONNECTION_STRING = re.compile(
    r"\b[a-z][a-z0-9+.-]*://[^\s/:@]+:[^\s/@]+@"
    r"|\b(?:AccountKey|SharedAccessKey|SharedAccessSignature)\s*="
    r"|[?&]sig=[A-Za-z0-9%+/=]{16,}"
    r"|\b(?:Server|Data Source|Host|Address|Endpoint)\s*=[^;]*;.*?\b(?:Password|Pwd)\s*=\s*[^;\s]+",
    re.IGNORECASE | re.DOTALL,
)

_STRONG_MARKER = re.compile(
    r"\b(?:confidential(?:ity)?|internal[\s_-]+(?:use[\s_-]+)?only|customer[\s_-]+restricted|"
    r"restricted[\s_-]+(?:distribution|document|access|information)|"
    r"do[\s_-]+not[\s_-]+(?:distribute|share|forward|copy|publish|disclose)|"
    r"not[\s_-]+for[\s_-]+(?:public[\s_-]+)?(?:distribution|release|publication|disclosure)|"
    r"under[\s_-]+nda|trade[\s_-]+secrets?|attorney[\s_-]+client)\b",
    re.IGNORECASE,
)
_WEAK_MARKER = re.compile(r"\b(?:proprietary|nda|non[\s_-]?disclosure|customer[\s_-]+specific|privileged)\b", re.IGNORECASE)

_COORDINATE_PAIR = re.compile(
    r"(?<![\w.])([-+]?\d{1,2}\.\d{4,})\s*°?\s*[NS]?\s*[,;/\s]\s*([-+]?\d{1,3}\.\d{4,})(?![\d.]*\d)",
    re.IGNORECASE,
)
_DMS_COORDINATE = re.compile(r"\b\d{1,3}\s*°\s*\d{1,2}\s*['′]\s*\d{1,2}(?:\.\d+)?\s*(?:\"|″|'')?\s*[NSEW]\b")

_CURRENCY_AMOUNT = re.compile(
    r"[$€£¥]\s?\d[\d,]*(?:\.\d+)?"
    r"|\b(?:USD|EUR|GBP|CAD|AUD)\s?\d[\d,]*(?:\.\d+)?"
    r"|\b\d[\d,]*(?:\.\d+)?\s?(?:USD|EUR|GBP|CAD|AUD)\b",
    re.IGNORECASE,
)
_FINANCIAL_TERM = re.compile(
    r"\b(?:quot(?:e|es|ed|ing|ation|ations)|bids?|invoice[ds]?|pricing|prices?|priced|costs?|costing|"
    r"margins?|mark[\s-]?up|discount(?:s|ed)?|labou?r[\s_-]+rates?|purchase[\s_-]+orders?|estimates?|"
    r"budget(?:s|ed)?|proposal|rebates?)\b",
    re.IGNORECASE,
)

_IPV4 = re.compile(r"(?<![\w.])(?:\d{1,3}\.){3}\d{1,3}(?!\.?\d)(?!\w)")
_VERSION_CONTEXT = re.compile(r"\b(?:ver|version|firmware|fw|rev|revision|release|build)\.?\s*[:=#]?\s*$", re.IGNORECASE)
_DOCUMENTATION_NETWORKS = tuple(
    ipaddress.ip_network(network) for network in ("192.0.2.0/24", "198.51.100.0/24", "203.0.113.0/24")
)
_NETWORK_TERM = re.compile(
    r"\b(?:ip|ipv4|address(?:es)?|gateway|subnet|netmask|dns|dhcp|host(?:name)?|server|vpn|router|vlan|"
    r"static|lan|wan|ssid|wi-?fi|remote[\s_-]+access|port)\b",
    re.IGNORECASE,
)
_MAC_ADDRESS = re.compile(r"(?<![\w:-])[0-9A-F]{2}(?:[:-][0-9A-F]{2}){5}(?![\w:-])", re.IGNORECASE)

_KEY_RULES = (
    (CREDENTIAL, "Field name indicates a credential or secret value.", (), (
        "password", "passwd", "passphrase", "passcode", "pwd", "secret", "apikey", "accesskey", "secretkey",
        "privatekey", "token", "connectionstring", "credential", "credentials", "accountkey", "sharedaccesskey",
        "psk", "wpakey",
    )),
    (NETWORK_CONFIGURATION, "Field name indicates device network configuration.", ("ip", "mac", "ipv4", "ipv6"), (
        "ipaddress", "macaddress", "hostname", "ssid", "subnetmask", "netmask", "gateway", "dnsserver",
        "vpnendpoint", "vpnaddress", "staticip", "publicip", "privateip",
    )),
    (GIS_COORDINATES, "Field name indicates geographic coordinates.", (
        "lat", "lng", "lon", "long", "latlng", "latlon", "latlong", "gps", "geo", "geocode", "coordinate",
    ), ("latitude", "longitude", "coordinates", "gpslocation", "geolocation")),
    (FINANCIAL_DETAIL, "Field name indicates pricing, quotation, or cost details.", (), (
        "price", "cost", "costs", "quote", "quotation", "quoteamount", "margin", "markup", "discount",
        "invoice", "invoiceamount", "bidamount", "laborrate", "labourrate", "budget",
    )),
)


@dataclass(frozen=True)
class Finding:
    path: tuple[str | int, ...]
    category: str
    blocking: bool
    reason: str
    key_flagged: bool = False

    @property
    def recommended_action(self) -> str:
        return RECOMMENDED_ACTIONS[self.category] if self.blocking else REVIEW_ACTION


def screen_record(record: dict[str, Any]) -> list[Finding]:
    """Return sensitive-content findings for every string and field name in a record."""
    findings: dict[tuple[tuple[str | int, ...], str], Finding] = {}

    def add(path: tuple[str | int, ...], category: str, blocking: bool, reason: str, key_flagged: bool = False) -> None:
        existing = findings.get((path, category))
        if existing is not None:
            if existing.blocking and not blocking:
                blocking, reason = existing.blocking, existing.reason
            key_flagged = key_flagged or existing.key_flagged
        findings[(path, category)] = Finding(path, category, blocking, reason, key_flagged)

    def visit(value: Any, path: tuple[str | int, ...]) -> None:
        if isinstance(value, dict):
            for key, child in value.items():
                child_path = (*path, key)
                if isinstance(key, str) and _has_content(child):
                    for category, reason in _key_findings(key):
                        add(child_path, category, True, reason)
                    for category, blocking, reason in _text_findings(key):
                        add(child_path, category, blocking, reason, key_flagged=True)
                visit(child, child_path)
        elif isinstance(value, list):
            for index, child in enumerate(value):
                visit(child, (*path, index))
        elif isinstance(value, str):
            for category, blocking, reason in _text_findings(value, screen_markers=path != ("accessClassification",)):
                add(path, category, blocking, reason)

    visit(record, ())
    return list(findings.values())


def withheld_values(record: dict[str, Any], findings: list[Finding]) -> set[str]:
    """Return every scalar value (and flagged field name) under a finding so reports can withhold it."""
    values: set[str] = set()
    for finding in findings:
        node: Any = record
        for part in finding.path:
            node = node[part]
        values.update(_scalar_leaves(node))
        if finding.key_flagged:
            values.add(str(finding.path[-1]))
    return values


def _scalar_leaves(value: Any) -> Iterator[str]:
    if isinstance(value, bool) or value is None:
        return
    if isinstance(value, str):
        if value.strip():
            yield value
    elif isinstance(value, (int, float)):
        yield str(value)
    elif isinstance(value, dict):
        for child in value.values():
            yield from _scalar_leaves(child)
    elif isinstance(value, list):
        for child in value:
            yield from _scalar_leaves(child)


def _has_content(value: Any) -> bool:
    if value is None or isinstance(value, bool):
        return False
    if isinstance(value, str):
        stripped = value.strip()
        return bool(stripped) and stripped.lower() not in _PLACEHOLDERS and set(stripped) != {"*"}
    if isinstance(value, (dict, list)):
        return bool(value)
    return True


def _key_findings(key: str) -> Iterator[tuple[str, str]]:
    normalized = re.sub(r"[^a-z0-9]", "", key.lower())
    for category, reason, exact, suffixes in _KEY_RULES:
        if normalized in exact or any(normalized.endswith(suffix) for suffix in suffixes):
            yield category, reason


def _text_findings(text: str, screen_markers: bool = True) -> Iterator[tuple[str, bool, str]]:
    if _SHARING_LINK.search(text):
        yield PRIVATE_SHARING_LINK, True, "Contains a private cloud sharing link (OneDrive, SharePoint, Google Drive, or Dropbox)."
    yield from _path_findings(text)
    if _PRIVATE_KEY.search(text):
        yield PRIVATE_KEY, True, "Contains private key material."
    if _TOKEN.search(text) or _AUTH_HEADER.search(text) or _has_secret_assignment(text):
        yield CREDENTIAL, True, "Contains a recognizable credential, token, API key, or password assignment."
    elif _has_password_statement(text):
        yield CREDENTIAL, False, "Contains wording that may disclose a password."
    if _CONNECTION_STRING.search(text):
        yield CONNECTION_STRING, True, "Contains a connection string or URL with embedded credentials."
    if screen_markers:
        if _STRONG_MARKER.search(text):
            yield RESTRICTION_MARKER, True, "Contains a confidentiality or restricted-distribution marker."
        elif _WEAK_MARKER.search(text):
            yield RESTRICTION_MARKER, False, "Contains wording that may indicate proprietary or restricted content."
    if _has_coordinates(text):
        yield GIS_COORDINATES, True, "Contains precise geographic coordinates."
    if _CURRENCY_AMOUNT.search(text):
        if _FINANCIAL_TERM.search(text):
            yield FINANCIAL_DETAIL, True, "Contains pricing, quotation, or cost details."
        else:
            yield FINANCIAL_DETAIL, False, "Contains a currency amount; confirm it is not internal pricing."
    yield from _network_findings(text)


def _path_findings(text: str) -> Iterator[tuple[str, bool, str]]:
    if _PERSONAL_PATH.search(text):
        yield PRIVATE_FILE_PATH, True, "Contains a personal account, OneDrive sync, network share, or local file path."
        return
    system_only = None
    for match in _DRIVE_PATH.finditer(text):
        if _SYSTEM_LOCATION.match(text, match.end()):
            system_only = True if system_only is None else system_only
        else:
            system_only = False
    if system_only is False:
        yield PRIVATE_FILE_PATH, True, "Contains a personal account, OneDrive sync, network share, or local file path."
    elif system_only:
        yield PRIVATE_FILE_PATH, False, "Contains a local system file path; confirm it does not identify a customer or site."


def _has_secret_assignment(text: str) -> bool:
    for match in _SECRET_ASSIGNMENT.finditer(text):
        value = match.group("value")
        if value.lower() not in _PLACEHOLDERS and set(value) != {"*"}:
            return True
    return False


def _has_password_statement(text: str) -> bool:
    return any(
        match.group("value").lower() not in _PASSWORD_STATEMENT_STOPWORDS
        for match in _PASSWORD_STATEMENT.finditer(text)
    )


def _has_coordinates(text: str) -> bool:
    if _DMS_COORDINATE.search(text):
        return True
    for match in _COORDINATE_PAIR.finditer(text):
        latitude, longitude = float(match.group(1)), float(match.group(2))
        if abs(latitude) <= 90 and abs(longitude) <= 180:
            return True
    return False


def _network_findings(text: str) -> Iterator[tuple[str, bool, str]]:
    if _MAC_ADDRESS.search(text):
        yield NETWORK_CONFIGURATION, True, "Contains device network configuration (IP or MAC addresses)."
        return
    found = False
    for match in _IPV4.finditer(text):
        if _VERSION_CONTEXT.search(text[max(0, match.start() - 20):match.start()]):
            continue
        try:
            address = ipaddress.IPv4Address(match.group(0))
        except ValueError:
            continue
        if any(address in network for network in _DOCUMENTATION_NETWORKS):
            continue
        if address.is_unspecified or address.is_reserved or address.is_multicast or address.is_loopback:
            continue
        found = True
        break
    if found:
        if _NETWORK_TERM.search(text):
            yield NETWORK_CONFIGURATION, True, "Contains device network configuration (IP or MAC addresses)."
        else:
            yield NETWORK_CONFIGURATION, False, "Contains an IP address; confirm it is not site-specific configuration."
