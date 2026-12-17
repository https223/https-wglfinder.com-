import json
import os
import re
import urllib.parse
import urllib.request
from datetime import datetime
from bs4 import BeautifulSoup

DATA_FILE = "groups.json"
MAX_NEW_PER_RUN = 40
TARGET_PRIORITY_NEW_MIN = 20
TARGET_PRIORITY_NEW_MAX = 25
MAX_TOTAL_GROUPS = 600
CLEAN_OLD_DEAD_LINKS = True
STRICT_PRIORITY_FIRST = False

DEFAULT_WORKER_API = "https://whattsapgrouplinks.mf3767189.workers.dev/?url={url}"
WA_VERIFY_API_URL = (os.environ.get("WA_VERIFY_API_URL") or DEFAULT_WORKER_API).strip()
WA_VERIFY_API_KEY = os.environ.get("WA_VERIFY_API_KEY", "").strip()

OPEN_SOURCES = [
    # Facebook sources
    "https://mbasic.facebook.com/public/whatsapp-group-links",
    "https://mbasic.facebook.com/public/girls-whatsapp-group",
    "https://mbasic.facebook.com/public/dating-whatsapp-group",
    "https://mbasic.facebook.com/public/friendship-whatsapp-group",
    "https://mbasic.facebook.com/public/chat-whatsapp-group",
    "https://m.facebook.com/search/posts/?q=chat.whatsapp.com",
    "https://m.facebook.com/search/posts/?q=chat.whatsapp.com%20girls",
    "https://m.facebook.com/search/posts/?q=chat.whatsapp.com%20friendship",

    # Pinterest sources
    "https://www.pinterest.com/search/pins/?q=chat.whatsapp.com",
    "https://www.pinterest.com/search/pins/?q=whatsapp%20group%20link",
    "https://www.pinterest.com/search/pins/?q=girls%20whatsapp%20group%20link",
    "https://www.pinterest.com/search/pins/?q=friendship%20whatsapp%20group",
    "https://www.pinterest.com/search/pins/?q=dating%20whatsapp%20group",

    # GitHub, Reddit, Pastebin & Directories
    "https://api.github.com/search/code?q=%22chat.whatsapp.com%22&per_page=30",
    "https://www.reddit.com/search/?q=chat.whatsapp.com&sort=new",
    "https://www.reddit.com/r/whatsapp/search/?q=chat.whatsapp.com&restrict_sr=on&sort=new",
    "https://www.reddit.com/r/WhatsAppGroupLinks/new/",
    "https://www.reddit.com/r/whatsappgroups/new/",
    "https://pastebin.com/archive",
    "https://www.shareyourgroup.com/",
    "https://groupizo.com/",
    "https://groupsgyani.org/",
    "https://wath.app/"
]

PRIORITY_CATEGORIES = {
    "Girls & Dating Chat",
    "Friendship & Chatting",
    "Adult & 18+"
}

PRIORITY_TERMS = [
    "girl", "girls", "dating", "date", "chat", "chatting",
    "friendship", "friends", "friend", "dosti", "yaar",
    "adult", "18+", "nsfw", "hot", "sexy", "mature", "bold",
    "single", "crush", "romance", "romantic", "flirt", "couple",
    "mingle", "ladies", "women", "hangout", "social"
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
        "priority": 55,
        "keywords": ["game", "gaming", "pubg", "free fire", "ff", "bgmi", "cod", "ludo", "minecraft", "esports", "player"]
    },
    "Online Earning": {
        "priority": 55,
        "keywords": ["earn", "earning", "crypto", "binance", "usdt", "trading", "forex", "money", "airdrop", "invest", "income"]
    },
    "Jobs & Career": {
        "priority": 50,
        "keywords": ["job", "jobs", "hiring", "vacancy", "career", "work", "freelance", "rozgar", "interview", "remote"]
    },
    "Education & Study": {
        "priority": 45,
        "keywords": ["study", "education", "exam", "notes", "pdf", "student", "university", "college", "school", "course", "test"]
    },
    "Tech & AI": {
        "priority": 45,
        "keywords": ["tech", "ai", "coding", "python", "html", "programming", "software", "android", "apk", "app", "web", "seo"]
    },
    "Entertainment & Shayari": {
        "priority": 60,
        "keywords": ["status", "shayari", "poetry", "funny", "memes", "movie", "movies", "music", "song", "video", "reels", "drama"]
    },
    "Business & Shopping": {
        "priority": 50,
        "keywords": ["shop", "shopping", "wholesale", "sale", "deal", "offer", "business", "store", "reseller", "market", "buy"]
    },
    "General & All Mix": {
        "priority": 65,
        "keywords": ["mix", "all", "join", "welcome", "public", "world", "pakistan", "india", "daily", "updates"]
    }
}

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Linux; Android 13; Mobile) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36",
    "Accept-Language": "en-US,en;q=0.9"
}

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
    if not is_valid_whatsapp_url(clean_url) or not WA_VERIFY_API_URL:
        return False, ""

    code = extract_invite_code(clean_url)
    if "{url}" in WA_VERIFY_API_URL or "{code}" in WA_VERIFY_API_URL:
        endpoint = (
            WA_VERIFY_API_URL.replace("{url}", urllib.parse.quote(clean_url))
            .replace("{code}", urllib.parse.quote(code))
        )
    else:
        sep = "&" if "?" in WA_VERIFY_API_URL else "?"
        endpoint = f"{WA_VERIFY_API_URL}{sep}url={urllib.parse.quote(clean_url)}"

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
                return is_live, (fallback_label or f"Group {code[:8]}")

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
                api_name = str(payload.get("name") or payload.get("group_name") or fallback_label or f"Group {code[:8]}").strip()
                return True, api_name
            return False, ""
    except Exception as e:
        print(f"API error for {clean_url}: {e}")
        return False, ""

