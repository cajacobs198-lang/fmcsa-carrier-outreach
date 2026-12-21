"""Turn raw census rows into contacts a person can act on."""
import re
from collections import defaultdict

SUFFIXES = {"JR", "SR", "II", "III", "IV"}
TITLES = {"PRESIDENT", "VICE", "PARTNER", "OWNER", "CEO", "MANAGER", "MEMBER"}
NOT_A_PERSON = re.compile(r"@|&|\d|NO NAME|\b(LLC|INC|CORP|TRANSPORTATION|TRUCKING)\b")
EMAIL = re.compile(r"[^@\s,;]+@[^@\s,;]+\.[a-z]{2,}")
PERSONAL_DOMAINS = {
    "gmail.com", "yahoo.com", "hotmail.com", "aol.com", "outlook.com", "icloud.com",
    "comcast.net", "msn.com", "att.net", "sbcglobal.net", "live.com", "bellsouth.net",
    "verizon.net", "ymail.com", "me.com", "cox.net", "charter.net",
}


def capitalize(word):
    if word.upper() in {"II", "III", "IV"}:
        return word.upper()
    word = "-".join(part[:1].upper() + part[1:] for part in word.lower().split("-"))
    return re.sub(r"^(O'|Mc)([a-z])", lambda m: m[1] + m[2].upper(), word)


def parse_name(raw):
    """Return (full, first, last, problems) from a free-text officer name."""
    name = re.sub(r"\(.*?\)", " ", (raw or "").strip())
    if not name:
        return "", "", "", ["no officer name"]
    problems = []
    before, _, after_comma = name.partition(",")
    extra = {re.sub(r"\W", "", w).upper() for w in after_comma.split()} - {""}
    if NOT_A_PERSON.search(name.upper()) or extra - SUFFIXES - TITLES:
        problems.append("check name")
    words = [w.strip(".") for w in re.split(r"[\s,]+", name) if w.strip(".")]
    words = [w for w in words if w.upper() not in TITLES]
    core = [w for w in words if w.upper() not in SUFFIXES]
    if len(core) < 2 and "check name" not in problems:
        problems.append("check name")
    if core and len(core[0]) == 1:
        problems.append("first name is an initial")
    first = capitalize(core[0]) if core else ""
    last = capitalize(core[-1]) if len(core) > 1 else ""
    return " ".join(map(capitalize, words)), first, last, problems


def is_likely_owner(last_name, *company_names):
    """True when the officer's surname is a whole word in the company's name."""
    if len(last_name) < 3:
        return False
    pattern = r"\b" + re.escape(last_name.upper()) + r"('?S)?\b"
    return re.search(pattern, " ".join(company_names).upper()) is not None


def format_phone(raw):
    digits = re.sub(r"\D", "", raw or "")
    if len(digits) == 11 and digits[0] == "1":
        digits = digits[1:]
    if len(digits) != 10 or digits[0] in "01":
        return ""
    return f"({digits[:3]}) {digits[3:6]}-{digits[6:]}"


def check_email(raw, shared_emails):
    """Return (email, type, problems)."""
    email = (raw or "").strip().lower()
    if not email:
        return "", "", ["no email"]
    if not EMAIL.fullmatch(email):
        return "", "", ["bad email"]
    kind = "personal" if email.split("@")[1] in PERSONAL_DOMAINS else "company"
    if email in shared_emails:
        return email, kind, [f"email used by {shared_emails[email]} carriers, may be an agent"]
    return email, kind, []


def to_contact(row, shared_emails=()):
    text = lambda key: (row.get(key) or "").strip()
    number = lambda key: int(float(row.get(key) or 0))
    full, first, last, name_problems = parse_name(text("company_officer_1"))
    email, email_type, email_problems = check_email(text("email_address"), shared_emails)
    updated = text("mcs150_date") or text("add_date")
    owner = not name_problems and is_likely_owner(last, text("legal_name"), text("dba_name"))
    return {
        "first_name": first,
        "last_name": last,
        "full_name": full,
        "likely_owner": "Y" if owner else "",
        "company": text("legal_name"),
        "dba": text("dba_name"),
        "email": email,
        "email_type": email_type,
        "phone": format_phone(text("phone")),
        "city": text("phy_city").title(),
        "state": text("phy_state"),
        "zip": text("phy_zip"),
        "trucks": number("truck_units"),
        "trailers": sum(map(number, ("owntrail", "trmtrail", "trptrail"))),
        "drivers": number("total_drivers"),
        "for_hire": "Y" if "FOR HIRE" in text("classdef") else "N",
        "hauls_refrigerated": "Y" if text("crgo_coldfood") == "X" else "",
        "hauls_produce": "Y" if text("crgo_produce") == "X" else "",
        "dot_number": text("dot_number"),
        "record_updated": f"{updated[:4]}-{updated[4:6]}-{updated[6:8]}" if updated else "",
        "other_dot_numbers": "",
        "review": "; ".join(name_problems + email_problems),
    }


def merge_duplicates(contacts):
    """One row per person: the same name and email can hold several DOT numbers."""
    groups = defaultdict(list)
    for contact in contacts:
        key = (contact["email"], contact["full_name"].lower())
        groups[key if contact["email"] else contact["dot_number"]].append(contact)
    merged = []
    for group in groups.values():
        group.sort(key=lambda c: -c["trucks"])
        keep = dict(group[0])
        keep["other_dot_numbers"] = " ".join(c["dot_number"] for c in group[1:])
        merged.append(keep)
    return merged


def rank(contacts):
    """Ready-to-contact rows first, likely owners at the top."""
    return sorted(contacts, key=lambda c: (bool(c["review"]), c["likely_owner"] != "Y",
                                           c["state"], c["company"]))


def safe_cell(value):
    """Stop free text from running as a formula when the CSV is opened in Excel."""
    return "'" + value if isinstance(value, str) and value[:1] in tuple("=+-@") else value
