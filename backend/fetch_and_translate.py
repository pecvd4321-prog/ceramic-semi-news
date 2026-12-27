#!/usr/bin/env python3
"""
每日 12:00 陶瓷基板與半導體應用陶瓷 — 產業新聞 & 學術論文（含 DOI）自動抓取與繁中翻譯腳本。

特色：
1. 免 API Key：使用 Google News RSS（中/英/日）、OpenAlex API（含 DOI）、Crossref API（含 DOI）
2. 免費自動翻譯：使用 deep-translator (Google Translate 公開端點) 將英／日文翻成繁體中文 (zh-TW)
3. 專業術語強化：搭配 glossary.json 保護專有縮寫並校正台灣半導體／陶瓷用語
4. 保留原文連結與標準 DOI 連結（https://doi.org/...）
"""

from __future__ import annotations

import hashlib
import html
import json
import logging
import re
import time
import urllib.parse
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any

import feedparser
import requests
from bs4 import BeautifulSoup

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger("ceramic-news")

TAIPEI_TZ = timezone(timedelta(hours=8))
BASE_DIR = Path(__file__).resolve().parent
REPO_ROOT = BASE_DIR.parent
GLOSSARY_PATH = BASE_DIR / "glossary.json"
OUTPUT_PATH = REPO_ROOT / "docs" / "feed.json"

REQUEST_TIMEOUT = 12
TRANSLATE_TIMEOUT = 10
MAX_ITEMS_TO_KEEP = 150
RETENTION_DAYS = 45
MAX_NEW_NEWS_PER_QUERY = 5
MAX_NEW_PAPERS_PER_QUERY = 6
MAX_NEW_ITEMS_PER_RUN = 45

USER_AGENT = (
    "CeramicSemiNewsBot/1.0 "
    "(+https://github.com/ceramic-semi-news; mailto:ceramic-news@example.com)"
)

# Google News RSS 查詢列表（涵蓋英文、日文、繁體中文）
NEWS_QUERIES: list[dict[str, str]] = [
    # 英文來源
    {
        "query": '"ceramic substrate" (semiconductor OR "power module" OR SiC OR IGBT)',
        "lang": "en",
        "hl": "en-US",
        "gl": "US",
        "ceid": "US:en",
    },
    {
        "query": '("AMB substrate" OR "DBC substrate" OR "AlN substrate" OR "Si3N4 substrate")',
        "lang": "en",
        "hl": "en-US",
        "gl": "US",
        "ceid": "US:en",
    },
    {
        "query": '("silicon nitride" OR "aluminum nitride") ceramic semiconductor packaging',
        "lang": "en",
        "hl": "en-US",
        "gl": "US",
        "ceid": "US:en",
    },
    {
        "query": '("electrostatic chuck" ceramic OR LTCC OR HTCC) semiconductor',
        "lang": "en",
        "hl": "en-US",
        "gl": "US",
        "ceid": "US:en",
    },
    # 日文來源
    {
        "query": "セラミック基板 半導体",
        "lang": "ja",
        "hl": "ja",
        "gl": "JP",
        "ceid": "JP:ja",
    },
    {
        "query": "(窒化ケイ素 OR 窒化アルミニウム) 基板 パワー半導体",
        "lang": "ja",
        "hl": "ja",
        "gl": "JP",
        "ceid": "JP:ja",
    },
    {
        "query": "半導体 セラミックス (パッケージ OR 放熱基板 OR 静電チャック)",
        "lang": "ja",
        "hl": "ja",
        "gl": "JP",
        "ceid": "JP:ja",
    },
    # 繁體中文來源
    {
        "query": "陶瓷基板 半導體",
        "lang": "zh-TW",
        "hl": "zh-TW",
        "gl": "TW",
        "ceid": "TW:zh-Hant",
    },
    {
        "query": "(氮化鋁 OR 氮化矽 OR 覆銅陶瓷) 基板 半導體",
        "lang": "zh-TW",
        "hl": "zh-TW",
        "gl": "TW",
        "ceid": "TW:zh-Hant",
    },
]

