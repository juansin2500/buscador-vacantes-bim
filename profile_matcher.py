"""Profile matcher, strict experience/location filters, and 0-100% affinity engine.

Tailored exclusively from the CV of Juan David Leguizamón Vásquez:
- Architect | BIM Modeler & Technical Production (Bogotá, Colombia)
- Education: B.Arch (Universidad Católica de Colombia), MSc International BIM Management
  (UB IL3 & ZIGURAT, in progress), Spec. International Project Management (Columbia, in progress)
- Tools: Autodesk Revit, AutoCAD, Rhino 3D, Grasshopper, Twinmotion, Adobe Creative Suite
  (Photoshop, Illustrator, InDesign), ISO 19650, Clash Detection, 3D Parametric Modeling
- Experience: Junior (~6 months Gobernación de Cundinamarca + Freelance drafting/permitting)
- Languages: Spanish (Native), English (B2)
"""

from __future__ import annotations

import re
from typing import Any

# ---- 1. Domain Relevance & Exclusions ----

NON_AEC_ARCHITECT_PATTERNS = [
    r"\b(?:software|cloud|solutions?|enterprise|data|security|systems?|network|ai|ml|"
    r"machine learning|devops|aws|azure|gcp|sap|salesforce|platform|infrastructure\s+cloud|"
    r"cybersecurity|backend|frontend|full[\s-]?stack|integration|application|it|tech|digital\s+solutions?|"
    r"analytics|database|microservices|kubernetes|blockchain|erp|crm|oracle|servicenow|workday|"
    r"snowflake|databricks|power\s*bi|tableau|hardware|chip|silicon|fpga|embedded|firmware)\s+architect\b",
    r"\barquitecto\s+(?:de\s+)?(?:software|nube|cloud|soluciones|datos|seguridad|sistemas|ti|it|empresarial|red(?:es)?|aplicaciones)\b",
    r"\b(?:solution|technical|principal\s+software|staff\s+software)\s+architect\b",
]

AEC_STRICT_PATTERNS = [
    r"\brevit\b", r"\bbim\b", r"\bautocad\b", r"\brhino(?:ceros)?(?:\s*3d)?\b",
    r"\bgrasshopper\b", r"\barchicad\b", r"\bnavisworks\b", r"\btwinmotion\b",
    r"\blumion\b", r"\bsketch\s*up\b", r"\benscape\b", r"\biso\s*19650\b",
    r"\bbim\s*360\b", r"\bcivil\s*3d\b", r"\btekla\b", r"\ballplan\b",
    r"\bvectorworks\b", r"\bmicrostation\b", r"\barchitectural\b",
    r"\barquitect[oa]\b", r"\barquitectura\b", r"\barquitect[oó]nic[oa]\b",
    r"\bmodelador(?:a)?\s+(?:bim|3d)\b", r"\bcoordinador(?:a)?\s+bim\b",
    r"\bdibujante\s+arquitect[oó]nic[oa]\b", r"\bplanos\s+arquitect[oó]nicos\b",
    r"\bcad\s+(?:drafter|technician)\b", r"\bconstruction\s+documentation\b",
    r"\bbuilding\s+design\b", r"\briba\b", r"\bpart\s*[12]\s+architectural\b",
    r"\binterior\s+architect\b", r"\bclash\s+detection\b", r"\bcuradur[ií]a\b",
    r"\barchitekt(?:in)?\b", r"\bhochbau\b", r"\bbauzeichner\b",
    r"\bjunior\s+architect\b", r"\bproject\s+architect\b",
]

# ---- 2. Strict Experience & Seniority Filter (<= 3 years, no Senior/Director) ----

