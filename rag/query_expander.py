"""
Implicit / Vague Layperson Query Resolver
==========================================
Maps layperson questions lacking formal legal vocabulary to technical statutory
concepts, legal doctrines, and precedent terminology in Nepali jurisprudence.
"""

from typing import Dict, List, Any
import re


# Knowledge base mapping common colloquial Nepali queries to formal legal concepts
LEGAL_CONCEPT_MAP: Dict[str, Dict[str, Any]] = {
    "जग्गा_मिच्यो": {
        "triggers": ["जग्गा मिच्यो", "जमिन मिच्यो", "बाटो छेकिदियो", "साँध मिच्यो", "घर बनायो मेरो जग्गामा"],
        "technical_terms": ["जग्गा खिचोला", "साँध सिमाना", "निषेधाज्ञा", "हक कायम", "मुलुकी देवानी संहिता, २०७४"],
        "expanded_keywords": "जग्गा खिचोला साँध सिमाना हक कायम निषेधाज्ञा अन्तरिम आदेश मुलुकी देवानी संहिता"
    },
    "अन्तरिम_आदेश": {
        "triggers": ["अन्तरिम आदेश", "रोक्का राख्न", "काम रोक्न", "तत्काल रोक्न", "यथास्थितिमा राख्न"],
        "technical_terms": ["अन्तरिम आदेश", "सुविधाको सन्तुलन (balance of convenience)", "अपूरणीय क्षति (irreparable harm)", "प्रथम दृष्टि (prima facie)", "सर्वोच्च अदालत नियमावली", "मुलुकी देवानी कार्यविधि संहिता"],
        "expanded_keywords": "अन्तरिम आदेश जारी हुने आधार सुविधाको सन्तुलन अपूरणीय क्षति प्रथम दृष्टया प्रमाण मुलुकी देवानी कार्यविधि संहिता दफा १५६"
    },
    "अंशबण्डा": {
        "triggers": ["अंश पाइन", "अंश दिएन", "सम्पत्ति भाग लगाउन", "श्रीमतीले अंश पाउने", "छोराछोरीको अंश"],
        "technical_terms": ["अंश चलन", "अंशबण्डाको महल", "अंशिया", "तायदाती फाँटवारी", "मुलुकी देवानी संहिता"],
        "expanded_keywords": "अंश चलन अंशबण्डा अंशियार मानाचामल तायदाती फाँटवारी सौता तर्फ"
    },
    "बढुवा_पदपूर्ति": {
        "triggers": ["बढुवा", "रिक्त पदपूर्ति", "पदपूर्ति", "लोक सेवा", "विज्ञापन बदर", "निजामती सेवा"],
        "technical_terms": ["निजामती सेवा ऐन, २०४९", "दफा ७क. पदपूर्ति", "आन्तरिक प्रतियोगिता", "ज्येष्ठता र कार्यसम्पादन", "कार्यक्षमताको मूल्याङ्कन"],
        "expanded_keywords": "निजामती सेवा ऐन २०४९ दफा ७ दफा ७क रिक्त पदपूर्ति आन्तरिक प्रतियोगिता बढुवा लोक सेवा आयोग"
    },
    "सम्बन्धविच्छेद": {
        "triggers": ["सम्बन्धविच्छेद", "सम्बन्ध विच्छेद", "डिभोर्स", "पारपाचुके", "लोग्ने स्वास्नी"],
        "technical_terms": ["सम्बन्धविच्छेद", "खानलाउन नदिएको", "मानाचामल", "लोग्ने स्वास्नीको महल"],
        "expanded_keywords": "सम्बन्धविच्छेद मानाचामल अंश चलन मुलुकी देवानी संहिता दफा ९५"
    },
    "कुटपिट_ज्यान": {
        "triggers": ["गोली हान्यो", "मारिदियो", "ज्यान मार्यो", "हत्या गर्यो", "कुटपिट गरेर मार्यो"],
        "technical_terms": ["कर्तव्य ज्यान", "आवेशप्रेरित हत्या", "भवितव्य ज्यान", "ज्यानसम्बन्धी महल", "मुलुकी अपराध संहिता"],
        "expanded_keywords": "गोली हानी मारेको कर्तव्य ज्यान ज्यानसम्बन्धी महलको १३(१) १४ नं. भवितव्य"
    },
    "करणी_बलात्कार": {
        "triggers": ["बलात्कार", "करणी गर्यो", "जबरजस्ती गर्यो", "नाबालिका करणी"],
        "technical_terms": ["जबरजस्ती करणी", "नाबालिका", "मालाकारको सिद्धान्त (principle of corroboration)", "स्वास्थ्य परीक्षण प्रतिवेदन"],
        "expanded_keywords": "जबरजस्ती करणी करणीको महल १ नं. नाबालीका प्रमाण ऐन"
    }
}


class ImplicitQueryResolver:
    """
    Expands vague layperson queries into rich legal terminology.
    """

    def resolve_query(self, query: str) -> Dict[str, Any]:
        """
        Analyzes the incoming query and augments it with technical concepts.
        """
        clean_q = query.strip()
        matched_concepts = []
        expanded_tokens = []

        for category, data in LEGAL_CONCEPT_MAP.items():
            for trigger in data["triggers"]:
                # Match full trigger phrase or exact multi-word match, avoiding single common word false-positives
                if trigger in clean_q:
                    matched_concepts.extend(data["technical_terms"])
                    expanded_tokens.append(data["expanded_keywords"])
                    break

        if expanded_tokens:
            enriched_query = f"{clean_q} {' '.join(set(expanded_tokens))}"
        else:
            enriched_query = clean_q

        return {
            "original_query": clean_q,
            "enriched_query": enriched_query,
            "mapped_legal_concepts": list(set(matched_concepts))
        }