# 學術論文查詢（OpenAlex & Crossref，保證輸出 DOI）
PAPER_QUERIES: list[str] = [
    "ceramic substrate power semiconductor",
    "aluminum nitride silicon nitride ceramic substrate AMB DBC",
    "ceramic packaging silicon carbide semiconductor thermal",
    "LTCC HTCC ceramic substrate semiconductor",
]

# 相關性必要關鍵字（至少命中一組陶瓷詞＋一組基板/半導體詞）
CERAMIC_KEYWORDS = [
    "ceramic", "ceramics", "aln", "aluminum nitride", "aluminium nitride",
    "si3n4", "silicon nitride", "al2o3", "alumina", "ltcc", "htcc",
    "dbc", "amb", "dpc", "zta", "陶瓷", "氮化鋁", "氮化铝", "氮化矽", "氮化硅",
    "氧化鋁", "氧化铝", "セラミック", "セラミックス", "窒化ケイ素", "窒化アルミニウム",
]

SEMI_OR_SUBSTRATE_KEYWORDS = [
    "substrate", "semiconductor", "sic", "gan", "igbt", "mosfet", "power module",
    "packaging", "wafer", "chuck", "thermal", "brazing", "copper", "chip", "ic",
    "基板", "半導體", "半导体", "封裝", "封装", "散熱", "散热", "晶圓", "晶圆",
    "晶片", "功率", "吸盤", "覆銅", "釬焊", "パワー半導体", "パッケージ", "放熱",
    "静電チャック", "実装",
]


def load_glossary() -> dict[str, Any]:
    with GLOSSARY_PATH.open("r", encoding="utf-8") as f:
        return json.load(f)