SENIOR_TITLE_PATTERNS = [
    r"\bsenior\b",
    r"\bsr\.?\b",
    r"\bdirector\b",
    r"\bdirectora\b",
    r"\bprincipal\b",
    r"\bpartner\b",
    r"\bhead\s+of\b",
    r"\bchief\b",
    r"\bvice\s+president\b",
    r"\bvp\b",
    r"\bgerente\b",
    r"\bjefe\b",
    r"\bproject\s+director\b",
    r"\bassociate\s+director\b",
    r"\bdesign\s+director\b",
    r"\bbim\s+manager\b",
    r"\bgerente\s+bim\b",
    r"\blead\s+architect\b",
    r"\barquitecto\s+l[ií]der\b",
    r"\bstaff\s+architect\b",
    r"\bmanaging\s+architect\b",
    r"\bprofessor\b",
    r"\bprofesor\b",
    r"\bdean\b",
    r"\bfaculty\b",
    r"\bowner'?s?\s+representative\b",
    r"\bprojektleiter\b",
    r"\bplanungsleiter\b",
    r"\bbauleiter\b",
    r"\bgeschäftsführer\b",
]

EXPERIENCE_PATTERNS = [
    # e.g., "5+ years of experience", "4-6 years experience", "5 to 8 yrs"
    re.compile(
        r"(?:minimum|min\.?|at\s+least|over|more\s+than|m[ií]nimo|al\s+menos|m[aá]s\s+de)?\s*"
        r"(\d{1,2})\s*(?:\+|plus)?\s*(?:(?:-|–|to|a)\s*(\d{1,2})\s*)?"
        r"(?:years?|yrs?|a[ñn]os?)\s*(?:of\s+)?(?:relevant\s+|professional\s+|post[- ]?grad(?:uate)?\s+|"
        r"work\s+|industry\s+|architectural\s+|bim\s+|revit\s+|proven\s+|hands[- ]?on\s+|"
        r"practical\s+|direct\s+|design\s+|project\s+)?"
        r"(?:experience|exp\.?|experiencia|in\s+architecture|in\s+bim|with\s+revit|working)",
        re.IGNORECASE,
    ),
    # e.g., "experience: 5+ years", "experiencia mínima de 4 años"
    re.compile(
        r"(?:experience|experiencia)\s*(?:m[ií]nima|minimum|required|requerida|de|of|:)?\s*"
        r"(?:at\s+least|al\s+menos|m[ií]nimo|de|of)?\s*(\d{1,2})\s*(?:\+|(?:-|–|to|a)\s*\d{1,2})?\s*"
        r"(?:years?|yrs?|a[ñn]os?)",
        re.IGNORECASE,
    ),
]

# ---- 3. Location & Modality Classification ----

REMOTE_KEYWORDS = [
    "remote", "remoto", "teletrabajo", "work from home", "wfh", "anywhere",
    "worldwide", "global", "100% remote", "fully remote", "home office",
    "trabajo remoto", "en remoto", "desde casa",
]

HYBRID_KEYWORDS = [
    "hybrid", "híbrido", "hibrido", "semipresencial", "semi-presencial",
    "flexible working", "mixto",
]

COLOMBIA_LOCATIONS = [
    "colombia", "bogotá", "bogota", "medellín", "medellin", "cali",
    "barranquilla", "cartagena", "bucaramanga", "cundinamarca", "pereira",
    "manizales", "chia", "chía", "envigado", "soacha",
]

LATAM_LOCATIONS = [
    "latam", "latin america", "américa latina", "america latina", "south america",
    "sudamérica", "sudamerica", "hispanohablante", "americas",
]

EUROPE_LOCATIONS = [
    "europe", "europa", "eu", "emea", "eea",
    "spain", "españa", "espana", "madrid", "barcelona", "valencia", "sevilla", "bilbao", "málaga", "malaga",
    "united kingdom", "uk", "england", "london", "manchester", "birmingham", "bristol", "edinburgh",
    "glasgow", "leeds", "nottingham", "cambridge", "oxford", "yorkshire", "surrey", "kent", "scotland", "wales",
    "germany", "deutschland", "berlin", "munich", "münchen", "hamburg", "frankfurt", "stuttgart", "cologne", "köln", "düsseldorf",
    "france", "paris", "lyon", "marseille", "toulouse", "bordeaux",
    "netherlands", "amsterdam", "rotterdam", "utrecht", "eindhoven", "delft", "the hague",
    "switzerland", "schweiz", "zurich", "zürich", "geneva", "basel", "bern", "lausanne",
    "italy", "italia", "milan", "milano", "rome", "roma", "turin", "florence", "venice",
    "portugal", "lisbon", "lisboa", "porto",
    "ireland", "dublin", "cork",
    "belgium", "brussels", "antwerp", "ghent",
    "austria", "vienna", "wien", "graz",
    "sweden", "stockholm", "gothenburg", "malmö",
    "denmark", "copenhagen", "aarhus",
    "norway", "oslo", "bergen",
    "finland", "helsinki",
    "poland", "warsaw", "krakow", "wroclaw",
    "czech", "prague", "praha",
    "luxembourg", "greece", "athens", "hungary", "budapest", "romania", "bucharest", "croatia",
]

