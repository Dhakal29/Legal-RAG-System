"""
Nepali Legal Document OCR & Legacy Encoding Cleaner
===================================================
Normalizes font artifacts, ligatures, and fragmented Devanagari characters
commonly produced when extracting text from official Nepal Kanoon Patrika (NKP)
and Supreme Court PDFs.
"""

import re
from typing import Dict

# Dictionary mapping common broken ligatures & legacy font artifacts
# found in official Supreme Court / NKP digital documents to standard Unicode
LEGACY_FONT_FIXES: Dict[str, str] = {
    '®ी': 'श्री',
    'Æयायाधीश': 'न्यायाधीश',
    'पूणª': 'पूर्ण',
    'सवō¸च': 'सर्वोच्च',
    'मुĥा': 'मुद्दा',
    'फै सला': 'फैसला',
    'िमित': 'मिति',
    'ÿितवादी': 'प्रतिवादी',
    'ÿÂयथê': 'प्रत्यर्थी',
    'ÿÂयथê / वादी': 'प्रत्यर्थी / वादी',
    'ÿितवादीका': 'प्रतिवादीका',
    'िवłĦ': 'विरुद्ध',
    'िजÐला': 'जिल्ला',
    'बÖने': 'बस्ने',
    'पÂनी': 'पत्नी',
    'पÂ नी': 'पत्नी',
    'सÌबÆध': 'सम्बन्ध',
    'सÌपा': 'सम्पा',
    'अिधकृ त': 'अधिकृत',
    'िवĬान': 'विद्वान्',
    'िवĬान्': 'विद्वान्',
    'अिधवĉा': 'अधिवक्ता',
    'अिधवĉाहł': 'अधिवक्ताहरू',
    'वåरķ': 'वरिष्ठ',
    'Ôयामÿसाद': 'श्यामप्रसाद',
    'खर ेल': 'खरेल',
    'ÿकाश': 'प्रकाश',
    'ÿकाशमान': 'प्रकाशमान',
    '®ेķ': 'श्रेष्ठ',
    'तफª': 'तर्फ',
    'हòनु': 'हुनु',
    'ह òनु': 'हुनु',
    'हòनुपन¥': 'हुनुपर्ने',
    'हòने': 'हुने',
    'ह òने': 'हुने',
    'नहòने': 'नहुने',
    'नह òने': 'नहुने',
    'łपमा': 'रूपमा',
    'हłको': 'हरूको',
    'हłले': 'हरूले',
    'हł': 'हरू',
    'ÿमाण': 'प्रमाण',
    'अिÖतÂव': 'अस्तित्व',
    'ŀिĶ': 'दृष्टि',
    'स ंर±ण': 'संरक्षण',
    'भÆने': 'भन्ने',
    'प±': 'पक्ष',
    'Óया´या': 'व्याख्या',
    'िव²': 'विज्ञ',
    'सÌपि°': 'सम्पत्ति',
    'सÌभावना': 'सम्भावना',
    'अिÆतम': 'अन्तिम',
    'भ ुĉानी': 'भुक्तानी',
    'माý': 'मात्र',
    'अथ ª': 'अर्थ',
    'िनण ªय': 'निर्णय',
    'कान ून': 'कानून',
    'ÿकरण': 'प्रकरण',
    'nनण¹य': 'निर्णय',
    'सÌमाननीय': 'सम्माननीय',
    'ÿधान': 'प्रधान',
    'पाÁ डेय': 'पाण्डेय',
    'पाÁडेय': 'पाण्डेय',
    'ढुङ् गाना': 'ढुङ्गाना',
    'अङ् क': 'अङ्क',
    'िपýका': 'पत्रिका',
    'िपýकानेपाल': 'पत्रिका नेपाल',
    'ÖतुवÆतु': 'स्तुवन्तु',
    'नीितिनपुणा': 'नीतिनिपुणा',
    'लàमी': 'लक्ष्मी',
    'ÿिवचलिÆत': 'प्रविचलन्ति',
    'पदंदं': 'पदं',
    'िनþा': 'निद्रा',
    'भूकÌप': 'भूकम्प',
    'िबमा': 'बीमा',
    'बÆदी': 'बन्दी',
}


def clean_pdf_ocr_text(text: str) -> str:
    """
    Cleans raw PDF text extraction:
    1. Replaces known font glyph artifacts with standard Devanagari Unicode.
    2. Merges artificially broken spaces inside words (e.g., 'म ुद्दा' -> 'मुद्दा').
    3. Normalizes repeated spaces and blank lines.
    """
    if not text:
        return ""

    cleaned = text
    for artifact, correct in LEGACY_FONT_FIXES.items():
        cleaned = cleaned.replace(artifact, correct)

    # Clean intra-word broken spaces around Nepali matras
    # e.g., 'म ु' -> 'मु', 'प ु' -> 'पु', 'क ु' -> 'कु', 'ठ े' -> 'ठे'
    cleaned = re.sub(r'([क-ह])\s+([ुूेैोौ्ंँः])', r'\1\2', cleaned)

    # Clean punctuation spacing
    cleaned = re.sub(r'\s+([।,:;])', r'\1', cleaned)
    cleaned = re.sub(r'[ \t]+', ' ', cleaned)
    cleaned = re.sub(r'\n{3,}', '\n\n', cleaned)

    return cleaned.strip()
