"""
IPC to BNS Version Checker Module

Maps legacy Indian Penal Code (IPC 1860) sections to Bharatiya Nyaya Sanhita (BNS 2023)
counterparts with applicability guidance (Acts committed on/after July 1, 2024 fall under BNS).
"""

import re
import logging

logger = logging.getLogger(__name__)

IPC_TO_BNS_MAP = {
    "302": {"bns_section": "103", "title": "Punishment for Murder", "chapter": "Offences Affecting Human Body"},
    "304A": {"bns_section": "106", "title": "Causing Death by Negligence", "chapter": "Offences Affecting Human Body"},
    "304": {"bns_section": "105", "title": "Culpable Homicide Not Amounting to Murder", "chapter": "Offences Affecting Human Body"},
    "307": {"bns_section": "109", "title": "Attempt to Murder", "chapter": "Offences Affecting Human Body"},
    "279": {"bns_section": "281", "title": "Rash Driving or Riding on a Public Way", "chapter": "Public Safety & Health"},
    "323": {"bns_section": "115(2)", "title": "Punishment for Voluntarily Causing Hurt", "chapter": "Offences Affecting Human Body"},
    "324": {"bns_section": "117", "title": "Voluntarily Causing Hurt by Dangerous Weapons", "chapter": "Offences Affecting Human Body"},
    "325": {"bns_section": "116(2)", "title": "Punishment for Voluntarily Causing Grievous Hurt", "chapter": "Offences Affecting Human Body"},
    "326": {"bns_section": "118", "title": "Voluntarily Causing Grievous Hurt by Dangerous Weapons", "chapter": "Offences Affecting Human Body"},
    "337": {"bns_section": "125(a)", "title": "Causing Hurt by Act Endangering Life", "chapter": "Offences Affecting Human Body"},
    "338": {"bns_section": "125(b)", "title": "Causing Grievous Hurt by Act Endangering Life", "chapter": "Offences Affecting Human Body"},
    "375": {"bns_section": "63", "title": "Rape (Definition)", "chapter": "Offences Against Women & Children"},
    "376": {"bns_section": "64", "title": "Punishment for Rape", "chapter": "Offences Against Women & Children"},
    "378": {"bns_section": "303(1)", "title": "Theft (Definition)", "chapter": "Offences Against Property"},
    "379": {"bns_section": "303(2)", "title": "Punishment for Theft", "chapter": "Offences Against Property"},
    "380": {"bns_section": "305", "title": "Theft in Dwelling House", "chapter": "Offences Against Property"},
    "381": {"bns_section": "306", "title": "Theft by Clerk or Servant", "chapter": "Offences Against Property"},
    "384": {"bns_section": "308", "title": "Extortion", "chapter": "Offences Against Property"},
    "392": {"bns_section": "309", "title": "Robbery", "chapter": "Offences Against Property"},
    "395": {"bns_section": "310", "title": "Dacoity", "chapter": "Offences Against Property"},
    "406": {"bns_section": "316", "title": "Criminal Breach of Trust", "chapter": "Offences Against Property"},
    "420": {"bns_section": "318(4)", "title": "Cheating and Dishonestly Inducing Delivery of Property", "chapter": "Offences Against Property"},
    "468": {"bns_section": "336(3)", "title": "Forgery for Purpose of Cheating", "chapter": "Offences Relating to Documents"},
    "498A": {"bns_section": "85/86", "title": "Husband or Relative of Husband Subjecting Woman to Cruelty", "chapter": "Offences Against Women"},
    "354": {"bns_section": "74", "title": "Assault or Criminal Force to Woman with Intent to Outrage Modesty", "chapter": "Offences Against Women"},
    "499": {"bns_section": "356", "title": "Defamation", "chapter": "Defamation"},
    "506": {"bns_section": "351", "title": "Criminal Intimidation", "chapter": "Criminal Intimidation & Insult"},
    "120B": {"bns_section": "61", "title": "Criminal Conspiracy", "chapter": "Abetment & Conspiracy"}
}

class IPCtoBNSMapper:
    def __init__(self):
        pass

    def check_version(self, text: str) -> list[dict]:
        """
        Scans text for references to IPC sections and returns BNS 2023 mappings.
        Matches formats like "IPC 302", "IPC Section 420", "Section 420 IPC", "Section 302", or pure numbers like "302".
        """
        raw = text.strip()
        matched_secs = set()

        # Explicit IPC match
        pattern1 = r"(?:IPC|Indian Penal Code)\s*(?:Section|Sec\.?|u/s)?\s*(\d+[A-Z]?)"
        for m in re.findall(pattern1, raw, re.IGNORECASE):
            matched_secs.add(m.upper())

        # Section X IPC match
        pattern2 = r"(?:Section|Sec\.?|u/s)\s*(\d+[A-Z]?)\s*(?:of\s+)?(?:the\s+)?(?:IPC|Indian Penal Code)"
        for m in re.findall(pattern2, raw, re.IGNORECASE):
            matched_secs.add(m.upper())

        # If nothing matched yet, test if input is a known IPC section directly or "Section <num>"
        if not matched_secs:
            direct_clean = re.sub(r"^(?:Section|Sec\.?|u/s)\s*", "", raw, flags=re.IGNORECASE).strip().upper()
            if direct_clean in IPC_TO_BNS_MAP:
                matched_secs.add(direct_clean)
            else:
                # Check for any "Section <number>" in text
                pattern3 = r"(?:Section|Sec\.?|u/s)\s*(\d+[A-Z]?)"
                for m in re.findall(pattern3, raw, re.IGNORECASE):
                    m_upper = m.upper()
                    if m_upper in IPC_TO_BNS_MAP:
                        matched_secs.add(m_upper)

        results = []
        for ipc_sec in sorted(matched_secs):
            mapping = IPC_TO_BNS_MAP.get(ipc_sec)
            if mapping:
                results.append({
                    "ipc_section": f"IPC Section {ipc_sec}",
                    "bns_section": f"BNS Section {mapping['bns_section']}",
                    "title": mapping["title"],
                    "chapter": mapping["chapter"],
                    "status": "repealed_replaced",
                    "note": "The Indian Penal Code (IPC 1860) was repealed. Offences committed on or after July 1, 2024 are prosecuted under Bharatiya Nyaya Sanhita (BNS 2023)."
                })

        return results