def has_priority_match(full_text):
    text = (full_text or "").lower()
    return any(term in text for term in PRIORITY_TERMS)

def detect_category(full_text, fallback_category):
    text = (full_text or "").lower()
    if any(w in text for w in ["girl", "dating", "date ", "single", "crush", "romance", "flirt", "ladies", "women"]):
        return "Girls & Dating Chat"
    if any(w in text for w in ["adult", "18+", "nsfw", "hot", "sexy", "mature", "bold"]):
        return "Adult & 18+"
    if any(w in text for w in ["friendship", "friends", "friend", "chat", "chatting", "dosti", "yaar", "hangout", "social", "mingle"]):
        return "Friendship & Chatting"
    for cat_name, cat_data in CATEGORIES.items():
        if cat_name in PRIORITY_CATEGORIES:
            continue
        if any(kw in text for kw in cat_data["keywords"]):
            return cat_name
    return fallback_category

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

def detect_source_type(url):
    u = (url or "").lower()
    if "facebook.com" in u:
        return "Facebook"
    if "pinterest.com" in u:
        return "Pinterest"
    if "github.com" in u:
        return "GitHub"
    if "reddit.com" in u:
        return "Reddit"
    if "pastebin.com" in u:
        return "Pastebin"
    return "Web Directory"

def extract_wa_links_from_html(html, base_url="", source_label="", deep_crawl=True, max_subpages=6):
    found = []
    if not html:
        return found
    decoded_html = urllib.parse.unquote(html)
    soup = BeautifulSoup(decoded_html, "html.parser")
    page_text = soup.get_text(" ", strip=True)
    secondary_pages = []

    if deep_crawl:
        for a_tag in soup.find_all("a", href=True):
            href = urllib.parse.urljoin(base_url, a_tag["href"].strip()) if base_url else a_tag["href"].strip()
            if href.startswith("http") and "chat.whatsapp.com" not in href:
                if not any(skip in href.lower() for skip in ["google.com", "whatsapp.com", "youtube.com", "instagram.com", "twitter.com", "x.com"]):
                    if href not in secondary_pages:
                        secondary_pages.append(href)

    def scan_text_block(block_html, label):
        for match in re.finditer(r"https://chat\.whatsapp\.com/[A-Za-z0-9]{20,24}", block_html):
            link = match.group(0)
            start = max(0, match.start() - 250)
            end = min(len(block_html), match.end() + 250)
            snippet = BeautifulSoup(block_html[start:end], "html.parser").get_text(" ", strip=True)
            found.append((link, f"{label} {snippet} {page_text[:400]}"))

    scan_text_block(decoded_html, source_label)
    for sub_url in secondary_pages[:max_subpages]:
        sub_html = fetch_page_html(sub_url)
        if sub_html:
            scan_text_block(urllib.parse.unquote(sub_html), f"{source_label} {sub_url}")
    print(f"Extracted {len(found)} WA links from {source_label}")
    return found