US_ONLY_REMOTE_PATTERNS = [
    r"\bus\s+only\b", r"\bu\.s\.\s+only\b", r"\bunited\s+states\s+only\b",
    r"\bmust\s+(?:be\s+located|reside|live)\s+in\s+the\s+(?:us|u\.s\.|united\s+states)\b",
    r"\bus\s+citizens?\s+only\b", r"\bauthorized\s+to\s+work\s+in\s+the\s+(?:us|united\s+states)\b",
]

# ---- 4. Tools & Skills Catalogue (mapped to CV) ----

TOOLS_CATALOG: list[tuple[str, str, int]] = [
    # (Display Name, regex pattern, affinity weight)
    ("Revit", r"\brevit\b", 15),
    ("BIM", r"\bbim\b|\biso\s*19650\b|\bbim\s*360\b|\bautodesk\s+construction\s+cloud\b", 10),
    ("AutoCAD", r"\bautocad\b|\bauto\s*cad\b", 8),
    ("Rhino", r"\brhino(?:ceros)?(?:\s*3d)?\b", 9),
    ("Grasshopper", r"\bgrasshopper\b", 9),
    ("Twinmotion", r"\btwinmotion\b", 5),
    ("Adobe Suite", r"\bphotoshop\b|\billustrator\b|\bindesign\b|\badobe\s+creative\b", 4),
    ("Navisworks", r"\bnavisworks\b|\bclash\s+detection\b", 4),
    ("Dynamo", r"\bdynamo\b", 3),
    ("BIM 360 / ACC", r"\bbim\s*360\b|\bautodesk\s+construction\s+cloud\b|\bacc\b", 3),
    ("ArchiCAD", r"\barchicad\b", 2),
    ("SketchUp", r"\bsketch\s*up\b", 2),
    ("Enscape / Lumion", r"\benscape\b|\blumion\b|\bv-?ray\b", 2),
    ("Civil 3D", r"\bcivil\s*3d\b", 2),
    ("3D Modeling", r"\b3d\s+model(?:ing|ling)\b|\bmodelado\s+3d\b|\bparametric\b|\bparam[eé]tric", 4),
]

TARGET_ROLES: list[tuple[str, int]] = [
    (r"\bbim\s+model(?:er|ler)\b|\bmodelador(?:a)?\s+bim\b", 26),
    (r"\bbim\s+coordinator\b|\bcoordinador(?:a)?\s+bim\b", 26),
    (r"\brevit\s+architect\b|\barquitecto(?:a)?\s+revit\b|\brevit\s+(?:technician|drafter|modeler|specialist)\b", 26),
    (r"\bjunior\s+architect\b|\barquitecto(?:a)?\s+junior\b|\barquitecto(?:a)?\s+jr\b", 26),
    (r"\barchitectural\s+designer\b|\bdise[ñn]ador(?:a)?\s+arquitect[oó]nic[oa]\b", 24),
    (r"\bbim\s+(?:technician|specialist|architect|engineer|drafter)\b|\bt[eé]cnico\s+bim\b", 22),
    (r"\bpart\s*2\s+architectural\s+assistant\b|\barchitectural\s+assistant\b|\basistente\s+de\s+arquitectura\b", 22),
    (r"\barchitectural\s+(?:drafter|technician|technologist)\b|\bdibujante\s+arquitect[oó]nic[oa]\b", 20),
    (r"\bcomputational\s+designer\b|\bparametric\s+designer\b|\b3d\s+model(?:er|ler)\b|\bmodelador\s+3d\b", 20),
    (r"\b(?:project\s+)?architect\b|\barquitecto(?:a)?\b", 15),
    (r"\bcad\s+(?:drafter|technician|designer)\b|\bdibujante\s+cad\b", 14),
]

