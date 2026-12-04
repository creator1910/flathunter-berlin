"""Fill the user's application template with details of an expose"""
import re
from collections import defaultdict
from typing import Dict, Optional, Tuple

STREET_PATTERN = re.compile(
    r'(stra(ss|ß)e|str\.?|gasse|allee|chaussee|platz|damm|ufer|ring|weg|steig|zeile|promenade)'
    r'(\s+\d+\s*[a-z]?)?$',
    re.IGNORECASE)
POSTCODE_PATTERN = re.compile(r'\b\d{5}\b')
# "Charmantes Apartment vom 01.01.2027 bis 31.03.2027" -> suffix added by the WG-Gesucht crawler
DATES_SUFFIX_PATTERN = re.compile(r'\s*(vom \S+ bis \S+|ab dem \S+)$')
COMPANY_PATTERN = re.compile(
    r'gmbh|\bag\b|\bkg\b|\bug\b|e\.\s?v\.|immobilien|hausverwaltung|verwaltung|wohnen|'
    r'wohnungs|properties|real estate|living|homes|\beg\b|genossenschaft',
    re.IGNORECASE)


def split_address(address: str) -> Tuple[str, str]:
    """Return (street without house number, district) from the address formats of all crawlers:
    'Raschdorffstraße 15, Berlin Reinickendorf'   (WG-Gesucht)
    '12057 Neukölln'                               (Kleinanzeigen)
    'Kärntener Straße 8, 10827 Berlin, Schöneberg' (ImmoScout)
    'Friedenau, Berlin (12159)'                    (Immowelt)"""
    if not address or address.startswith('http'):
        return '', ''
    street, district = '', ''
    for part in (p.strip() for p in address.split(',')):
        if STREET_PATTERN.search(part) and not street:
            street = re.sub(r'\s+\d+\s*[a-z]?$', '', part, flags=re.IGNORECASE)
            continue
        part = re.sub(r'\(.*?\)', '', part)
        part = POSTCODE_PATTERN.sub('', part)
        part = re.sub(r'\bBerlin\b', '', part).strip(' -')
        if part:
            district = part
    return street, district


def street_phrase(street: str) -> str:
    """'Raschdorffstraße' -> 'in der Raschdorffstraße', 'Heidelberger Platz' -> 'am ...'"""
    lowered = street.lower()
    if re.search(r'(weg|steig)$', lowered):
        return f"im {street}"
    if re.search(r'(platz|damm|ufer|ring)$', lowered):
        return f"am {street}"
    return f"in der {street}"


def greeting(contact: Optional[str]) -> str:
    """Address private landlords by first name, everyone else formally"""
    if contact and not COMPANY_PATTERN.search(contact) and len(contact.split()) <= 3:
        return f"Hallo {contact.split()[0]},"
    return "Sehr geehrte Damen und Herren,"


def build_application(expose: Dict, template: str) -> str:
    """Fill the template's {placeholders}; unknown placeholders are left empty"""
    street, district = split_address(expose.get('address') or '')
    rooms = str(expose.get('rooms') or '').strip()
    rooms = re.sub(r'[.,]0$', '', rooms)
    size = re.sub(r'\s*m²$', '', str(expose.get('size') or '').strip())

    flat = f"{rooms}-Zimmer-Wohnung" if rooms else "Wohnung"
    if size:
        flat += f" ({size} m²)"
    if street:
        flat += " " + street_phrase(street)
        if district:
            flat += f" in {district}"
    elif district:
        flat += f" in {district}"

    move_in = f"zum {expose['from']}" if expose.get('from') else "zum nächstmöglichen Termin"
    values = defaultdict(str, {
        'anrede': greeting(expose.get('contact')),
        'wohnung': flat,
        'titel': DATES_SUFFIX_PATTERN.sub('', expose.get('title') or '').strip(),
        'einzug': move_in,
        'zimmer': rooms,
        'groesse': size,
        'preis': str(expose.get('price') or ''),
        'strasse': street,
        'bezirk': district,
        'plattform': expose.get('crawler', ''),
    })
    text = template.format_map(values).strip()
    # collapse gaps left by empty placeholders
    return re.sub(r'[ \t]{2,}', ' ', text)
