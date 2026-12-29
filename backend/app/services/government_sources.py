"""
Government-data provenance intelligence for The Sweep.

Important:
A CSV file alone cannot always prove its original source.
Therefore this service produces an evidence-based classification:

    verified
    likely_government
    unverified

The system never rejects an unverified dataset.
"""

from __future__ import annotations

import re
from io import BytesIO
from urllib.parse import urlparse

import pandas as pd


# ---------------------------------------------------------
# Government domains
# ---------------------------------------------------------

APPROVED_GOVERNMENT_DOMAINS = {
    "gov.in",
    "nic.in",
    "mil.in",
    "data.gov.in",
    "api.data.gov.in",
}


# ---------------------------------------------------------
# Government organizations / terminology
# ---------------------------------------------------------

STRONG_GOVERNMENT_TERMS = {
    "government of india",
    "govt of india",
    "government of west bengal",
    "govt of west bengal",
    "government of maharashtra",
    "government of karnataka",
    "government of tamil nadu",
    "government of odisha",
    "government of punjab",
    "government of kerala",
    "government of delhi",
    "government of assam",
    "government of bihar",
    "government of gujarat",
    "government of rajasthan",
    "government of uttar pradesh",
    "government of telangana",
    "government of andhra pradesh",
    "government of sikkim",
    "government of tripura",
    "government of uttarakhand",
    "government of jharkhand",
    "government of chhattisgarh",
    "government of goa",
    "government of haryana",
    "government of himachal pradesh",
    "government of manipur",
    "government of meghalaya",
    "government of mizoram",
    "government of nagaland",
    "government of arunachal pradesh",
    "government of madhya pradesh",
    "government of jammu and kashmir",
    "government of india",
    "national informatics centre",
    "national informatics center",
    "nic",
    "ministry of",
    "department of",
    "directorate of",
    "municipal corporation",
    "district administration",
    "district magistrate",
    "collectorate",
    "state government",
    "central government",
}


PROVENANCE_COLUMNS = {
    "source",
    "source_url",
    "dataset_url",
    "data_source",
    "source_organization",
    "source_organisation",
    "publisher",
    "organization",
    "organisation",
    "department",
    "ministry",
    "website",
    "provenance",
    "origin",
    "reference_url",
    "reference_urls",
    "jurisdiction",
    "license",
    "licence",
}


# ---------------------------------------------------------
# Helpers
# ---------------------------------------------------------

def _normalize(value: object) -> str:
    return (
        str(value)
        .strip()
        .lower()
        .replace("_", " ")
        .replace("-", " ")
    )


def _is_government_domain(hostname: str) -> bool:
    hostname = hostname.lower().rstrip(".")

    return any(
        hostname == domain
        or hostname.endswith("." + domain)
        for domain in APPROVED_GOVERNMENT_DOMAINS
    )


def _extract_urls(value: object) -> list[str]:
    return re.findall(
        r"https?://[^\s,;\"'<>]+",
        str(value),
        flags=re.IGNORECASE,
    )


def _contains_government_email(value: object) -> bool:
    emails = re.findall(
        r"[\w.+-]+@[\w.-]+",
        str(value),
        flags=re.IGNORECASE,
    )

    for email in emails:
        domain = email.split("@")[-1].lower()

        if _is_government_domain(domain):
            return True

    return False


def _government_terms(value: object) -> list[str]:
    text = _normalize(value)

    found = []

    for term in STRONG_GOVERNMENT_TERMS:
        if term in text:
            found.append(term)

    return found


def _normalized_column_names(columns) -> dict[str, str]:
    result = {}

    for column in columns:
        result[_normalize(column)] = str(column)

    return result


# ---------------------------------------------------------
# Main provenance engine
# ---------------------------------------------------------