JUNIOR_BONUS_PATTERNS = [
    r"\bjunior\b", r"\bjr\.?\b", r"\bentry[\s-]?level\b", r"\bgraduate\b",
    r"\btrainee\b", r"\bpart\s*1\b", r"\bpart\s*2\b", r"\b0[-–]2\s*(?:years|yrs|años)\b",
    r"\b1[-–]3\s*(?:years|yrs|años)\b", r"\b1[-–]2\s*(?:years|yrs|años)\b",
    r"\bsin\s+experiencia\b", r"\breci[eé]n\s+egresado\b",
]

DOMAIN_BONUS_KEYWORDS = [
    ("ISO 19650", r"\biso\s*19650\b", 4),
    ("Documentación técnica", r"\bconstruction\s+documentation\b|\btechnical\s+drawings?\b|\bdocumentaci[oó]n\s+t[eé]cnica\b|\bplanos\b|\bblueprints?\b", 4),
    ("Coordinación multidisciplinar", r"\bmultidisciplinar\w*\b|\bclash\s+detection\b|\bdetec\w+\s+de\s+colisiones\b|\bmep\b|\bcoordination\b|\bcoordinaci[oó]n\b", 4),
    ("Infraestructura / Obra pública", r"\binfrastructure\b|\binfraestructura\b|\bcivil\b|\bpublic\s+sector\b", 3),
    ("Fit-out / Comercial", r"\bfit[\s-]?out\b|\bcommercial\b|\bretail\b|\brestaurant\b|\bremodeled?\b|\bremodelaci[oó]n\b", 3),
    ("Permisos / Normativa", r"\bpermitting\b|\bregulatory\s+compliance\b|\bnormativa\b|\bcuradur[ií]a\b|\bdocument\s+control\b", 3),
]

SPANISH_MARKERS = [
    "arquitecto", "arquitectura", "modelador", "coordinador", "vacante", "empresa",
    "experiencia", "requisitos", "funciones", "planos", "construcción", "diseño",
    "remoto", "presencial", "híbrido", "ubicación", "salario", "postular", "año", "años",
    "conocimiento", "manejo de", "buscamos", "oportunidad",
]


def is_aec_relevant(title: str, description: str, source: str) -> bool:
    """Ensure job is genuinely in Architecture / BIM / AEC and NOT Software/Cloud Architect."""
    t_low = (title or "").lower()
    full = f"{title}\n{description}"

    # Always reject software/cloud/IT architect titles
    for pat in NON_AEC_ARCHITECT_PATTERNS:
        if re.search(pat, t_low, re.IGNORECASE):
            return False

    # Reject obvious IT/software/sales roles on general boards
    if re.search(
        r"\b(?:software\s+engineer|full[\s-]?stack|frontend|backend|devops|machine\s+learning|"
        r"data\s+scientist|account\s+executive|sales\s+manager|talent\s+acquisition|recruiter|"
        r"product\s+manager|solutions\s+engineer|forward\s+deployed|security\s+analyst|"
        r"mobile\s+engineer|sre|qa\s+engineer|customer\s+success)\b",
        t_low,
        re.IGNORECASE,
    ):
        return False

    # Architecture-native boards are already AEC domain
    if source in {"Archinect", "RIBA Jobs", "World-Architects"}:
        return True

    # Require strict word-boundary AEC/BIM match
    return any(re.search(pat, full, re.IGNORECASE) for pat in AEC_STRICT_PATTERNS)


