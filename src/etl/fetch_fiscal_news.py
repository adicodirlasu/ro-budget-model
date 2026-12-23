#!/usr/bin/env python3
"""Incremental Romanian fiscal policy news monitor & classifier.

Fetches RSS feeds (Google News targeted fiscal queries + HotNews Economy + Economedia),
strictly filters items published AFTER the date of the previous monthly run, rejects unsafe
XML/DTD payloads and non-HTTPS URLs, deduplicates headlines, classifies fiscal channels &
directional deficit signals, maps items to RO-BGC / DSA simulator levers, and merges any
optional agentic web-search synthesis (`outputs/monthly_updates/fiscal_news_agent_synthesis.json`).
"""

from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
import html as html_lib
import json
import math
import os
from pathlib import Path
import re
import ssl
import sys
from typing import Any
from urllib.parse import urlparse
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET

PROJECT_DIR = Path(__file__).resolve().parents[2]
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

MONTHLY_DIR = PROJECT_DIR / "outputs" / "monthly_updates"
HISTORY_PATH = MONTHLY_DIR / "history.json"
AGENT_SYNTH_PATH = MONTHLY_DIR / "fiscal_news_agent_synthesis.json"
LATEST_NEWS_PATH = MONTHLY_DIR / "fiscal_news_latest.json"
RAW_OUT_PATH = PROJECT_DIR / "data" / "raw_online" / "fiscal_news_raw.json"

USER_AGENT = "Romania-BGC-DSA-Model/1.0 (+fiscal-policy-monitor)"
TIMEOUT_SEC = 15
MAX_RSS_BYTES = 2 * 1024 * 1024  # 2 MB safety cap

CHANNEL_LABELS: dict[str, tuple[str, str]] = {
    "taxe_venituri": ("Taxe & Venituri", "Taxes & Revenues"),
    "pensii_salariu_minim_social": ("Pensii, Salariu Minim & Social", "Pensions, Min Wage & Social"),
    "salarii_cheltuieli_publice": ("Salarii & Cheltuieli Publice", "Public Wages & Spending"),
    "investitii_fonduri_ue": ("Investiții & Fonduri UE", "Capex & EU Funds"),
    "finantare_datorie_rating": ("Finanțare, Datorie & Rating", "Financing, Debt & Rating"),
}

SIGNAL_LABELS: dict[str, tuple[str, str]] = {
    "consolidare": ("Consolidare / Pozitiv", "Consolidation / Positive"),
    "relaxare_presiune": ("Presiune / Relaxare", "Deficit Pressure / Easing"),
    "neutru_monitorizare": ("Neutru / Monitorizare", "Neutral / Watch"),
}

NOISE_KEYWORDS = (
    "stadion",
    "fotbal",
    "concert",
    "manelist",
    "vali vijelie",
    "accident",
    "horoscop",
    "meteo",
    "liga 1",
    "superliga",
    "can-can",
    "vedeta",
    "cantaret",
)

FISCAL_INCLUDE_KEYWORDS = (
    "buget",
    "deficit",
    "fiscal",
    "tva",
    "impozit",
    "acciz",
    "imca",
    "dividend",
    "pensi",
    "vpr",
    "punctul de referin",
    "salariul minim",
    "salarii bugetar",
    "inghetare salar",
    "înghețare salar",
    "bugetari",
    "ordonan",
    "oug ",
    "oug nr",
    "pnrr",
    "consiliul fiscal",
    "comisia european",
    "pbsntm",
    "datori",
    "fitch",
    "moody",
    "s&p",
    "tezaur",
    "fidelis",
    "eurobond",
    "trezoreri",
    "anaf",
    "alocat",
    "alocaț",
    "cass",
    "cas ",
    "codul fiscal",
    "ministerul finan",
    "guvern",
    "coaliț",
    "coalit",
    "supratax",
)


