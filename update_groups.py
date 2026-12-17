import html as html_lib
import json
import os
import random
import re
import time
import urllib.parse
from datetime import datetime
from urllib.parse import quote_plus, urljoin

import requests
from bs4 import BeautifulSoup

# ────────────────────────────────────────────────
# CONFIGURATION
# ────────────────────────────────────────────────

DATA_FILE = "groups.json"
SEED_LINKS_FILE = "seed_links.txt"
MAX_NEW_PER_RUN = 50
MAX_TOTAL_GROUPS = 600
CLEAN_OLD_DEAD_LINKS = True

DEFAULT_WORKER_API = "https://whattsapgrouplinks.mf3767189.workers.dev/?url={url}"
WA_VERIFY_API_URL = (os.environ.get("WA_VERIFY_API_URL") or DEFAULT_WORKER_API).strip()
WA_VERIFY_API_KEY = os.environ.get("WA_VERIFY_API_KEY", "").strip()

# Apify settings via GitHub Secrets / Environment Variables
APIFY_TOKEN = os.environ.get("APIFY_TOKEN", "").strip()
APIFY_DATASET_ID = os.environ.get("APIFY_DATASET_ID", "").strip()

SEARCH_QUERIES = [
    "whatsapp group chat links",
    "girls dating friendship whatsapp group",
    "online earning crypto jobs whatsapp group",
    "gaming pubg free fire whatsapp group",
    "study tech entertainment whatsapp group",
    "whatsapp group invite link join",
]

SITE_QUERIES = [
    "whatsapp group",
    "chat link",
    "friends",
    "earning",
]

CATEGORIES = {
    "Girls & Dating Chat": {
        "priority": 100,
        "keywords": ["girl", "girls", "dating", "date", "single", "crush", "romance", "romantic", "flirt", "couple", "mingle", "ladies", "women"]
    },
    "Friendship & Chatting": {
        "priority": 95,
        "keywords": ["friendship", "friends", "friend", "chat", "chatting", "dosti", "yaar", "hangout", "social", "talk", "masti", "adda", "meet"]
    },
    "Adult & 18+": {
        "priority": 92,
        "keywords": ["adult", "18+", "nsfw", "hot", "sexy", "mature", "bold", "desire"]
    },
    "Gaming": {
        "priority": 65,
        "keywords": ["game", "gaming", "pubg", "free fire", "ff", "bgmi", "cod", "ludo", "minecraft", "esports", "player"]
    },
    "Online Earning": {
        "priority": 65,
        "keywords": ["earn", "earning", "crypto", "binance", "usdt", "trading", "forex", "money", "airdrop", "invest", "income"]
    },
    "Jobs & Career": {
        "priority": 60,
        "keywords": ["job", "jobs", "hiring", "vacancy", "career", "work", "freelance", "rozgar", "interview", "remote"]
    },
    "Education & Study": {
        "priority": 55,
        "keywords": ["study", "education", "exam", "notes", "pdf", "student", "university", "college", "school", "course", "test"]
    },
    "Tech & AI": {
        "priority": 55,
        "keywords": ["tech", "ai", "coding", "python", "html", "programming", "software", "android", "apk", "app", "web", "seo"]
    },
    "Entertainment & Shayari": {
        "priority": 65,
        "keywords": ["status", "shayari", "poetry", "funny", "memes", "movie", "movies", "music", "song", "video", "reels", "drama"]
    },
    "Business & Shopping": {
        "priority": 60,
        "keywords": ["shop", "shopping", "wholesale", "sale", "deal", "offer", "business", "store", "reseller", "market", "buy"]
    },
    "General & All Mix": {
        "priority": 50,
        "keywords": []
    }
}

# ────────────────────────────────────────────────
# ANTI-BLOCK HEADERS & DELAY
# ────────────────────────────────────────────────

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:124.0) Gecko/20100101 Firefox/124.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_4) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Safari/605.1.15",
]

def get_headers():
    return {
        "User-Agent": random.choice(USER_AGENTS),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9,pt-BR;q=0.8",
        "Accept-Encoding": "gzip, deflate",
        "Connection": "keep-alive",
        "DNT": "1",
    }

def delay(min_s=1.5, max_s=3.5):
    time.sleep(random.uniform(min_s, max_s))

# ────────────────────────────────────────────────
# HELPERS & NAME / CATEGORY LOGIC
# ────────────────────────────────────────────────

def clean_group_name(raw_name, fallback=""):
    cleaned = html_lib.unescape(str(raw_name or "")).strip()
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned if cleaned else fallback