def check_experience_exclusion(title: str, description: str) -> tuple[bool, str]:
    """Return (True, reason) if job exceeds 3 years experience or is Senior/Director level."""
    t = title or ""
    for pat in SENIOR_TITLE_PATTERNS:
        if re.search(pat, t, re.IGNORECASE):
            return True, f"Nivel Senior/Director en título ({pat})"

    full = f"{title}\n{description}"
    for rx in EXPERIENCE_PATTERNS:
        for m in rx.finditer(full):
            try:
                min_yrs = int(m.group(1))
            except (ValueError, IndexError):
                continue
            # Ignore unrealistic numbers like "2024 years" or "100 years" (company history)
            if 4 <= min_yrs <= 25:
                # Check nearby text isn't about company history ("50 years of experience as a firm")
                start = max(0, m.start() - 45)
                ctx = full[start : m.end() + 20].lower()
                if any(
                    w in ctx
                    for w in ["our firm", "our studio", "founded", "established", "heritage", "we have over", "for over", "legacy"]
                ):
                    continue
                return True, f"Exige {min_yrs}+ años de experiencia (>3)"

    return False, ""


def classify_modality_and_region(title: str, location: str, description: str) -> tuple[str, str, bool]:
    """Return (modality, region, is_location_accepted)."""
    loc_low = (location or "").lower()
    title_low = (title or "").lower()
    desc_low = (description or "").lower()
    combined = f"{title_low} {loc_low} {desc_low[:1200]}"

    # Determine modality
    if any(k in loc_low or k in title_low for k in REMOTE_KEYWORDS) or re.search(
        r"\b(?:100%\s*remote|fully\s+remote|remote\s+(?:position|role|work|worldwide|latam|europe)|trabajo\s+remoto|teletrabajo)\b",
        desc_low[:1500],
    ):
        modality = "Remoto"
    elif any(k in loc_low or k in title_low for k in HYBRID_KEYWORDS) or re.search(
        r"\b(?:hybrid\s+(?:work|working|model|role)|modalidad\s+h[ií]brida|esquema\s+h[ií]brido)\b",
        desc_low[:1500],
    ):
        modality = "Híbrido"
    else:
        modality = "Presencial"

    # Determine region
    if any(re.search(rf"\b{re.escape(k)}\b", loc_low) for k in COLOMBIA_LOCATIONS) or "colombia" in combined:
        region = "Colombia"
    elif any(re.search(rf"\b{re.escape(k)}\b", loc_low) for k in EUROPE_LOCATIONS):
        region = "Europa"
    elif any(re.search(rf"\b{re.escape(k)}\b", loc_low) for k in LATAM_LOCATIONS):
        region = "LATAM"
    elif any(k in loc_low for k in ["worldwide", "anywhere", "global", "remote", "remoto"]):
        region = "Worldwide"
    elif any(re.search(rf"\b{re.escape(k)}\b", desc_low[:600]) for k in EUROPE_LOCATIONS):
        region = "Europa"
    else:
        region = "Otro"

    # Check acceptance criteria:
    # Remote (Worldwide / LATAM / Europa / Colombia) OR Hybrid/Onsite in Colombia or Europe
    if modality == "Remoto":
        # Reject explicitly US-only remote jobs
        if any(re.search(p, combined, re.IGNORECASE) for p in US_ONLY_REMOTE_PATTERNS):
            return modality, region, False
        if region in {"Worldwide", "LATAM", "Europa", "Colombia"}:
            return modality, region, True
        # If remote without US-only restriction and location just says "Remote"
        if "remote" in loc_low or "remoto" in loc_low or loc_low.strip() == "":
            return modality, "Worldwide", True
        return modality, region, False

    # Hybrid or Onsite: must be Colombia or Europe
    if region in {"Colombia", "Europa"}:
        return modality, region, True

    return modality, region, False


def detect_language(title: str, description: str) -> str:
    text = f"{title} {description[:1000]}".lower()
    es_hits = sum(1 for w in SPANISH_MARKERS if re.search(rf"\b{re.escape(w)}\b", text))
    # Detect German/French dominant posts
    de_hits = sum(
        1
        for w in ["architekt", "bauzeichner", "hochbau", "vollzeit", "unbefristet", "stelle", "bewerbung", "m/w/d", "kenntnisse"]
        if w in text
    )
    if es_hits >= 3:
        return "Español"
    if de_hits >= 3 and es_hits == 0:
        return "Alemán / Otro"
    return "Inglés"