def verify_csv_source(
    file_bytes: bytes,
    filename: str | None = None,
) -> dict:
    """
    Analyze CSV provenance without requiring the user to enter a URL.

    Confidence:
        90-100 -> verified
        65-89  -> likely_government
        <65    -> unverified
    """

    try:
        frame = pd.read_csv(BytesIO(file_bytes))
    except Exception:
        return {
            "verified": False,
            "status": "unverified",
            "confidence": 0,
            "is_government_source": False,
            "verification_method": "csv_provenance_intelligence",
            "evidence": [],
            "reasons": [
                "The CSV could not be inspected for provenance evidence."
            ],
            "domain": None,
            "source_url": None,
        }

    evidence: list[dict] = []
    score = 0
    source_url = None
    source_domain = None

    normalized_columns = _normalized_column_names(frame.columns)

    # -----------------------------------------------------
    # 1. Explicit provenance columns
    # -----------------------------------------------------

    provenance_columns = []

    for normalized, original in normalized_columns.items():
        if normalized in PROVENANCE_COLUMNS:
            provenance_columns.append(original)

    for column in provenance_columns:
        values = frame[column].dropna().astype(str).head(1000)

        for value in values:

            # Government URL
            for url in _extract_urls(value):

                parsed = urlparse(url)

                hostname = parsed.hostname

                if hostname and _is_government_domain(hostname):
                    score = max(score, 100)

                    source_url = url
                    source_domain = hostname

                    evidence.append(
                        {
                            "type": "government_url",
                            "column": str(column),
                            "value": url,
                            "strength": "very_strong",
                        }
                    )

            # Government email
            if _contains_government_email(value):
                score = max(score, 95)

                evidence.append(
                    {
                        "type": "government_email",
                        "column": str(column),
                        "strength": "very_strong",
                    }
                )

            # Government organization
            terms = _government_terms(value)

            if terms:
                score = max(score, 85)

                evidence.append(
                    {
                        "type": "government_organization",
                        "column": str(column),
                        "matches": terms[:5],
                        "strength": "strong",
                    }
                )

    # -----------------------------------------------------
    # 2. Inspect all textual columns
    # -----------------------------------------------------

    text_columns = frame.select_dtypes(
        include=["object", "string"]
    ).columns

    for column in text_columns:

        values = frame[column].dropna().astype(str).head(500)

        for value in values:

            # Don't let ordinary text alone give a false
            # "verified" result.
            terms = _government_terms(value)

            if terms:
                score = max(score, 70)

                evidence.append(
                    {
                        "type": "government_text_signal",
                        "column": str(column),
                        "matches": terms[:5],
                        "strength": "moderate",
                    }
                )

            for url in _extract_urls(value):

                parsed = urlparse(url)
                hostname = parsed.hostname

                if hostname and _is_government_domain(hostname):

                    score = max(score, 100)

                    source_url = source_url or url
                    source_domain = hostname

                    evidence.append(
                        {
                            "type": "government_url",
                            "column": str(column),
                            "value": url,
                            "strength": "very_strong",
                        }
                    )

    # -----------------------------------------------------
    # 3. Filename signals
    # -----------------------------------------------------

    if filename:

        filename_terms = _government_terms(filename)

        if filename_terms:

            score = max(score, min(score + 15, 75))

            evidence.append(
                {
                    "type": "filename_signal",
                    "value": filename,
                    "matches": filename_terms[:5],
                    "strength": "weak",
                }
            )

    # -----------------------------------------------------
    # 4. Column-name signals
    # -----------------------------------------------------

    government_column_matches = []

    for column in frame.columns:

        matches = _government_terms(column)

        if matches:
            government_column_matches.extend(matches)

    if government_column_matches:

        score = max(score, min(score + 10, 70))

        evidence.append(
            {
                "type": "government_column_signal",
                "matches": list(
                    dict.fromkeys(government_column_matches)
                )[:10],
                "strength": "weak",
            }
        )

    # -----------------------------------------------------
    # Remove duplicate evidence
    # -----------------------------------------------------

    unique_evidence = []

    seen = set()

    for item in evidence:

        key = repr(sorted(item.items()))

        if key not in seen:
            seen.add(key)
            unique_evidence.append(item)

    evidence = unique_evidence[:50]

    # -----------------------------------------------------
    # Classification
    # -----------------------------------------------------

    if score >= 90:

        status = "verified"

        reason = (
            "Strong government provenance evidence was found "
            "in the dataset."
        )

        verified = True
        is_government_source = True

    elif score >= 65:

        status = "likely_government"

        reason = (
            "The dataset contains strong indicators associated "
            "with a government organization or government dataset, "
            "but the original source cannot be cryptographically "
            "proven from the CSV alone."
        )

        verified = False
        is_government_source = True

    else:

        status = "unverified"

        reason = (
            "No sufficiently strong government provenance evidence "
            "was found inside the CSV."
        )

        verified = False
        is_government_source = False

    return {
        "verified": verified,
        "status": status,
        "confidence": score,
        "is_government_source": is_government_source,
        "verification_method": "csv_provenance_intelligence",
        "domain": source_domain,
        "source_url": source_url,
        "evidence": evidence,
        "reasons": [reason],
        "inspected_columns": [str(column) for column in frame.columns],
    }