"""Headless background job scraper for Architecture & BIM roles.

Queries public job boards and open JSON APIs silently (no visible browser windows),
evaluates each offer against Juan David's CV profile, filters strictly by experience
(<= 3 years, no Senior/Director) and location (Remote Worldwide/LATAM/Europe or
Hybrid/Onsite in Colombia/Europe), and stores deduplicated results in SQLite.
"""

from __future__ import annotations

import html
import logging
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable
from urllib.parse import quote_plus, urljoin

import requests
from bs4 import BeautifulSoup

import database as db
from profile_matcher import evaluate_job

BASE_DIR = Path(__file__).resolve().parent
LOG_DIR = BASE_DIR / "logs"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/126.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9,es-CO;q=0.8,es;q=0.7",
}

ProgressCallback = Callable[[str, str, int, int], None]


def _setup_logger() -> logging.Logger:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("bim_scraper")
    if not logger.handlers:
        logger.setLevel(logging.INFO)
        fh = logging.FileHandler(LOG_DIR / "scraper.log", encoding="utf-8")
        fh.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
        logger.addHandler(fh)
        sh = logging.StreamHandler()
        sh.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
        logger.addHandler(sh)
    return logger


logger = _setup_logger()


def _clean_html(raw_html: str) -> str:
    if not raw_html:
        return ""
    soup = BeautifulSoup(raw_html, "lxml")
    text = soup.get_text(" ", strip=True)
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def _today_str() -> str:
    return datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d")