def compute_top_score(item):
    blob = " ".join([
        item.get("name", ""),
        item.get("description", ""),
        item.get("context_text", ""),
        item.get("category", ""),
        item.get("source_type", "")
    ]).lower()
    cat = item.get("category", "")
    score = 0
    if cat == "Girls & Dating Chat":
        score += 900
    elif cat == "Friendship & Chatting":
        score += 850
    elif cat == "Adult & 18+":
        score += 800
    for term in PRIORITY_TERMS:
        if term in blob:
            score += 40
    score += CATEGORIES.get(cat, {}).get("priority", 20)
    return score

def sort_groups_top_priority(groups):
    def rank_key(item):
        is_prio = 1 if (item.get("category") in PRIORITY_CATEGORIES or item.get("top_featured") or has_priority_match(f"{item.get('name','')} {item.get('description','')} {item.get('context_text','')}")) else 0
        return (is_prio, item.get("top_score", 0), item.get("added_at", ""))
    return sorted(groups, key=rank_key, reverse=True)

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
            if api_name:
                old_item["name"] = api_name
            old_item["status"] = "active"
            old_item["verified"] = True
            old_item["last_checked"] = datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")
        old_item["top_score"] = compute_top_score(old_item)
        active_existing.append(old_item)
        seen_urls.add(link)

    priority_candidates = []
    other_candidates = []

    for src_url in OPEN_SOURCES:
        src_url = src_url.strip()
        if not src_url:
            continue
        src_type = detect_source_type(src_url)
        html = fetch_page_html(src_url)
        for link, ctx in extract_wa_links_from_html(html, base_url=src_url, source_label=f"{src_type} {src_url}", deep_crawl=True, max_subpages=6):
            if has_priority_match(ctx):
                priority_candidates.append((link, ctx, "Friendship & Chatting", src_type))
            else:
                other_candidates.append((link, ctx, "General & All Mix", src_type))

    print(f"Candidates -> priority: {len(priority_candidates)}, other: {len(other_candidates)}")

    new_priority_groups = []
    new_other_groups = []

    for link, context_text, default_cat, src_type in priority_candidates:
        if len(new_priority_groups) >= TARGET_PRIORITY_NEW_MAX:
            break
        if link in seen_urls:
            continue
        is_live, api_name = check_active_via_api(link, default_cat)
        if not is_live:
            continue
        full_blob = f"{api_name} {context_text}"
        final_category = detect_category(full_blob, default_cat)
        is_prio = (final_category in PRIORITY_CATEGORIES) or has_priority_match(full_blob)
        item = {
            "name": api_name,
            "description": "",
            "context_text": context_text[:300],
            "link": link,
            "status": "active",
            "verified": True,
            "source_type": src_type,
            "category": final_category if is_prio else default_cat,
            "top_featured": True,
            "added_at": datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC"),
            "last_checked": datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")
        }
        item["top_score"] = compute_top_score(item)
        if is_prio:
            new_priority_groups.append(item)
            seen_urls.add(link)
            print(f"[API LIVE PRIO | {src_type} | {item['category']}] {link}")
        elif not STRICT_PRIORITY_FIRST:
            new_other_groups.append(item)
            seen_urls.add(link)

    for link, context_text, default_cat, src_type in other_candidates:
        if len(new_priority_groups) + len(new_other_groups) >= MAX_NEW_PER_RUN:
            break
        if link in seen_urls:
            continue
        is_live, api_name = check_active_via_api(link, default_cat)
        if not is_live:
            continue
        full_blob = f"{api_name} {context_text}"
        final_category = detect_category(full_blob, default_cat)
        item = {
            "name": api_name,
            "description": "",
            "context_text": context_text[:300],
            "link": link,
            "status": "active",
            "verified": True,
            "source_type": src_type,
            "category": final_category,
            "top_featured": final_category in PRIORITY_CATEGORIES,
            "added_at": datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC"),
            "last_checked": datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")
        }
        item["top_score"] = compute_top_score(item)
        new_other_groups.append(item)
        seen_urls.add(link)
        print(f"[API LIVE OTHER | {src_type} | {item['category']}] {link}")

    combined = sort_groups_top_priority(active_existing + new_priority_groups + new_other_groups)
    save_groups(combined)
    print(f"Total saved groups: {len(combined[:MAX_TOTAL_GROUPS])}")

if __name__ == "__main__":
    main()