def _build_ssl_context() -> ssl.SSLContext:
    """Strictly verified TLS context using certifi or macOS/system CA bundle."""
    try:
        import certifi  # type: ignore

        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        pass
    if os.path.exists("/etc/ssl/cert.pem"):
        return ssl.create_default_context(cafile="/etc/ssl/cert.pem")
    return ssl.create_default_context()


def _http_get_rss(url: str, timeout: int = TIMEOUT_SEC) -> bytes:
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.netloc:
        raise ValueError(f"Only https:// feed URLs allowed, got: {url}")
    req = Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/rss+xml, application/xml, text/xml"})
    with urlopen(req, timeout=timeout, context=_build_ssl_context()) as resp:
        data = resp.read(MAX_RSS_BYTES + 1)
    if len(data) > MAX_RSS_BYTES:
        raise ValueError(f"RSS payload exceeded {MAX_RSS_BYTES} bytes cap")
    return data


def _sanitize_text(text: str) -> str:
    no_tags = re.sub(r"<[^>]+>", " ", str(text or ""))
    return re.sub(r"\s+", " ", html_lib.unescape(no_tags)).strip()


def sanitize_https_url(url: str) -> str:
    """Allow strictly valid https:// URLs; return empty string for any other scheme or malformed URL."""
    raw = str(url or "").strip()
    if not raw:
        return ""
    try:
        parsed = urlparse(raw)
        if parsed.scheme == "https" and parsed.netloc and "." in parsed.netloc:
            return raw
    except Exception:
        return ""
    return ""