def _parse_date_fallback(date_str: str | None) -> str:
    if not date_str:
        return _today_str()
    s = str(date_str).strip()
    m = re.search(r"(\d{4}-\d{2}-\d{2})", s)
    if m:
        return m.group(1)
    # Try epoch timestamp
    if s.isdigit() and len(s) >= 9:
        try:
            return datetime.fromtimestamp(int(s[:10]), tz=timezone.utc).strftime("%Y-%m-%d")
        except Exception:
            pass
    # Try formats like "Sat, Dec 5 '26" or "4. December"
    for fmt in ("%a, %b %d '%y", "%d %b %Y", "%b %d, %Y", "%d/%m/%Y"):
        try:
            return datetime.strptime(s, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return _today_str()


def _safe_get(session: requests.Session, url: str, timeout: int = 15, retries: int = 2) -> requests.Response | None:
    for attempt in range(retries + 1):
        try:
            resp = session.get(url, headers=HEADERS, timeout=timeout)
            if resp.status_code == 200:
                return resp
            if resp.status_code == 429 and attempt < retries:
                time.sleep(2.5 * (attempt + 1))
                continue
            return None
        except requests.RequestException:
            if attempt < retries:
                time.sleep(1.2)
    return None


# ---------------------------------------------------------------------------
# Portal 1: LinkedIn Public Guest Jobs Search (Colombia, Europe, Remote)
# ---------------------------------------------------------------------------
def scrape_linkedin_guest(session: requests.Session) -> list[dict[str, Any]]:
    queries = [
        ("Modelador BIM", "Colombia", ""),
        ("Coordinador BIM", "Colombia", ""),
        ("Arquitecto Revit", "Colombia", ""),
        ("Arquitecto Junior", "Colombia", ""),
        ("BIM Modeler", "Europe", ""),
        ("BIM Coordinator", "Spain", ""),
        ("Junior Architect", "Spain", ""),
        ("BIM Modeler", "Worldwide", "&f_WT=2"),
        ("Revit Architect", "Worldwide", "&f_WT=2"),
        ("Architectural Designer", "Worldwide", "&f_WT=2"),
    ]
    results: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    for kw, loc, extra in queries:
        url = (
            "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search"
            f"?keywords={quote_plus(kw)}&location={quote_plus(loc)}{extra}&f_TPR=r2592000&start=0"
        )
        resp = _safe_get(session, url, timeout=14, retries=1)
        if not resp:
            time.sleep(1.8)
            continue

        soup = BeautifulSoup(resp.text, "lxml")
        cards = soup.select("li")
        fetched_details = 0

        for card in cards[:12]:
            title_el = card.select_one("h3.base-search-card__title")
            comp_el = card.select_one("h4.base-search-card__subtitle")
            loc_el = card.select_one("span.job-search-card__location")
            link_el = card.select_one("a.base-card__full-link")
            time_el = card.select_one("time")
            urn_el = card.select_one("div[data-entity-urn]")

            if not title_el or not link_el:
                continue

            job_id = ""
            if urn_el and urn_el.get("data-entity-urn"):
                job_id = urn_el["data-entity-urn"].split(":")[-1]
            if job_id and job_id in seen_ids:
                continue
            if job_id:
                seen_ids.add(job_id)

            title = title_el.get_text(strip=True)
            company = comp_el.get_text(strip=True) if comp_el else "Empresa en LinkedIn"
            location = loc_el.get_text(strip=True) if loc_el else loc
            if "&f_WT=2" in extra and "remote" not in location.lower():
                location = f"{location} (Remote)"
            href = (link_el.get("href") or "").split("?")[0]
            pub_date = _parse_date_fallback(time_el.get("datetime") if time_el else None)

            # Fetch detail description for first 4 cards per query to avoid 429
            description = ""
            if job_id and fetched_details < 4:
                time.sleep(1.0)
                det_url = f"https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/{job_id}"
                det_resp = _safe_get(session, det_url, timeout=12, retries=0)
                if det_resp:
                    dsoup = BeautifulSoup(det_resp.text, "lxml")
                    d_el = dsoup.select_one(".show-more-less-html__markup")
                    if d_el:
                        description = _clean_html(str(d_el))
                        fetched_details += 1

            results.append(
                {
                    "title": title,
                    "company": company,
                    "location": location,
                    "source": "LinkedIn",
                    "url": href,
                    "published_date": pub_date,
                    "salary": "",
                    "description": description or f"{title} - {company} ({location}). Búsqueda: {kw}.",
                }
            )
        time.sleep(1.8)

    logger.info("LinkedIn Guest: %d vacantes recopiladas", len(results))
    return results


# ---------------------------------------------------------------------------
# Portal 2: RIBA Jobs (UK / Europe / Remote Architecture & BIM)
# ---------------------------------------------------------------------------
def scrape_riba_jobs(session: requests.Session) -> list[dict[str, Any]]:
    urls = [
        "https://jobs.architecture.com/jobs/",
        "https://jobs.architecture.com/searchjobs/?Keywords=BIM",
        "https://jobs.architecture.com/searchjobs/?Keywords=Revit",
        "https://jobs.architecture.com/searchjobs/?Keywords=Junior+Architect",
        "https://jobs.architecture.com/searchjobs/?Keywords=Architectural+Designer",
    ]
    results: list[dict[str, Any]] = []
    seen_urls: set[str] = set()

    for url in urls:
        resp = _safe_get(session, url, timeout=15)
        if not resp:
            continue
        soup = BeautifulSoup(resp.text, "lxml")
        for card in soup.select("li.lister__item"):
            link_el = card.select_one("h3.lister__header a")
            if not link_el:
                continue
            href = urljoin("https://jobs.architecture.com", (link_el.get("href") or "").strip())
            if href in seen_urls:
                continue
            seen_urls.add(href)

            title = link_el.get_text(" ", strip=True)
            meta_items = [m.get_text(" ", strip=True) for m in card.select("li.lister__meta-item")]
            location = meta_items[0] if len(meta_items) > 0 else "United Kingdom"
            salary = meta_items[1] if len(meta_items) > 1 else ""
            company = meta_items[2] if len(meta_items) > 2 else "RIBA Practice"
            desc_el = card.select_one("p.lister__description")
            description = desc_el.get_text(" ", strip=True) if desc_el else ""

            # Enrich location with UK/Europe hint when RIBA lists county/city only
            if location and not any(w in location.lower() for w in ["uk", "united kingdom", "hong kong", "dubai", "usa", "remote"]):
                location = f"{location}, UK"

            results.append(
                {
                    "title": title,
                    "company": company,
                    "location": location,
                    "source": "RIBA Jobs",
                    "url": href,
                    "published_date": _today_str(),
                    "salary": salary,
                    "description": description,
                }
            )
        time.sleep(0.8)

    logger.info("RIBA Jobs: %d vacantes recopiladas", len(results))
    return results


# ---------------------------------------------------------------------------
# Portal 3: World-Architects Jobs (Europe Architecture & BIM)
# ---------------------------------------------------------------------------
def scrape_world_architects(session: requests.Session) -> list[dict[str, Any]]:
    urls = [
        "https://www.world-architects.com/en/jobs",
        "https://www.world-architects.com/en/jobs?q=BIM",
        "https://www.world-architects.com/en/jobs?q=Revit",
        "https://www.world-architects.com/en/jobs?q=Junior",
    ]
    results: list[dict[str, Any]] = []
    seen_urls: set[str] = set()

    for url in urls:
        resp = _safe_get(session, url, timeout=15)
        if not resp:
            continue
        soup = BeautifulSoup(resp.text, "lxml")
        for a in soup.select("a[href*='/jobs/']"):
            href_raw = (a.get("href") or "").strip()
            if not href_raw or href_raw.rstrip("/").endswith("/jobs") or "job-alert" in href_raw:
                continue
            href = urljoin("https://www.world-architects.com", href_raw)
            if href in seen_urls:
                continue
            parent = a.find_parent("article") or a.find_parent("li") or a.find_parent("div")
            if not parent:
                continue
            parts = [s.strip() for s in parent.stripped_strings if s.strip() and s.strip() != "View Top Job"]
            if len(parts) < 2:
                continue
            seen_urls.add(href)
            title = parts[0]
            company = parts[1] if len(parts) > 1 else "Architecture Studio"
            location = parts[2] if len(parts) > 2 else "Europe"

            results.append(
                {
                    "title": title,
                    "company": company,
                    "location": location,
                    "source": "World-Architects",
                    "url": href,
                    "published_date": _today_str(),
                    "salary": "",
                    "description": f"{title} at {company} in {location}.",
                }
            )
        time.sleep(0.8)

    logger.info("World-Architects: %d vacantes recopiladas", len(results))
    return results


# ---------------------------------------------------------------------------
# Portal 4: Archinect Jobs (International / Remote / Europe Architecture)
# ---------------------------------------------------------------------------
def scrape_archinect(session: requests.Session) -> list[dict[str, Any]]:
    urls = [
        "https://archinect.com/jobs",
        "https://archinect.com/jobs?page=2",
        "https://archinect.com/jobs?page=3",
    ]
    results: list[dict[str, Any]] = []
    seen_urls: set[str] = set()

    for url in urls:
        resp = _safe_get(session, url, timeout=15)
        if not resp:
            continue
        soup = BeautifulSoup(resp.text, "lxml")
        for a in soup.select("a[href*='/jobs/entry/']"):
            href = urljoin("https://archinect.com", (a.get("href") or "").strip())
            if href in seen_urls:
                continue
            seen_urls.add(href)

            parent = a.find_parent("li") or a.find_parent("div")
            parts = [re.sub(r"\s+", " ", s).strip() for s in parent.stripped_strings] if parent else []
            parts = [p for p in parts if p]
            # Typical structure: [Location, Date, Title, Company, Salary]
            location = parts[0] if len(parts) >= 4 else "International"
            date_str = parts[1] if len(parts) >= 4 else ""
            title = parts[2] if len(parts) >= 4 else a.get_text(" ", strip=True)
            company = parts[3] if len(parts) >= 4 else "Architecture Firm"
            salary = parts[4] if len(parts) >= 5 else ""

            results.append(
                {
                    "title": title,
                    "company": company,
                    "location": location,
                    "source": "Archinect",
                    "url": href,
                    "published_date": _parse_date_fallback(date_str),
                    "salary": salary,
                    "description": f"{title} at {company} ({location}). {salary}",
                }
            )
        time.sleep(0.8)

    logger.info("Archinect: %d vacantes recopiladas", len(results))
    return results


# ---------------------------------------------------------------------------
# Portal 5: Arbeitnow Public API (Europe & Remote Europe)
# ---------------------------------------------------------------------------
def scrape_arbeitnow(session: requests.Session) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for page in (1, 2, 3):
        resp = _safe_get(session, f"https://www.arbeitnow.com/api/job-board-api?page={page}", timeout=15)
        if not resp:
            break
        try:
            data = resp.json().get("data", [])
        except ValueError:
            break
        for item in data:
            title = item.get("title", "")
            desc = _clean_html(item.get("description", ""))
            loc = item.get("location", "Europe")
            if item.get("remote"):
                loc = f"{loc} (Remote)" if loc else "Remote Europe"
            results.append(
                {
                    "title": title,
                    "company": item.get("company_name", "European Company"),
                    "location": loc,
                    "source": "Arbeitnow",
                    "url": item.get("url", ""),
                    "published_date": _parse_date_fallback(str(item.get("created_at", ""))),
                    "salary": "",
                    "description": desc,
                }
            )
        time.sleep(0.5)

    logger.info("Arbeitnow: %d vacantes escaneadas", len(results))
    return results


# ---------------------------------------------------------------------------
# Portal 6: RemoteOK Public API (Worldwide Remote)
# ---------------------------------------------------------------------------
def scrape_remoteok(session: requests.Session) -> list[dict[str, Any]]:
    resp = _safe_get(session, "https://remoteok.com/api", timeout=15)
    if not resp:
        return []
    results: list[dict[str, Any]] = []
    try:
        items = resp.json()
    except ValueError:
        return []
    for item in items:
        if not isinstance(item, dict) or not item.get("position"):
            continue
        loc = item.get("location") or "Worldwide Remote"
        if "remote" not in loc.lower():
            loc = f"{loc} (Remote)"
        sal_min = item.get("salary_min")
        sal_max = item.get("salary_max")
        salary = f"${sal_min:,} - ${sal_max:,}" if sal_min and sal_max else ""
        results.append(
            {
                "title": item.get("position", ""),
                "company": item.get("company", "Remote Company"),
                "location": loc,
                "source": "RemoteOK",
                "url": item.get("url") or item.get("apply_url") or "",
                "published_date": _parse_date_fallback(item.get("date")),
                "salary": salary,
                "description": _clean_html(item.get("description", "")),
            }
        )
    logger.info("RemoteOK: %d vacantes escaneadas", len(results))
    return results


# ---------------------------------------------------------------------------
# Portal 7: Remotive Public API (Worldwide Remote)
# ---------------------------------------------------------------------------
def scrape_remotive(session: requests.Session) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    seen: set[str] = set()
    for term in ("architect", "bim", "revit", "cad", "3d"):
        resp = _safe_get(session, f"https://remotive.com/api/remote-jobs?search={quote_plus(term)}", timeout=15)
        if not resp:
            continue
        try:
            jobs = resp.json().get("jobs", [])
        except ValueError:
            continue
        for item in jobs:
            url = item.get("url", "")
            if not url or url in seen:
                continue
            seen.add(url)
            loc = item.get("candidate_required_location") or "Worldwide"
            if "remote" not in loc.lower():
                loc = f"{loc} (Remote)"
            results.append(
                {
                    "title": item.get("title", ""),
                    "company": item.get("company_name", "Remote Company"),
                    "location": loc,
                    "source": "Remotive",
                    "url": url,
                    "published_date": _parse_date_fallback(item.get("publication_date")),
                    "salary": item.get("salary", "") or "",
                    "description": _clean_html(item.get("description", "")),
                }
            )
        time.sleep(0.4)
    logger.info("Remotive: %d vacantes escaneadas", len(results))
    return results


# ---------------------------------------------------------------------------
# Portal 8: Jobicy Public API (Remote Worldwide / LATAM / Europe)
# ---------------------------------------------------------------------------
def scrape_jobicy(session: requests.Session) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    seen: set[str] = set()
    for tag in ("architect", "revit", "bim", "3d", "design"):
        resp = _safe_get(session, f"https://jobicy.com/api/v2/remote-jobs?count=40&tag={quote_plus(tag)}", timeout=15)
        if not resp:
            continue
        try:
            jobs = resp.json().get("jobs", [])
        except ValueError:
            continue
        for item in jobs:
            url = item.get("url", "")
            if not url or url in seen:
                continue
            seen.add(url)
            geo = item.get("jobGeo") or "Worldwide"
            loc = f"{geo} (Remote)" if "remote" not in geo.lower() else geo
            results.append(
                {
                    "title": html.unescape(item.get("jobTitle", "")),
                    "company": html.unescape(item.get("companyName", "Remote Company")),
                    "location": loc,
                    "source": "Jobicy",
                    "url": url,
                    "published_date": _parse_date_fallback(item.get("pubDate")),
                    "salary": "",
                    "description": _clean_html(item.get("jobDescription", "") or item.get("jobExcerpt", "")),
                }
            )
        time.sleep(0.4)
    logger.info("Jobicy: %d vacantes escaneadas", len(results))
    return results


# ---------------------------------------------------------------------------
# Portal 9: Himalayas Public API (Worldwide Remote)
# ---------------------------------------------------------------------------
def scrape_himalayas(session: requests.Session) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    resp = _safe_get(session, "https://himalayas.app/jobs/api?limit=50", timeout=15)
    if not resp:
        return results
    try:
        jobs = resp.json().get("jobs", [])
    except ValueError:
        return results
    for item in jobs:
        restrictions = item.get("locationRestrictions") or []
        loc = ", ".join(restrictions) if restrictions else "Worldwide"
        loc = f"{loc} (Remote)"
        results.append(
            {
                "title": item.get("title", ""),
                "company": item.get("companyName", "Remote Company"),
                "location": loc,
                "source": "Himalayas",
                "url": item.get("applicationLink") or item.get("guid") or "",
                "published_date": _parse_date_fallback(str(item.get("pubDate", ""))),
                "salary": "",
                "description": _clean_html(item.get("description", "") or item.get("excerpt", "")),
            }
        )
    logger.info("Himalayas: %d vacantes escaneadas", len(results))
    return results


# ---------------------------------------------------------------------------
# Enrichment: fetch full description for top architecture board matches
# ---------------------------------------------------------------------------
def _enrich_description(session: requests.Session, job: dict[str, Any]) -> None:
    """Fetch full job page text for architecture boards whose list card has short excerpts."""
    if len(job.get("description", "")) > 450:
        return
    if job.get("source") not in {"RIBA Jobs", "Archinect", "World-Architects"}:
        return
    resp = _safe_get(session, job["url"], timeout=12, retries=0)
    if not resp:
        return
    soup = BeautifulSoup(resp.text, "lxml")
    selectors = [
        ".job-description",
        ".mds-prose",
        "[itemprop='description']",
        "#job-description",
        ".entry-content",
        "article",
        "main",
    ]
    for sel in selectors:
        el = soup.select_one(sel)
        if el:
            txt = _clean_html(str(el))
            if len(txt) > len(job.get("description", "")):
                job["description"] = txt[:6000]
                return


# ---------------------------------------------------------------------------
# Main Orchestrator
# ---------------------------------------------------------------------------
def run_scrape(progress_cb: ProgressCallback | None = None) -> dict[str, Any]:
    """Execute full headless scrape across all portals and store matching jobs."""
    db.init_db()
    run_id = db.start_scrape_run()
    session = requests.Session()

    sources: list[tuple[str, Callable[[requests.Session], list[dict[str, Any]]]]] = [
        ("LinkedIn (Colombia / Europa / Remoto)", scrape_linkedin_guest),
        ("RIBA Jobs (Europa / Remoto)", scrape_riba_jobs),
        ("World-Architects (Europa)", scrape_world_architects),
        ("Archinect (Internacional / Remoto)", scrape_archinect),
        ("Arbeitnow (Europa / Remoto)", scrape_arbeitnow),
        ("RemoteOK (Remoto Worldwide)", scrape_remoteok),
        ("Remotive (Remoto Worldwide)", scrape_remotive),
        ("Jobicy (Remoto LATAM / Europa)", scrape_jobicy),
        ("Himalayas (Remoto Worldwide)", scrape_himalayas),
    ]

    total_scanned = 0
    total_saved = 0
    total_new = 0
    total_discarded = 0
    source_stats: list[str] = []

    try:
        for idx, (label, fn) in enumerate(sources, start=1):
            if progress_cb:
                progress_cb(
                    f"Rastreando ({idx}/{len(sources)})",
                    label,
                    total_scanned,
                    total_saved,
                )
            try:
                raw_jobs = fn(session)
            except Exception as exc:
                logger.exception("Error en fuente %s: %s", label, exc)
                raw_jobs = []

            src_saved = 0
            enriched = 0
            for raw in raw_jobs:
                total_scanned += 1
                # Quick pre-evaluation
                processed, reason = evaluate_job(raw)
                if not processed:
                    total_discarded += 1
                    continue

                # Enrich architecture board descriptions (up to 12 per source) and re-evaluate
                if raw.get("source") in {"RIBA Jobs", "Archinect", "World-Architects"} and enriched < 12:
                    _enrich_description(session, raw)
                    enriched += 1
                    processed, reason = evaluate_job(raw)
                    if not processed:
                        total_discarded += 1
                        continue

                is_new = db.upsert_job(processed)
                total_saved += 1
                src_saved += 1
                if is_new:
                    total_new += 1

            source_stats.append(f"{label.split(' (')[0]}: {src_saved}")

        summary = (
            f"Escaneadas: {total_scanned} | Aceptadas: {total_saved} "
            f"(Nuevas: {total_new}) | Descartadas: {total_discarded} | "
            + ", ".join(source_stats)
        )
        db.finish_scrape_run(
            run_id, "completed", total_scanned, total_saved, total_new, total_discarded, summary
        )
        logger.info("Rastreo finalizado -> %s", summary)
        if progress_cb:
            progress_cb("Completado", summary, total_scanned, total_saved)

        return {
            "status": "completed",
            "total_scanned": total_scanned,
            "total_saved": total_saved,
            "total_new": total_new,
            "total_discarded": total_discarded,
            "summary": summary,
        }
    except Exception as exc:
        logger.exception("Error crítico en rastreo: %s", exc)
        db.finish_scrape_run(
            run_id, "error", total_scanned, total_saved, total_new, total_discarded, str(exc)
        )
        if progress_cb:
            progress_cb("Error", str(exc), total_scanned, total_saved)
        return {"status": "error", "error": str(exc)}


if __name__ == "__main__":
    result = run_scrape()
    print(result.get("summary") or result)