def evaluate_job(raw_job: dict[str, Any]) -> tuple[dict[str, Any] | None, str]:
    """Filter and score a raw scraped job.

    Returns (processed_job, '') if accepted, or (None, discard_reason) if rejected.
    """
    title = (raw_job.get("title") or "").strip()
    company = (raw_job.get("company") or "Empresa Confidencial").strip()
    location = (raw_job.get("location") or "").strip()
    description = (raw_job.get("description") or "").strip()
    source = (raw_job.get("source") or "Web").strip()

    if not title or not raw_job.get("url"):
        return None, "Sin título o URL"

    # 1. Domain relevance gate
    if not is_aec_relevant(title, description, source):
        return None, "Fuera del sector Arquitectura/BIM"

    # 2. Strict experience & seniority gate
    excluded, exp_reason = check_experience_exclusion(title, description)
    if excluded:
        return None, exp_reason

    # 3. Modality & Location gate
    modality, region, loc_ok = classify_modality_and_region(title, location, description)
    if not loc_ok:
        return None, f"Ubicación fuera de criterio ({location} / {modality})"

    # 4. Language detection
    language = detect_language(title, description)

    # 5. Affinity scoring (0 - 100%)
    full_text = f"{title}\n{description}"
    title_low = title.lower()
    notes: list[str] = []

    # A. Role match (max 30)
    role_score = 0
    for pat, pts in TARGET_ROLES:
        if re.search(pat, title_low, re.IGNORECASE):
            role_score = max(role_score, pts)
    if role_score == 0 and re.search(r"\bbim\b|\brevit\b|\barchitect\w*\b|\barquitect\w*\b", full_text, re.IGNORECASE):
        role_score = 12
    if any(re.search(p, full_text, re.IGNORECASE) for p in JUNIOR_BONUS_PATTERNS):
        role_score = min(30, role_score + 4)
        notes.append("Nivel Junior/0-3 años")

    # B. Tools match (max 40)
    matched_tools: list[str] = []
    tools_score = 0
    for tool_name, pat, pts in TOOLS_CATALOG:
        if re.search(pat, full_text, re.IGNORECASE):
            matched_tools.append(tool_name)
            tools_score += pts
    tools_score = min(40, tools_score)
    if matched_tools:
        notes.append("Herramientas: " + ", ".join(matched_tools[:5]))

    # C. Domain & CV alignment (max 15)
    domain_score = 0
    matched_domains: list[str] = []
    for label, pat, pts in DOMAIN_BONUS_KEYWORDS:
        if re.search(pat, full_text, re.IGNORECASE):
            domain_score += pts
            matched_domains.append(label)
    domain_score = min(15, domain_score)
    if matched_domains:
        notes.append("Afín: " + ", ".join(matched_domains[:3]))

    # D. Modality, Region & Language (max 15)
    fit_score = 0
    if modality == "Remoto":
        fit_score += 10
        notes.append(f"Remoto ({region})")
    elif region == "Colombia":
        fit_score += 10
        notes.append("En Colombia")
    elif region == "Europa":
        fit_score += 8
        notes.append("En Europa")

    if language in {"Español", "Inglés"}:
        fit_score += 5
    else:
        fit_score += 1

    affinity = max(5, min(100, role_score + tools_score + domain_score + fit_score))

    processed = {
        "title": title,
        "company": company,
        "location": location or region,
        "region": region,
        "modality": modality,
        "language": language,
        "source": source,
        "url": raw_job["url"],
        "published_date": raw_job.get("published_date") or "",
        "salary": raw_job.get("salary") or "",
        "description": description[:6000],
        "tools": ", ".join(matched_tools),
        "affinity": affinity,
        "affinity_notes": " • ".join(notes),
    }
    return processed, ""