def _parse_dt_utc(raw: str) -> datetime | None:
    s = str(raw or "").strip()
    if not s:
        return None
    # ISO formats
    for fmt in ("%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            dt = datetime.strptime(s, fmt)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(timezone.utc)
        except ValueError:
            continue
    # RFC-2822 pubDate
    try:
        dt = parsedate_to_datetime(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except Exception:
        return None


def resolve_last_run_cutoff(
    history_path: Path = HISTORY_PATH,
    cached_news_path: Path = LATEST_NEWS_PATH,
    now_utc: datetime | None = None,
    explicit_since: str | None = None,
) -> datetime:
    """Determine the UTC cutoff timestamp representing the date of the previous monthly run."""
    now = (now_utc or datetime.now(timezone.utc)).astimezone(timezone.utc)
    if explicit_since:
        dt = _parse_dt_utc(explicit_since)
        if dt is None:
            raise ValueError(f"Invalid --since date: {explicit_since}")
        return dt

    candidates: list[datetime] = []
    if history_path.exists():
        try:
            hist = json.loads(history_path.read_text(encoding="utf-8"))
            for entry in hist.get("entries") or []:
                dt = _parse_dt_utc(entry.get("online_timestamp_utc", "")) or _parse_dt_utc(entry.get("run_date", ""))
                if dt is not None:
                    candidates.append(dt)
        except Exception:
            pass

    older = sorted(dt for dt in candidates if (now - dt) >= timedelta(hours=12))
    if older:
        return older[-1]

    # Reuse recent cached since_utc if re-running within <12h so window does not collapse
    if cached_news_path.exists():
        try:
            cached = json.loads(cached_news_path.read_text(encoding="utf-8"))
            gen_dt = _parse_dt_utc(cached.get("generated_at_utc", ""))
            since_dt = _parse_dt_utc(cached.get("since_utc", ""))
            if gen_dt and since_dt and (now - gen_dt) < timedelta(hours=12):
                return since_dt
        except Exception:
            pass

    return now - timedelta(days=32)


def parse_rss_xml(xml_bytes: bytes) -> list[dict[str, str]]:
    """Parse RSS 2.0 XML bytes safely (rejecting DTD/ENTITY declarations against XXE)."""
    low = xml_bytes.lower()
    if b"<!doctype" in low or b"<!entity" in low:
        raise ValueError("DTD/Entity declarations forbidden in RSS XML")
    root = ET.fromstring(xml_bytes)
    items: list[dict[str, str]] = []
    for elem in root.findall(".//item"):
        title_raw = elem.findtext("title") or ""
        link_raw = elem.findtext("link") or ""
        pub_raw = elem.findtext("pubDate") or ""
        src_raw = elem.findtext("source") or ""

        title = _sanitize_text(title_raw)
        source = _sanitize_text(src_raw)
        # Strip trailing " - Publisher" suffix added by Google News when source tag is present
        if not source and " - " in title:
            parts = title.rsplit(" - ", 1)
            if len(parts[1]) <= 45:
                title, source = parts[0].strip(), parts[1].strip()
        elif source and title.endswith(f" - {source}"):
            title = title[: -(len(source) + 3)].strip()

        pub_dt = _parse_dt_utc(pub_raw)
        items.append(
            {
                "title": title,
                "source": source or "Presă economică",
                "link": sanitize_https_url(link_raw),
                "published_utc": pub_dt.strftime("%Y-%m-%dT%H:%M:%SZ") if pub_dt else "",
                "published_date": pub_dt.strftime("%Y-%m-%d") if pub_dt else "",
            }
        )
    return items


def _strip_ro_diacritics(txt: str) -> str:
    rep = str.maketrans("ăâîșşțţĂÂÎȘŞȚŢ", "aaissttAAISSTT")
    return txt.translate(rep).lower()


def classify_fiscal_news_item(title: str, source: str = "") -> dict[str, Any] | None:
    """Filter relevance and classify an article by fiscal channel, directional signal, and simulator levers."""
    t_norm = _strip_ro_diacritics(title)
    if any(nk in t_norm for nk in NOISE_KEYWORDS):
        return None
    if not any(kw in t_norm for kw in FISCAL_INCLUDE_KEYWORDS):
        return None

    # Channel & simulator lever mapping
    levers_ro: list[str] = []
    levers_en: list[str] = []
    if any(k in t_norm for k in ("pensi", "vpr", "punctul de referin", "salariul minim", "alocat", "indemnizat", "asistenta sociala", "ajutoare social")):
        channel = "pensii_salariu_minim_social"
        if any(k in t_norm for k in ("pensi", "vpr", "punctul de referin")):
            levers_ro.append("Pensii VPR / Legea 360")
            levers_en.append("Pensions VPR / Law 360")
        if "salariul minim" in t_norm:
            levers_ro.append("Salariul minim brut")
            levers_en.append("Statutory Min Wage")
        if any(k in t_norm for k in ("alocat", "indemnizat", "ajutoare")):
            levers_ro.append("Alte prestații sociale")
            levers_en.append("Other Social Benefits")
    elif any(k in t_norm for k in ("salarii bugetar", "inghetare salar", "posturi", "angajar", "aparatul public", "bugetari", "sporuri", "vouchere de vacan", "bunuri si servicii", "subvent")):
        channel = "salarii_cheltuieli_publice"
        levers_ro.append("Salarii & posturi sector public")
        levers_en.append("Public Wages & Headcount")
        if any(k in t_norm for k in ("subvent", "bunuri si servicii")):
            levers_ro.append("Bunuri & servicii / Subvenții")
            levers_en.append("Goods & Services / Subsidies")
    elif any(k in t_norm for k in ("tva", "impozit", "acciz", "imca", "dividend", "codul fiscal", "anaf", "supratax", "taxe", "cas ", "cass")):
        channel = "taxe_venituri"
        if "tva" in t_norm or "anaf" in t_norm:
            levers_ro.append("TVA / Gap TVA")
            levers_en.append("VAT / VAT Gap")
        if "imca" in t_norm or "profit" in t_norm or "supratax" in t_norm:
            levers_ro.append("Profit (CIT) / IMCA")
            levers_en.append("CIT / IMCA")
        if "dividend" in t_norm or "proprietate" in t_norm or "impozite locale" in t_norm:
            levers_ro.append("Proprietate & dividende")
            levers_en.append("Property & Dividends")
        if "acciz" in t_norm:
            levers_ro.append("Accize")
            levers_en.append("Excise Duties")
        if not levers_ro:
            levers_ro.append("Impozit pe venit / CAS-CASS")
            levers_en.append("PIT / Social Contrib.")
    elif any(k in t_norm for k in ("pnrr", "fonduri europ", "coeziun", "investitii public", "safe")):
        channel = "investitii_fonduri_ue"
        levers_ro.append("Absorbție Fonduri UE / Capital")
        levers_en.append("EU Funds / Capex")
    else:
        channel = "finantare_datorie_rating"
        levers_ro.append("Spread ASW / GFN / Datorie EDP")
        levers_en.append("ASW Spread / GFN / EDP Debt")

    # Directional deficit signal heuristic
    consol_kw = (
        "inghet",
        "taiere",
        "taieri",
        "reducer",
        "reduce deficit",
        "consolidar",
        "limitare",
        "blocare angajar",
        "blocat",
        "plafon",
        "crestere tax",
        "majorare tax",
        "majorare tva",
        "majorare acciz",
        "prelungire supratax",
        "scade deficit",
        "decalajul tva",
        "colectar",
        "tinta de deficit",
        "primește",
        "primeste",
        "transa",
        "tranșa",
        "aprob",
    )
    easing_kw = (
        "cresc pensi",
        "majorare pensi",
        "pensiile cresc",
        "crestere salariul minim",
        "salariul minim creste",
        "creste la 4.600",
        "elimin",
        "abrog",
        "scutir",
        "neimpozabil",
        "prag neimpozabil",
        "derapaj",
        "depasir",
        "creste deficit",
        "deficitul creste",
        "scumpir",
        "vouchere",
        "revizuire negativa",
        "perspectiva negat",
        "retrograd",
        "avertisment",
        "avertizeaz",
        "extrem de greu",
        "greu de atins",
        "dobanz",
        "presiune",
        "riscuri",
        "fara indexar",
    )
    has_c = sum(1 for k in consol_kw if k in t_norm)
    has_e = sum(1 for k in easing_kw if k in t_norm)
    if has_c > has_e and has_c > 0:
        signal = "consolidare"
    elif has_e > has_c and has_e > 0:
        signal = "relaxare_presiune"
    else:
        signal = "neutru_monitorizare"

    # Relevance scoring (boost official enactment, Fiscal Council, EC, ratings)
    score = 1
    for high_kw in (
        "guvern",
        "ordonan",
        "oug",
        "legea buget",
        "proiectul de buget",
        "ministerul finan",
        "consiliul fiscal",
        "comisia european",
        "fitch",
        "moody",
        "s&p",
        "pnrr",
        "imca",
        "salariul minim",
        "pensi",
        "vpr",
        "deficit",
        "tva",
        "pbsntm",
    ):
        if high_kw in t_norm:
            score += 2
    if any(inst in _strip_ro_diacritics(source) for inst in ("cursdeguvernare", "profit", "economedia", "hotnews", "zf", "bursa", "wall-street", "startupcafe", "agerpres", "europa libera", "digi24")):
        score += 1

    return {
        "channel": channel,
        "channel_ro": CHANNEL_LABELS[channel][0],
        "channel_en": CHANNEL_LABELS[channel][1],
        "signal": signal,
        "signal_ro": SIGNAL_LABELS[signal][0],
        "signal_en": SIGNAL_LABELS[signal][1],
        "mapped_levers_ro": ", ".join(levers_ro),
        "mapped_levers_en": ", ".join(levers_en),
        "relevance_score": score,
    }


def _tokenize_title(title: str) -> set[str]:
    norm = _strip_ro_diacritics(title)
    stops = {"romania", "romaniei", "buget", "bugetul", "bugetar", "bugetara", "2026", "2027", "2028", "pentru", "care", "este", "sunt", "dupa", "peste", "prin", "fara", "catre", "anul", "viitor", "ministerul", "finantelor", "guvernul", "breaking", "exclusiv", "oficial"}
    return {w for w in re.findall(r"[a-z0-9]+", norm) if len(w) >= 4 and w not in stops}


def _deduplicate_items(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    kept: list[dict[str, Any]] = []
    kept_tokens: list[set[str]] = []
    for item in items:
        toks = _tokenize_title(item["title"])
        if not toks:
            continue
        is_dup = False
        for existing in kept_tokens:
            union = len(toks | existing)
            if union > 0 and (len(toks & existing) / union) >= 0.42:
                is_dup = True
                break
        if not is_dup:
            kept.append(item)
            kept_tokens.append(toks)
    return kept


def _build_feed_urls(days: int) -> dict[str, str]:
    d = max(2, min(90, int(days)))
    return {
        "gnews_taxe": f"https://news.google.com/rss/search?q=Romania+%28%22Codul+Fiscal%22+OR+TVA+OR+%22impozit+pe+venit%22+OR+%22impozit+pe+profit%22+OR+accize+OR+dividende+OR+IMCA+OR+%22ordonanta+trenulet%22+OR+%22deficit+bugetar%22%29+when:{d}d&hl=ro&gl=RO&ceid=RO:ro",
        "gnews_social": f"https://news.google.com/rss/search?q=Romania+%28%22salariul+minim%22+OR+pensii+OR+%22punctul+de+referinta%22+OR+VPR+OR+%22salarii+bugetari%22+OR+%22inghetare+salarii%22+OR+alocatii%29+when:{d}d&hl=ro&gl=RO&ceid=RO:ro",
        "gnews_inst_ue": f"https://news.google.com/rss/search?q=Romania+%28%22Consiliul+Fiscal%22+OR+PNRR+OR+%22Comisia+Europeana%22+OR+%22deficit+excesiv%22+OR+PBSNTM+OR+%22Ministerul+Finantelor%22+buget%29+when:{d}d&hl=ro&gl=RO&ceid=RO:ro",
        "gnews_rating": f"https://news.google.com/rss/search?q=Romania+%28Fitch+OR+%22S%26P%22+OR+Moody+OR+Eurobond+OR+Fidelis+OR+Tezaur%29+%28deficit+OR+datorie+OR+rating+OR+fiscal%29+when:{d}d&hl=ro&gl=RO&ceid=RO:ro",
        "hotnews_econ": "https://hotnews.ro/c/economie/feed",
        "economedia": "https://economedia.ro/feed",
    }


def _load_agent_synthesis(month_key: str, since_dt: datetime) -> dict[str, Any] | None:
    if not AGENT_SYNTH_PATH.exists():
        return None
    try:
        data = json.loads(AGENT_SYNTH_PATH.read_text(encoding="utf-8"))
        if str(data.get("month_key", "")) == month_key:
            return data
        gen_dt = _parse_dt_utc(data.get("generated_at_utc", ""))
        if gen_dt and gen_dt >= since_dt:
            return data
    except Exception:
        return None
    return None


def fetch_fiscal_news(
    month_key: str | None = None,
    explicit_since: str | None = None,
    max_items: int = 14,
    offline_only: bool = False,
) -> dict[str, Any]:
    """Fetch, filter, classify, and store incremental fiscal policy news since the previous run."""
    MONTHLY_DIR.mkdir(parents=True, exist_ok=True)
    RAW_OUT_PATH.parent.mkdir(parents=True, exist_ok=True)

    now_utc = datetime.now(timezone.utc)
    m_key = month_key or now_utc.strftime("%Y-%m")
    since_dt = resolve_last_run_cutoff(explicit_since=explicit_since, now_utc=now_utc)
    days_span = max(2, min(90, math.ceil((now_utc - since_dt).total_seconds() / 86400.0) + 1))

    feed_status: dict[str, Any] = {}
    all_raw_items: list[dict[str, str]] = []
    matched_items: list[dict[str, Any]] = []

    if not offline_only:
        feeds = _build_feed_urls(days_span)
        for feed_name, url in feeds.items():
            try:
                raw_bytes = _http_get_rss(url)
                parsed = parse_rss_xml(raw_bytes)
                feed_status[feed_name] = {"status": "ok", "fetched": len(parsed)}
                for it in parsed:
                    all_raw_items.append({"feed": feed_name, **it})
                    pub_dt = _parse_dt_utc(it["published_utc"])
                    if pub_dt is None or pub_dt <= since_dt:
                        continue
                    cls = classify_fiscal_news_item(it["title"], it["source"])
                    if cls is not None:
                        matched_items.append({**it, "feed": feed_name, **cls})
            except Exception as exc:
                feed_status[feed_name] = {"status": "error", "error": str(exc)[:180]}
        RAW_OUT_PATH.write_text(json.dumps(all_raw_items, indent=2, ensure_ascii=False), encoding="utf-8")
    elif LATEST_NEWS_PATH.exists():
        prev = json.loads(LATEST_NEWS_PATH.read_text(encoding="utf-8"))
        matched_items = list(prev.get("items") or [])
        feed_status = {"mode": "offline_cached"}

    # Sort by relevance score desc, then recency desc; deduplicate
    matched_items.sort(key=lambda r: (int(r.get("relevance_score", 0)), str(r.get("published_utc", ""))), reverse=True)
    deduped = _deduplicate_items(matched_items)[:max_items]

    # Summary counts
    counts = {"consolidare": 0, "relaxare_presiune": 0, "neutru_monitorizare": 0}
    for it in deduped:
        sig = str(it.get("signal", "neutru_monitorizare"))
        counts[sig] = counts.get(sig, 0) + 1

    if counts["consolidare"] > counts["relaxare_presiune"] + 1:
        net_stance_ro = "Tendință de consolidare / disciplină fiscală"
        net_stance_en = "Net consolidation / fiscal discipline tilt"
    elif counts["relaxare_presiune"] > counts["consolidare"] + 1:
        net_stance_ro = "Presiuni de cheltuieli / relaxare fiscală de monitorizat"
        net_stance_en = "Spending pressure / easing bias to monitor"
    else:
        net_stance_ro = "Mixt (măsuri de consolidare și presiuni compensatorii)"
        net_stance_en = "Mixed (offsetting consolidation and spending pressures)"

    synthesis = _load_agent_synthesis(m_key, since_dt)

    payload: dict[str, Any] = {
        "month_key": m_key,
        "generated_at_utc": now_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "since_utc": since_dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "since_date": since_dt.strftime("%Y-%m-%d"),
        "until_date": now_utc.strftime("%Y-%m-%d"),
        "days_window": days_span,
        "feeds_status": feed_status,
        "total_items_after_filter": len(deduped),
        "signal_counts": counts,
        "net_stance_ro": net_stance_ro,
        "net_stance_en": net_stance_en,
        "agent_synthesis": synthesis,
        "items": deduped,
    }

    text = json.dumps(payload, indent=2, ensure_ascii=False)
    LATEST_NEWS_PATH.write_text(text, encoding="utf-8")
    (MONTHLY_DIR / f"fiscal_news_{m_key}.json").write_text(text, encoding="utf-8")
    print(f"Fiscal news monitor saved {len(deduped)} items ({since_dt.strftime('%Y-%m-%d')} -> {now_utc.strftime('%Y-%m-%d')}) -> {LATEST_NEWS_PATH}")
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(description="Incremental Romanian fiscal policy news monitor")
    parser.add_argument("--month", type=str, default=None, help="Month key YYYY-MM")
    parser.add_argument("--since", type=str, default=None, help="Explicit cutoff date YYYY-MM-DD")
    parser.add_argument("--max-items", type=int, default=14)
    parser.add_argument("--offline", action="store_true", help="Reuse cached items and merge agent synthesis")
    args = parser.parse_args()
    data = fetch_fiscal_news(
        month_key=args.month,
        explicit_since=args.since,
        max_items=args.max_items,
        offline_only=args.offline,
    )
    print(f"Window: {data['since_date']} -> {data['until_date']} | Counts: {data['signal_counts']} | Stance: {data['net_stance_ro']}")


if __name__ == "__main__":
    main()