def clean_html(raw: str) -> str:
    if not raw:
        return ""
    soup = BeautifulSoup(raw, "html.parser")
    text = soup.get_text(separator=" ", strip=True)
    text = html.unescape(text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def detect_language(text: str, hint: str = "en") -> str:
    if not text:
        return hint
    # 日文假名判定
    if re.search(r"[\u3040-\u309F\u30A0-\u30FF]", text):
        return "ja"
    # 中文字元比例判定
    cjk_count = len(re.findall(r"[\u4E00-\u9FFF]", text))
    if cjk_count >= max(4, len(text) * 0.2):
        return "zh-TW" if hint == "zh-TW" else "zh-CN"
    return "en"


def is_relevant(title: str, summary: str) -> bool:
    combined = f"{title} {summary}".lower()
    has_ceramic = any(k in combined for k in CERAMIC_KEYWORDS)
    has_semi = any(k in combined for k in SEMI_OR_SUBSTRATE_KEYWORDS)
    return has_ceramic and has_semi


def extract_tags(title: str, summary: str, glossary: dict[str, Any]) -> list[str]:
    combined = f"{title} {summary}".lower()
    tags: list[str] = []
    for label, keywords in glossary.get("topic_tags", {}).items():
        if any(kw.lower() in combined for kw in keywords):
            tags.append(label)
    if not tags:
        tags.append("陶瓷基板技術")
    return tags[:4]


def normalize_doi(raw_doi: str | None) -> tuple[str | None, str | None]:
    if not raw_doi:
        return None, None
    doi = raw_doi.strip()
    doi = re.sub(r"^https?://(dx\.)?doi\.org/", "", doi, flags=re.IGNORECASE)
    doi = doi.strip().rstrip(".")
    if not doi or "/" not in doi:
        return None, None
    return doi, f"https://doi.org/{doi}"


def apply_glossary_postprocess(text: str, glossary: dict[str, Any]) -> str:
    result = text
    for wrong, right in glossary.get("post_replacements", {}).items():
        result = result.replace(wrong, right)
    return re.sub(r"\s+", " ", result).strip()


class FreeTranslator:
    """免 API Key 的高速繁體中文翻譯器（具備逾時保護、專有名詞保護與備援端點）。"""

    def __init__(self, glossary: dict[str, Any], session: requests.Session) -> None:
        self.glossary = glossary
        self.session = session
        self.protected_acronyms: list[str] = glossary.get("protected_acronyms", [])
        self._cache: dict[tuple[str, str], str] = {}

    def _translate_via_google_gtx(self, text: str, src: str) -> str:
        resp = self.session.get(
            "https://translate.googleapis.com/translate_a/single",
            params={
                "client": "gtx",
                "sl": src,
                "tl": "zh-TW",
                "dt": "t",
                "q": text,
            },
            timeout=TRANSLATE_TIMEOUT,
        )
        resp.raise_for_status()
        data = resp.json()
        if isinstance(data, list) and data and isinstance(data[0], list):
            parts = [seg[0] for seg in data[0] if isinstance(seg, list) and seg and seg[0]]
            return "".join(parts).strip()
        return ""

    def _translate_via_mymemory(self, text: str, src: str) -> str:
        lang_src = "en" if src == "auto" else src
        resp = self.session.get(
            "https://api.mymemory.translated.net/get",
            params={"q": text[:450], "langpair": f"{lang_src}|zh-TW"},
            timeout=TRANSLATE_TIMEOUT,
        )
        resp.raise_for_status()
        data = resp.json()
        return ((data.get("responseData") or {}).get("translatedText") or "").strip()

    def translate_to_zh_tw(self, text: str, source_lang: str) -> str:
        text = text.strip()
        if not text:
            return ""

        clipped = text[:1200]
        if source_lang == "zh-TW":
            return apply_glossary_postprocess(clipped, self.glossary)

        cache_key = (source_lang, clipped)
        if cache_key in self._cache:
            return self._cache[cache_key]

        # 保護專有縮寫（避免被誤翻成奇怪中文）
        placeholder_map: dict[str, str] = {}
        protected_text = clipped
        for idx, acronym in enumerate(self.protected_acronyms):
            pattern = re.compile(rf"\b{re.escape(acronym)}\b")
            if pattern.search(protected_text):
                token = f"__TERM{idx}__"
                placeholder_map[token] = acronym
                protected_text = pattern.sub(token, protected_text)

        src = "auto" if source_lang not in ("en", "ja", "zh-CN") else source_lang
        translated = ""
        for attempt in range(2):
            try:
                translated = self._translate_via_google_gtx(protected_text, src)
                if translated:
                    break
            except Exception as exc:
                logger.warning("Google 免費翻譯失敗 (attempt %d/2, lang=%s): %s", attempt + 1, src, exc)
                time.sleep(1.0)

        if not translated:
            try:
                translated = self._translate_via_mymemory(protected_text, src)
            except Exception as exc:
                logger.warning("MyMemory 備援翻譯失敗 (lang=%s): %s", src, exc)

        if not translated:
            translated = clipped

        for token, acronym in placeholder_map.items():
            translated = translated.replace(token, acronym)
            translated = re.sub(re.escape(token), acronym, translated, flags=re.IGNORECASE)

        translated = apply_glossary_postprocess(translated, self.glossary)
        self._cache[cache_key] = translated
        time.sleep(0.15)
        return translated


def make_item_id(doi: str | None, url: str, original_title: str) -> str:
    seed = (doi or url or original_title).strip().lower()
    return hashlib.sha256(seed.encode("utf-8")).hexdigest()[:16]


def parse_iso_date(date_str: str | None) -> datetime:
    if not date_str:
        return datetime.now(TAIPEI_TZ)
    try:
        dt = datetime.fromisoformat(date_str.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(TAIPEI_TZ)
    except Exception:
        return datetime.now(TAIPEI_TZ)


def fetch_google_news(session: requests.Session) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for cfg in NEWS_QUERIES:
        encoded_q = urllib.parse.quote(cfg["query"])
        rss_url = (
            f"https://news.google.com/rss/search?q={encoded_q}"
            f"&hl={cfg['hl']}&gl={cfg['gl']}&ceid={cfg['ceid']}"
        )
        try:
            resp = session.get(rss_url, timeout=REQUEST_TIMEOUT)
            resp.raise_for_status()
            feed = feedparser.parse(resp.content)
        except Exception as exc:
            logger.warning("Google News RSS 抓取失敗 (%s): %s", cfg["query"], exc)
            continue

        count = 0
        for entry in feed.entries:
            if count >= MAX_NEW_NEWS_PER_QUERY:
                break
            raw_title = clean_html(entry.get("title", ""))
            link = (entry.get("link") or "").strip()
            if not raw_title or not link:
                continue

            # Google News 標題常附帶 " - 媒體名稱"，拆開讓標題更乾淨
            source_name = ""
            if hasattr(entry, "source") and isinstance(entry.source, dict):
                source_name = clean_html(entry.source.get("title", ""))
            if " - " in raw_title and not source_name:
                parts = raw_title.rsplit(" - ", 1)
                raw_title, source_name = parts[0].strip(), parts[1].strip()
            elif source_name and raw_title.endswith(f" - {source_name}"):
                raw_title = raw_title[: -(len(source_name) + 3)].strip()

            summary = clean_html(entry.get("summary", ""))
            # 若摘要幾乎跟標題重複，清空避免重複顯示
            if summary.lower().startswith(raw_title.lower()[:40]):
                summary = summary[len(raw_title):].strip(" -–—:：")
                if source_name and summary.strip() == source_name:
                    summary = ""

            if not is_relevant(raw_title, summary):
                continue

            published_dt = datetime.now(TAIPEI_TZ)
            if entry.get("published"):
                try:
                    published_dt = parsedate_to_datetime(entry["published"]).astimezone(TAIPEI_TZ)
                except Exception:
                    pass

            lang = detect_language(raw_title, hint=cfg["lang"])
            items.append(
                {
                    "sourceType": "news",
                    "originalLanguage": lang,
                    "originalTitle": raw_title,
                    "originalSummary": summary,
                    "sourceName": source_name or "產業新聞",
                    "url": link,
                    "doi": None,
                    "doiUrl": None,
                    "publishedAt": published_dt.isoformat(),
                }
            )
            count += 1
        time.sleep(0.4)
    logger.info("Google News RSS 共取得 %d 篇候選新聞", len(items))
    return items


def reconstruct_openalex_abstract(inverted_index: dict[str, list[int]] | None) -> str:
    if not inverted_index:
        return ""
    pos_word: list[tuple[int, str]] = []
    for word, positions in inverted_index.items():
        for pos in positions:
            pos_word.append((pos, word))
    pos_word.sort(key=lambda x: x[0])
    return " ".join(w for _, w in pos_word)[:1400]


def fetch_openalex_papers(session: requests.Session) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    since_date = (datetime.now(TAIPEI_TZ) - timedelta(days=120)).strftime("%Y-%m-%d")

    for query in PAPER_QUERIES:
        params = {
            "search": query,
            "filter": f"from_publication_date:{since_date},has_doi:true",
            "sort": "publication_date:desc",
            "per-page": str(MAX_NEW_PAPERS_PER_QUERY),
        }
        try:
            resp = session.get(
                "https://api.openalex.org/works",
                params=params,
                timeout=REQUEST_TIMEOUT,
            )
            resp.raise_for_status()
            data = resp.json()
        except Exception as exc:
            logger.warning("OpenAlex 抓取失敗 (%s): %s", query, exc)
            continue

        for work in data.get("results", []):
            title = clean_html(work.get("title") or "")
            doi, doi_url = normalize_doi(work.get("doi"))
            if not title or not doi or not doi_url:
                continue

            abstract = reconstruct_openalex_abstract(work.get("abstract_inverted_index"))
            if not is_relevant(title, abstract):
                continue

            venue = (
                ((work.get("primary_location") or {}).get("source") or {}).get("display_name")
                or "學術期刊 / 論文"
            )
            pub_date = work.get("publication_date") or datetime.now(TAIPEI_TZ).strftime("%Y-%m-%d")
            try:
                published_dt = datetime.strptime(pub_date, "%Y-%m-%d").replace(
                    hour=12, tzinfo=TAIPEI_TZ
                )
            except Exception:
                published_dt = datetime.now(TAIPEI_TZ)

            lang = detect_language(title, hint=work.get("language") or "en")
            items.append(
                {
                    "sourceType": "paper",
                    "originalLanguage": lang,
                    "originalTitle": title,
                    "originalSummary": abstract,
                    "sourceName": venue,
                    "url": doi_url,
                    "doi": doi,
                    "doiUrl": doi_url,
                    "publishedAt": published_dt.isoformat(),
                }
            )
        time.sleep(0.3)
    logger.info("OpenAlex 共取得 %d 篇候選論文（含 DOI）", len(items))
    return items


def fetch_crossref_papers(session: requests.Session) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    since_date = (datetime.now(TAIPEI_TZ) - timedelta(days=120)).strftime("%Y-%m-%d")

    for query in PAPER_QUERIES[:2]:
        params = {
            "query": query,
            "filter": f"from-pub-date:{since_date}",
            "sort": "published",
            "order": "desc",
            "rows": str(MAX_NEW_PAPERS_PER_QUERY),
        }
        try:
            resp = session.get(
                "https://api.crossref.org/works",
                params=params,
                timeout=REQUEST_TIMEOUT,
            )
            resp.raise_for_status()
            data = resp.json()
        except Exception as exc:
            logger.warning("Crossref 抓取失敗 (%s): %s", query, exc)
            continue

        for work in data.get("message", {}).get("items", []):
            titles = work.get("title") or []
            title = clean_html(titles[0]) if titles else ""
            doi, doi_url = normalize_doi(work.get("DOI"))
            if not title or not doi or not doi_url:
                continue

            abstract = clean_html(work.get("abstract") or "")[:1400]
            if not is_relevant(title, abstract):
                continue

            containers = work.get("container-title") or []
            venue = clean_html(containers[0]) if containers else "Crossref 學術論文"

            published_dt = datetime.now(TAIPEI_TZ)
            for date_field in ("published-online", "published-print", "created"):
                parts = (work.get(date_field) or {}).get("date-parts")
                if parts and parts[0]:
                    p = parts[0]
                    year = p[0]
                    month = p[1] if len(p) > 1 else 1
                    day = p[2] if len(p) > 2 else 1
                    try:
                        published_dt = datetime(year, month, day, 12, 0, tzinfo=TAIPEI_TZ)
                        break
                    except Exception:
                        pass

            lang = detect_language(title, hint="en")
            items.append(
                {
                    "sourceType": "paper",
                    "originalLanguage": lang,
                    "originalTitle": title,
                    "originalSummary": abstract,
                    "sourceName": venue,
                    "url": doi_url,
                    "doi": doi,
                    "doiUrl": doi_url,
                    "publishedAt": published_dt.isoformat(),
                }
            )
        time.sleep(0.3)
    logger.info("Crossref 共取得 %d 篇候選論文（含 DOI）", len(items))
    return items


def load_existing_feed() -> dict[str, dict[str, Any]]:
    if not OUTPUT_PATH.exists():
        return {}
    try:
        with OUTPUT_PATH.open("r", encoding="utf-8") as f:
            payload = json.load(f)
        existing: dict[str, dict[str, Any]] = {}
        for item in payload.get("items", []):
            item_id = item.get("id")
            if item_id:
                existing[item_id] = item
        return existing
    except Exception as exc:
        logger.warning("讀取舊 feed.json 失敗，將重新建立: %s", exc)
        return {}


def main() -> None:
    now = datetime.now(TAIPEI_TZ)
    glossary = load_glossary()
    existing_map = load_existing_feed()

    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT})
    translator = FreeTranslator(glossary, session)

    news_candidates = fetch_google_news(session)
    paper_candidates = fetch_openalex_papers(session) + fetch_crossref_papers(session)

    # 讓新聞與學術論文（含 DOI）各依時間排序並均衡穿插，避免單一來源佔滿額度
    news_candidates.sort(key=lambda x: parse_iso_date(x.get("publishedAt")), reverse=True)
    paper_candidates.sort(key=lambda x: parse_iso_date(x.get("publishedAt")), reverse=True)
    candidates: list[dict[str, Any]] = []
    max_len = max(len(news_candidates), len(paper_candidates))
    for i in range(max_len):
        if i < len(news_candidates):
            candidates.append(news_candidates[i])
        if i < len(paper_candidates):
            candidates.append(paper_candidates[i])

    seen_titles: set[str] = {
        re.sub(r"\W+", "", (v.get("originalTitle") or "").lower())
        for v in existing_map.values()
    }
    new_count = 0

    for raw in candidates:
        if new_count >= MAX_NEW_ITEMS_PER_RUN:
            break
        item_id = make_item_id(raw.get("doi"), raw["url"], raw["originalTitle"])
        title_fp = re.sub(r"\W+", "", raw["originalTitle"].lower())

        # 已存在則略過（省去重複翻譯）
        if item_id in existing_map or (title_fp and title_fp in seen_titles):
            continue

        lang = raw["originalLanguage"]
        translated_title = translator.translate_to_zh_tw(raw["originalTitle"], lang)
        raw_summary = raw.get("originalSummary") or ""
        if raw_summary:
            translated_summary = translator.translate_to_zh_tw(raw_summary, lang)
        else:
            if raw["sourceType"] == "paper":
                translated_summary = "此篇論文未提供公開摘要，請點擊下方 DOI 連結查看完整論文內容。"
            else:
                translated_summary = "請點擊下方原文連結閱讀完整報導內容。"

        tags = extract_tags(
            f"{raw['originalTitle']} {translated_title}",
            f"{raw_summary} {translated_summary}",
            glossary,
        )

        existing_map[item_id] = {
            "id": item_id,
            "sourceType": raw["sourceType"],  # "news" | "paper"
            "originalLanguage": lang,         # "en" | "ja" | "zh-TW" | "zh-CN"
            "translatedTitle": translated_title,
            "originalTitle": raw["originalTitle"],
            "translatedSummary": translated_summary,
            "originalSummary": raw_summary,
            "sourceName": raw["sourceName"],
            "url": raw["url"],
            "doi": raw.get("doi"),
            "doiUrl": raw.get("doiUrl"),
            "publishedAt": raw["publishedAt"],
            "fetchedAt": now.isoformat(),
            "tags": tags,
        }
        seen_titles.add(title_fp)
        new_count += 1

    # 若本次成功抓到真實文章，自動移除初始示範資料 (demo-*)
    if new_count > 0:
        for demo_key in [k for k in existing_map if k.startswith("demo-")]:
            del existing_map[demo_key]

    # 過濾超過保留天數的舊文章並依發布時間新到舊排序
    cutoff = now - timedelta(days=RETENTION_DAYS)
    all_items = [
        item for item in existing_map.values()
        if parse_iso_date(item.get("publishedAt")) >= cutoff
    ]
    # 若過濾後太少，保留既有全部（最多 MAX_ITEMS_TO_KEEP）
    if len(all_items) < 10:
        all_items = list(existing_map.values())

    all_items.sort(key=lambda x: parse_iso_date(x.get("publishedAt")), reverse=True)
    all_items = all_items[:MAX_ITEMS_TO_KEEP]

    output_payload = {
        "schemaVersion": 1,
        "updatedAt": now.isoformat(),
        "updatedAtDisplay": now.strftime("%Y-%m-%d %H:%M (UTC+8)"),
        "scheduleNote": "每日台灣時間 12:00 自動更新",
        "totalCount": len(all_items),
        "newAddedCount": new_count,
        "items": all_items,
    }

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT_PATH.open("w", encoding="utf-8") as f:
        json.dump(output_payload, f, ensure_ascii=False, indent=2)

    logger.info(
        "更新完成！本次新增 %d 篇，共保存 %d 篇至 %s",
        new_count,
        len(all_items),
        OUTPUT_PATH,
    )


if __name__ == "__main__":
    main()