def detect_category_from_name(group_name):
    name_text = (group_name or "").lower()
    if any(w in name_text for w in ["girl", "girls", "dating", "date", "single", "crush", "romance", "flirt", "ladies", "women"]):
        return "Girls & Dating Chat"
    if any(w in name_text for w in ["adult", "18+", "nsfw", "hot", "sexy", "mature", "bold"]):
        return "Adult & 18+"
    if any(w in name_text for w in ["friendship", "friends", "friend", "chat", "chatting", "dosti", "yaar", "hangout", "social", "mingle"]):
        return "Friendship & Chatting"
    for cat_name, cat_data in CATEGORIES.items():
        if cat_name in {"Girls & Dating Chat", "Friendship & Chatting", "Adult & 18+", "General & All Mix"}:
            continue
        if any(kw in name_text for kw in cat_data["keywords"]):
            return cat_name
    return "General & All Mix"

def is_valid_whatsapp_url(url):
    return bool(re.fullmatch(r"https?://chat\.whatsapp\.com/[A-Za-z0-9]{10,28}", (url or "").strip()))

def extract_invite_code(invite_url):
    m = re.search(r"https?://chat\.whatsapp\.com/([A-Za-z0-9]{10,28})", (invite_url or "").strip())
    return m.group(1) if m else ""

def normalize_wa_link(raw_link):
    code = extract_invite_code(raw_link)
    return f"https://chat.whatsapp.com/{code}" if code else ""

def extrair_links_whatsapp(raw_text):
    if not raw_text:
        return []
    padrao = r"https?://chat\.whatsapp\.com/([A-Za-z0-9]{10,28})"
    codes = re.findall(padrao, urllib.parse.unquote(str(raw_text)), flags=re.IGNORECASE)
    return list(dict.fromkeys(f"https://chat.whatsapp.com/{c}" for c in codes))

def load_seed_links():
    if not os.path.exists(SEED_LINKS_FILE):
        return []
    try:
        with open(SEED_LINKS_FILE, "r", encoding="utf-8") as f:
            links = extrair_links_whatsapp(f.read())
        print(f"  [Seed File '{SEED_LINKS_FILE}'] -> {len(links)} links found")
        return links
    except Exception as e:
        print(f"  [Seed File Error] {e}")
        return []

def load_existing_groups():
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data if isinstance(data, list) else []
        except Exception:
            return []
    return []

def save_groups(groups):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(groups[:MAX_TOTAL_GROUPS], f, ensure_ascii=False, indent=2)

# ────────────────────────────────────────────────
# CLOUDFLARE WORKER API VERIFICATION
# ────────────────────────────────────────────────

def check_active_via_api(invite_url, fallback_label=""):
    clean_url = normalize_wa_link(invite_url)
    fallback_clean = clean_group_name(fallback_label, "")
    if not is_valid_whatsapp_url(clean_url) or not WA_VERIFY_API_URL:
        return False, ""

    code = extract_invite_code(clean_url)
    default_name = fallback_clean or f"Group {code[:8]}"

    if "{url}" in WA_VERIFY_API_URL or "{code}" in WA_VERIFY_API_URL:
        endpoint = (
            WA_VERIFY_API_URL.replace("{url}", urllib.parse.quote(clean_url, safe=""))
            .replace("{code}", urllib.parse.quote(code, safe=""))
        )
    else:
        sep = "&" if "?" in WA_VERIFY_API_URL else "?"
        endpoint = f"{WA_VERIFY_API_URL}{sep}url={urllib.parse.quote(clean_url, safe='')}"

    req_headers = {
        "User-Agent": random.choice(USER_AGENTS),
        "Accept": "application/json,text/plain,*/*",
    }
    if WA_VERIFY_API_KEY:
        req_headers["Authorization"] = f"Bearer {WA_VERIFY_API_KEY}"
        req_headers["X-API-Key"] = WA_VERIFY_API_KEY

    try:
        resp = requests.get(endpoint, headers=req_headers, timeout=12)
        if resp.status_code != 200:
            return False, ""
        raw = (resp.text or "").strip()
        if not raw:
            return False, ""

        try:
            data = resp.json()
        except Exception:
            is_live = raw.lower() in {"true", "active", "live", "valid", "ok", "1"}
            return is_live, default_name

        if isinstance(data, dict):
            payload = data.get("data") if isinstance(data.get("data"), dict) else data
            status_val = str(payload.get("status", data.get("status", ""))).lower().strip()
            active_flag = (
                payload.get("active") is True
                or payload.get("is_active") is True
                or payload.get("valid") is True
                or payload.get("live") is True
                or status_val in {"active", "live", "valid", "approved", "ok", "true"}
            )
            if not active_flag:
                return False, ""
            raw_api_name = payload.get("name") or payload.get("group_name") or default_name
            api_name = clean_group_name(raw_api_name, default_name)
            return True, api_name
        return False, ""
    except Exception as e:
        print(f"API error for {clean_url}: {e}")
        return False, ""

