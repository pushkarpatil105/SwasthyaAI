"""Conservative single-line lab extraction. No inferred ranges or unit conversions."""
import re
import unicodedata
from decimal import Decimal

# module, name, recognised labels, supported units, plain language description
CBC = "Blood count"
SUGAR = "Blood sugar"
KIDNEY = "Kidney function"
TESTS = [
    (CBC, "Haemoglobin", r"ha?emoglobin|hgb|hb", r"g/dl|g/l",
     "Protein in red cells that carries oxygen. Ask about anaemia if the value is low."),
    (CBC, "White blood cells", r"wbc(?: count)?|white blood cells?|tlc|total leu[ck]ocyte count",
     r"(?:cells)?/(?:ul|mm3|cumm)|(?:x?10\^?3/ul|x?10\^?9/l|k/ul)", "Cells involved in your immune response."),
    (CBC, "Platelets", r"platelets?(?: count)?|plt",
     r"(?:cells)?/(?:ul|mm3|cumm)|(?:x?10\^?3/ul|x?10\^?9/l|k/ul)", "Blood components that help form clots."),
    (CBC, "Red blood cells", r"rbc(?: count)?|red blood cells?", r"million/(?:ul|cumm)|x?10\^?6/ul|x?10\^?12/l",
     "Cells that carry oxygen around the body."),
    (CBC, "Haematocrit", r"ha?ematocrit|hct|pcv", "%", "The percentage of blood made up of red cells."),
    (SUGAR, "HbA1c", r"hb\s*a1c|a1c|glycated ha?emoglobin", "%", "Reflects average blood sugar over about three months."),
    (SUGAR, "Fasting glucose", r"fasting (?:plasma |blood )?(?:glucose|sugar)|fbs|fpg", r"mg/dl|mmol/l",
     "Blood sugar measured after fasting. Ask about screening for prediabetes or diabetes."),
    (SUGAR, "Glucose", r"(?:random |blood )?glucose|rbs", r"mg/dl|mmol/l", "Blood sugar at the time of the test."),
    (KIDNEY, "Creatinine", r"(?:serum |s\.? )?creatinine", r"mg/dl|umol/l", "A waste product used to estimate kidney filtration."),
    (KIDNEY, "eGFR", r"egfr", r"ml/min/1\.73m2", "An estimate of how efficiently your kidneys filter blood."),
]
NUMBER = r"(?:\d{1,3}(?:,\d{3}){1,2}|\d{1,7})(?:\.\d{1,4})?"
RANGE = rf"(?P<low>{NUMBER})\s*(?:-|to)\s*(?P<high>{NUMBER})"
GAP = r"[\s|:]*"
# A range may be missing. Reject comparisons, multiple intervals, and ambiguous rows.
PATTERNS = [
    (module, name, info, re.compile(
        rf"(?:{label}){GAP}(?P<value>{NUMBER}){GAP}(?:[HL]\b{GAP})?"
        rf"(?P<unit>{unit}){GAP}(?:[HL]\b{GAP})?(?:\(?{RANGE}\)?)?", re.I))
    for module, name, label, unit, info in TESTS
]


def parse_row(line):
    if len(line) > 240:
        return
    line = unicodedata.normalize("NFKC", line).strip().replace("μ", "u").replace("×", "x")
    line = re.sub("[–—−]", "-", line)
    line = re.sub(r"\s+", " ", line)
    line = re.sub(r"\s*/\s*", "/", line)
    line = re.sub(r"\bx\s+10", "x10", line, flags=re.I)
    for module, name, description, pattern in PATTERNS:
        match = pattern.fullmatch(line)
        if not match:
            continue
        value, low, high = (Decimal(x.replace(",", "")) if x else None
                            for x in match.group("value", "low", "high"))
        flag = "No range"
        if low is not None:
            if high <= low:
                return
            flag = "Below" if value < low else "Above" if value > high else "Within"
        return dict(module=module, name=name, description=description, value=str(value),
                    unit=match["unit"], reference=f"{low}–{high}" if low is not None else None,
                    flag=flag, line=line)


def extract(pages):
    rows = []
    for page, (text, method) in enumerate(pages, 1):
        for line in text.splitlines():
            if row := parse_row(line):
                rows.append({**row, "page": page, "method": method})
                if len(rows) >= 100:
                    return rows
    return rows
