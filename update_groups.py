import html as html_lib
import json
import os
import re
import urllib.parse
import urllib.request
from datetime import datetime
from bs4 import BeautifulSoup

DATA_FILE = "groups.json"
MAX_NEW_PER_RUN = 50
MAX_TOTAL_GROUPS = 600
CLEAN_OLD_DEAD_LINKS = True

DEFAULT_WORKER_API = "https://whattsapgrouplinks.mf3767189.workers.dev/?url={url}"
WA_VERIFY_API_URL = (os.environ.get("WA_VERIFY_API_URL") or DEFAULT_WORKER_API).strip()
WA_VERIFY_API_KEY = os.environ.get("WA_VERIFY_API_KEY", "").strip()

# بغیر کسی کی ورڈ کے جن صفحات سے لنکس اٹھانے ہیں
SOURCE_URLS = [
    "https://html.duckduckgo.com/html/?q=chat.whatsapp.com",
    "https://api.github.com/search/code?q=chat.whatsapp.com&per_page=30",
    "https://www.shareyourgroup.com/",
    "https://groupizo.com/",
    "https://groupsgyani.org/",
    "https://wath.app/"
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

HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept-Language": "en-US,en;q=0.9"
}

def clean_group_name(raw_name, fallback=""):
    cleaned = html_lib.unescape(str(raw_name or "")).strip()
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned if cleaned else fallback

def detect_category_from_name(group_name):
    name_text = (group_name or "").lower()
    if any(w in name_text for w in ["girl", "dating", "date", "single", "crush", "romance", "flirt", "ladies", "women"]):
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

def is_valid_whatsapp_url(url):
    return bool(re.fullmatch(r"https://chat\.whatsapp\.com/[A-Za-z0-9]{20,24}", (url or "").strip()))

def extract_invite_code(invite_url):
    m = re.search(r"https://chat\.whatsapp\.com/([A-Za-z0-9]{20,24})", (invite_url or "").strip())
    return m.group(1) if m else ""

def check_active_via_api(invite_url, fallback_label=""):
    clean_url = (invite_url or "").strip()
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

    req_headers = dict(HEADERS)
    if WA_VERIFY_API_KEY:
        req_headers["Authorization"] = f"Bearer {WA_VERIFY_API_KEY}"
        req_headers["X-API-Key"] = WA_VERIFY_API_KEY

    try:
        req = urllib.request.Request(endpoint, headers=req_headers)
        with urllib.request.urlopen(req, timeout=10) as resp:
            if getattr(resp, "status", 200) != 200:
                return False, ""
            raw = resp.read().decode("utf-8", errors="ignore").strip()
            if not raw:
                return False, ""
            try:
                data = json.loads(raw)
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

def fetch_page_html(url):
    try:
        req = urllib.request.Request(url, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=12) as response:
            html = response.read().decode("utf-8", errors="ignore")
            print(f"Fetched {url} -> {len(html)} chars")
            return html
    except Exception as e:
        print(f"Error fetching {url}: {e}")
        return ""

def unwrap_ddg_url(href):
    if "uddg=" in href:
        m = re.search(r"uddg=([^&]+)", href)
        if m:
            return urllib.parse.unquote(m.group(1))
    return href

def extract_all_wa_links(html, base_url="", source_label="", max_subpages=6):
    found = []
    if not html:
        return found

    decoded_html = urllib.parse.unquote(html)
    soup = BeautifulSoup(decoded_html, "html.parser")
    secondary_pages = []

    for a_tag in soup.find_all("a", href=True):
        raw_href = unwrap_ddg_url(a_tag["href"].strip())
        href = urllib.parse.urljoin(base_url, raw_href) if base_url else raw_href
        if href.startswith("http") and "chat.whatsapp.com" not in href:
            if not any(skip in href.lower() for skip in ["duckduckgo.com", "google.com", "whatsapp.com", "youtube.com", "instagram.com", "twitter.com", "x.com"]):
                if href not in secondary_pages:
                    secondary_pages.append(href)

    def scan_links(block_html):
        for match in re.finditer(r"https://chat\.whatsapp\.com/[A-Za-z0-9]{20,24}", block_html):
            link = match.group(0)
            if link not in found:
                found.append(link)

    scan_links(decoded_html)
    for sub_url in secondary_pages[:max_subpages]:
        sub_html = fetch_page_html(sub_url)
        if sub_html:
            scan_links(urllib.parse.unquote(sub_html))

    print(f"Extracted {len(found)} WA links from {source_label}")
    return found

def compute_score(item):
    cat = item.get("category", "General & All Mix")
    return CATEGORIES.get(cat, {}).get("priority", 50)

def sort_groups(groups):
    return sorted(
        groups,
        key=lambda g: (compute_score(g), g.get("added_at", "")),
        reverse=True
    )

def main():
    existing = load_existing_groups()
    active_existing = []
    seen_urls = set()

    for old_item in existing:
        if not isinstance(old_item, dict):
            continue
        link = old_item.get("link", "")
        if not link or link in seen_urls:
            continue
        if CLEAN_OLD_DEAD_LINKS:
            is_live, api_name = check_active_via_api(link, old_item.get("name", ""))
            if not is_live:
                print(f"[REMOVED VIA API] {link}")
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
        seen_urls.add(link)

    candidate_links = []
    for src_url in SOURCE_URLS:
        src_url = src_url.strip()
        if not src_url:
            continue
        html = fetch_page_html(src_url)
        for link in extract_all_wa_links(html, base_url=src_url, source_label=src_url, max_subpages=6):
            if link not in seen_urls and link not in candidate_links:
                candidate_links.append(link)

    print(f"Total new candidate links found: {len(candidate_links)}")

    new_groups = []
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
            "added_at": datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC"),
            "last_checked": datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")
        }
        new_groups.append(item)
        seen_urls.add(link)
        print(f"[SAVED | {final_category}] {final_name} -> {link}")

    combined = sort_groups(active_existing + new_groups)
    save_groups(combined)
    print(f"Total saved groups: {len(combined[:MAX_TOTAL_GROUPS])}")

if __name__ == "__main__":
    main()