# ────────────────────────────────────────────────
# APIFY DATASET SOURCE
# ────────────────────────────────────────────────

def scrape_apify_dataset():
    if not APIFY_TOKEN or not APIFY_DATASET_ID:
        print("  [Apify] APIFY_TOKEN یا APIFY_DATASET_ID سیٹ نہیں ہے، اسکیپ کر رہے ہیں۔")
        return []

    print(f"  [Apify Dataset] '{APIFY_DATASET_ID}'")
    links = []
    try:
        endpoint = f"https://api.apify.com/v2/datasets/{urllib.parse.quote(APIFY_DATASET_ID)}/items"
        params = {"token": APIFY_TOKEN, "clean": "true"}
        resp = requests.get(endpoint, params=params, timeout=20)
        if resp.status_code == 200:
            links.extend(extrair_links_whatsapp(resp.text))
        else:
            print(f"    Apify status: {resp.status_code}")
    except Exception as e:
        print(f"    Apify error: {e}")

    unique_links = list(dict.fromkeys(links))
    print(f"    -> {len(unique_links)} links from Apify")
    return unique_links

# ────────────────────────────────────────────────
# SCRAPER SOURCES
# ────────────────────────────────────────────────

def scrape_gruposwhats(query):
    print(f"  [gruposwhats.app] '{query}'")
    links = []
    try:
        url = f"https://gruposwhats.app/?s={quote_plus(query)}"
        r = requests.get(url, headers=get_headers(), timeout=15)
        links.extend(extrair_links_whatsapp(r.text))

        soup = BeautifulSoup(r.text, "html.parser")
        cards = soup.find_all("a", href=re.compile(r"/group/\d+"))
        for card in cards[:10]:
            grupo_url = urljoin("https://gruposwhats.app", card["href"])
            try:
                delay(1, 2.5)
                rg = requests.get(grupo_url, headers=get_headers(), timeout=12)
                links.extend(extrair_links_whatsapp(rg.text))
            except Exception:
                pass
    except Exception as e:
        print(f"    Erro: {e}")
    unique_links = list(dict.fromkeys(links))
    print(f"    -> {len(unique_links)} links encontrados")
    return unique_links

def scrape_gruposdezap(query):
    print(f"  [gruposdezap.com] '{query}'")
    links = []
    try:
        slug = re.sub(r"[^a-z0-9]+", "-", query.lower()).strip("-")
        urls_tentar = [
            f"https://gruposdezap.com/grupos-whats/{slug}/",
            f"https://gruposdezap.com/?s={quote_plus(query)}",
        ]
        for url in urls_tentar:
            try:
                r = requests.get(url, headers=get_headers(), timeout=15)
                links.extend(extrair_links_whatsapp(r.text))
                delay(1, 2)
            except Exception:
                pass
    except Exception as e:
        print(f"    Erro: {e}")
    unique_links = list(dict.fromkeys(links))
    print(f"    -> {len(unique_links)} links encontrados")
    return unique_links

def scrape_gruposbrasil(query):
    print(f"  [gruposbrasil.com.br] '{query}'")
    links = []
    try:
        url = f"https://gruposbrasil.com.br/?s={quote_plus(query)}"
        r = requests.get(url, headers=get_headers(), timeout=15)
        links.extend(extrair_links_whatsapp(r.text))
    except Exception as e:
        print(f"    Erro: {e}")
    unique_links = list(dict.fromkeys(links))
    print(f"    -> {len(unique_links)} links encontrados")
    return unique_links

def unwrap_ddg_url(href):
    if "uddg=" in href:
        m = re.search(r"uddg=([^&]+)", href)
        if m:
            return urllib.parse.unquote(m.group(1))
    return href

