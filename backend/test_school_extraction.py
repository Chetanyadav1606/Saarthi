import re

def _extract_institution_name(text: str, is_hsc: bool = False) -> str:
    # Try labeled patterns first
    labeled_patterns = [
        r"(?:last school attended|school attended|name of school|school name|name of the school|studied at|name of institution|institution attended|name of college|college name|last college attended|college attended)\s*[:\-\s]+([A-Za-z0-9][A-Za-z0-9\s'.\-]{4,80})",
    ]
    for pat in labeled_patterns:
        m = re.search(pat, text, re.I)
        if m:
            val = m.group(1).strip()
            print("  Labeled pattern matched:", m.group(0))
            print("  Group 1:", val)
            if not any(w in val.lower() for w in ["leaving", "certificate", "examination", "board"]):
                return val.title()

    # Fallback to search list
    candidates = re.findall(
        r"\b([A-Za-z0-9][A-Za-z0-9\s.\-']{3,60}\s+(?:School|High\s*School|Academy|Vidyalaya|Jr\.?\s*College|Junior\s*College|College|Vidyalay|Institute))\b",
        text, re.I
    )
    print("  Candidates found:", candidates)
    
    valid_candidates = []
    for c in candidates:
        c_clean = c.strip()
        c_lower = c_clean.lower()
        if any(w in c_lower for w in ["board", "leaving", "certificate", "examination", "secondary school certificate", "state board", "education society"]):
            continue
        valid_candidates.append(c_clean)
        
    print("  Valid candidates:", valid_candidates)
    if not valid_candidates:
        return None
        
    # Prioritize based on is_hsc
    if is_hsc:
        for c in valid_candidates:
            if any(w in c.lower() for w in ["college", "jr", "junior", "institute"]):
                return c.title()
    else:
        for c in valid_candidates:
            if any(w in c.lower() for w in ["school", "high", "vidyalaya", "academy"]):
                return c.title()
                
    return valid_candidates[0].title()

def main():
    for f in ["HSC_LC_raw.txt", "SSC_LC_raw.txt"]:
        path = os.path.join("./raw_ocr_dump", f)
        if not os.path.exists(path):
            continue
        with open(path, "r", encoding="utf-8") as file_f:
            text = file_f.read()
        print(f"File: {f}")
        is_hsc = "HSC" in f
        res = _extract_institution_name(text, is_hsc=is_hsc)
        print(f"Result: {res}")
        print("="*60)

import os
if __name__ == "__main__":
    main()
