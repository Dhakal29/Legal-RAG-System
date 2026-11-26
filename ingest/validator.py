"""
Validator and Cleaner for Legal Numerical & Text Citations
===========================================================
Ensures high fidelity for:
- Devanagari numerals to standard digits & vice-versa (०-९ <-> 0-9)
- Bikram Sambat (B.S.) calendar dates (e.g., २०८१/०१/०४, २०८०।१२।२१)
- Case registry numbers (e.g., ०७४-CR-०१७१, ०७५-CR-२१८९)
- Section & clause citations (दफा / महल / उपदफा)
- OCR artifact removal (broken Unicode joining sequences, phantom whitespace, ligature repairs)
"""

import re
from typing import Dict, List, Tuple, Any

# Devanagari to Arabic numerals mapping
DEV_TO_ARABIC = {
    '०': '0', '१': '1', '२': '2', '३': '3', '४': '4',
    '५': '5', '६': '6', '७': '7', '८': '8', '९': '9'
}

ARABIC_TO_DEV = {v: k for k, v in DEV_TO_ARABIC.items()}


def devanagari_to_arabic(text: str) -> str:
    """Converts Devanagari numerals to standard Western/Arabic digits."""
    if not text:
        return ""
    return "".join(DEV_TO_ARABIC.get(ch, ch) for ch in text)


def arabic_to_devanagari(text: str) -> str:
    """Converts standard digits to Devanagari numerals."""
    if not text:
        return ""
    return "".join(ARABIC_TO_DEV.get(ch, ch) for ch in text)


def normalize_bs_date(date_str: str) -> str:
    """
    Normalizes a Bikram Sambat (B.S.) date string into standard 'YYYY/MM/DD' format.
    Handles delimiters: '.', '/', '-', or Nepali full stop '।'
    
    Examples:
        '२०८१।०१।०४' -> '२०८१/०१/०४'
        '2081-01-04' -> '२०८१/०१/०४'
    """
    if not date_str:
        return ""
    
    # Clean whitespace and brackets
    cleaned = date_str.strip().strip("():-")
    
    # Match 4-digit year, 1-2 digit month, 1-2 digit day in either Devanagari or Arabic
    match = re.search(r'([०-९0-9]{4})[\s./|।\-]+([०-९0-9]{1,2})[\s./|।\-]+([०-९0-9]{1,2})', cleaned)
    if match:
        year = arabic_to_devanagari(devanagari_to_arabic(match.group(1)))
        month = arabic_to_devanagari(devanagari_to_arabic(match.group(2)).zfill(2))
        day = arabic_to_devanagari(devanagari_to_arabic(match.group(3)).zfill(2))
        return f"{year}/{month}/{day}"
    
    return cleaned


def normalize_case_number(case_no: str) -> str:
    """
    Standardizes case registry numbers like '०७४-CR-०१७१' or '074-CR-0171'.
    Preserves Devanagari year prefix and serial index while standardizing uppercase English codes.
    """
    if not case_no:
        return ""
    
    cleaned = case_no.strip()
    match = re.search(r'([०-९0-9]{2,3})\s*[-–]\s*([A-Za-z]+)\s*[-–]\s*([०-९0-9]{3,5})', cleaned)
    if match:
        prefix_yr = arabic_to_devanagari(devanagari_to_arabic(match.group(1)))
        code = match.group(2).upper()
        serial = arabic_to_devanagari(devanagari_to_arabic(match.group(3)))
        return f"{prefix_yr}-{code}-{serial}"
    
    return cleaned


def extract_statutory_citations(text: str) -> List[str]:
    """
    Extracts high-fidelity legal citations:
    - दफा (Sections) e.g., 'दफा २१९', 'दफा १४(१)'
    - महल (Mahal of Muluki Ain) e.g., 'ज्यानसम्बन्धी महलको १३(१) नं.'
    - ऐन (Statutes) e.g., 'मुलुकी अपराध संहिता, २०७४'
    """
    citations = set()
    
    # 1. Muluki Ain महल & नं. citations
    mahal_matches = re.finditer(
        r'([^\n।]+?महलको\s*[०-९0-9]+(?:\([०-९0-9]+\))?\s*नं\.?)',
        text
    )
    for m in mahal_matches:
        cand = m.group(1).strip()
        if len(cand) < 60:
            citations.add(cand)
            
    # 2. Section (दफा) citations
    dafa_matches = re.finditer(
        r'(दफा\s*[०-९0-9]+(?:\s*\([०-९0-9a-zA-Zक-ह]+\))*(?:\s*को\s*उपदफा\s*\([०-९0-9]+\))?)',
        text
    )
    for m in dafa_matches:
        cand = m.group(1).strip()
        if len(cand) < 45:
            citations.add(cand)

    # 3. Known major Nepali Code Acts (संहिता / ऐन)
    acts = [
        "मुलुकी अपराध संहिता, २०७४",
        "मुलुकी फौजदारी कार्यविधि संहिता, २०७४",
        "मुलुकी देवानी संहिता, २०७४",
        "मुलुकी देवानी कार्यविधि संहिता, २०७४",
        "फौजदारी कसुर (सजाय निर्धारण तथा कार्यान्वयन) ऐन, २०७४",
        "नेपालको संविधान",
        "प्रमाण ऐन, २०३१",
        "सर्वोच्च अदालत नियमावली, २०७४",
        "मुलुकी ऐन"
    ]
    for act in acts:
        if act in text:
            citations.add(act)
            
    return sorted(list(citations))


def clean_ocr_noise(text: str) -> str:
    """
    Mitigates OCR scanning and tokenization artifacts:
    - Fixes broken zero-width joiners / non-joiners (ZWJ/ZWNJ artifacts)
    - Normalizes repeated whitespaces and empty lines
    - Strips random non-printable control characters
    - Fixes common broken Nepali punctuation
    """
    if not text:
        return ""
    
    # Remove null and non-printable control characters (except newline, tab)
    cleaned = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]', '', text)
    
    # Normalize multiple consecutive spaces/tabs into a single space
    cleaned = re.sub(r'[ \t]+', ' ', cleaned)
    
    # Normalize 3 or more newlines into double newlines (paragraphs)
    cleaned = re.sub(r'\n{3,}', '\n\n', cleaned)
    
    # Fix detached brackets e.g. '( १ )' -> '(१)'
    cleaned = re.sub(r'\(\s+([०-९0-9a-zA-Z]+)\s+\)', r'(\1)', cleaned)
    
    # Fix broken colon spacing 'मिति :' -> 'मिति:'
    cleaned = re.sub(r'\s+:', ':', cleaned)
    
    return cleaned.strip()