def scrape_duckduckgo(query):
    print(f"  [DuckDuckGo] '{query}'")
    links = []
    try:
        url = f"https://html.duckduckgo.com/html/?q={quote_plus(query + ' chat.whatsapp.com')}"
        r = requests.get(url, headers=get_headers(), timeout=15)
        links.extend(extrair_links_whatsapp(r.text))

        soup = BeautifulSoup(r.text, "html.parser")
        result_urls = []
        for a in soup.find_all("a", href=True):
            href = unwrap_ddg_url(a["href"].strip())
            if "chat.whatsapp.com" in href:
                links.extend(extrair_links_whatsapp(href))
            elif href.startswith("http") and any(site in href.lower() for site in [
                "gruposwhats", "gruposdezap", "gruposbrasil",
                "wagrupos", "grupodewhats", "wgrupos", "grupear", "gruposwats",
            ]):
                if href not in result_urls:
                    result_urls.append(href)

        for page_url in result_urls[:4]:
            try:
                delay(1, 2)
                rp = requests.get(page_url, headers=get_headers(), timeout=12)
                links.extend(extrair_links_whatsapp(rp.text))
            except Exception:
                pass
    except Exception as e:
        print(f"    Erro: {e}")
    unique_links = list(dict.fromkeys(links))
    print(f"    -> {len(unique_links)} links encontrados")
    return unique_links

def compute_score(item):
    cat = item.get("category", "General & All Mix")
    return CATEGORIES.get(cat, {}).get("priority", 50)

def sort_groups(groups):
    return sorted(
        groups,
        key=lambda g: (compute_score(g), g.get("added_at", "")),
        reverse=True
    )

# ────────────────────────────────────────────────
# MAIN
# ────────────────────────────────────────────────

def main():
    print("=" * 60)
    print("SCRAPER GRUPOS WHATSAPP -> WORKER API + groups.json")
    print(f"Inicio: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)

    existing = load_existing_groups()
    active_existing = []
    seen_urls = set()

    for old_item in existing:
        if not isinstance(old_item, dict):
            continue
        norm_link = normalize_wa_link(old_item.get("link", ""))
        if not norm_link or norm_link in seen_urls:
            continue
        old_item["link"] = norm_link

        if CLEAN_OLD_DEAD_LINKS:
            is_live, api_name = check_active_via_api(norm_link, old_item.get("name", ""))
            if not is_live:
                print(f"[REMOVED VIA API] {norm_link}")
                continue
            final_name = clean_group_name(api_name, old_item.get("name", ""))
            old_item["name"] = final_name
            old_item["category"] = detect_category_from_name(final_name)
            old_item["status"] = "active"
            old_item["verified"] = True
            old_item["last_checked"] = datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")
        else:
            final_name = clean_group_name(old_item.get("name", ""), old_item.get("name", ""))
            old_item["name"] = final_name
            old_item["category"] = detect_category_from_name(final_name)

        active_existing.append(old_item)
        seen_urls.add(norm_link)

    candidate_links = []

    for raw_link in load_seed_links():
        norm_link = normalize_wa_link(raw_link)
        if norm_link and norm_link not in seen_urls and norm_link not in candidate_links:
            candidate_links.append(norm_link)

    for raw_link in scrape_apify_dataset():
        norm_link = normalize_wa_link(raw_link)
        if norm_link and norm_link not in seen_urls and norm_link not in candidate_links:
            candidate_links.append(norm_link)

    for query in SITE_QUERIES:
        for fn in (scrape_gruposwhats, scrape_gruposdezap, scrape_gruposbrasil):
            for raw_link in fn(query):
                norm_link = normalize_wa_link(raw_link)
                if norm_link and norm_link not in seen_urls and norm_link not in candidate_links:
                    candidate_links.append(norm_link)
            delay(1.5, 3)

    for query in SEARCH_QUERIES:
        for raw_link in scrape_duckduckgo(query):
            norm_link = normalize_wa_link(raw_link)
            if norm_link and norm_link not in seen_urls and norm_link not in candidate_links:
                candidate_links.append(norm_link)
        delay(2, 4)

    print(f"\nTotal new candidate links found: {len(candidate_links)}")

    new_groups = []
    now_str = datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")

    for link in candidate_links:
        if len(new_groups) >= MAX_NEW_PER_RUN:
            break
        if link in seen_urls:
            continue

        is_live, api_name = check_active_via_api(link, "")
        if not is_live:
            continue

        final_name = clean_group_name(api_name, f"Group {extract_invite_code(link)[:8]}")
        final_category = detect_category_from_name(final_name)

        item = {
            "name": final_name,
            "description": "",
            "link": link,
            "status": "active",
            "verified": True,
            "source_type": "Auto Fetch",
            "category": final_category,
            "added_at": now_str,
            "last_checked": now_str
        }
        new_groups.append(item)
        seen_urls.add(link)
        print(f"[SAVED | {final_category}] {final_name} -> {link}")
        delay(0.5, 1.2)

    combined = sort_groups(active_existing + new_groups)
    save_groups(combined)
    print(f"\nNew groups added: {len(new_groups)}")
    print(f"Total saved groups in {DATA_FILE}: {len(combined[:MAX_TOTAL_GROUPS])}")
    print("=" * 60)

if __name__ == "__main__":
    main()
