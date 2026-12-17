import json
import os
import re
import urllib.parse
import urllib.request
from bs4 import BeautifulSoup
from datetime import datetime

DATA_FILE = "groups.json"
MAX_NEW_PER_RUN = 35
TARGET_PRIORITY_NEW_MIN = 18
TARGET_PRIORITY_NEW_MAX = 22
MAX_GROUPS_PER_CATEGORY = 80
MAX_TOTAL_GROUPS = 600
CLEAN_OLD_DEAD_LINKS = True
STRICT_PRIORITY_FIRST = True

DEFAULT_WORKER_API = "https://whattsapgrouplinks.mf3767189.workers.dev/?url={url}"
WA_VERIFY_API_URL = (os.environ.get("WA_VERIFY_API_URL") or DEFAULT_WORKER_API).strip()
WA_VERIFY_API_KEY = os.environ.get("WA_VERIFY_API_KEY", "").strip()

CUSTOM_SITES = [
    "https://www.shareyourgroup.com/",
    "https://groupizo.com/",
    "https://groupsgyani.org/",
    "https://wath.app/"
]

BLOGSPOT_FB_AND_DIRECTORIES = [
    "https://www.google.com/search?q=site:blogspot.com+%22chat.whatsapp.com%22&tbs=qdr:w",
    "https://www.google.com/search?q=site:blogspot.com+%22chat.whatsapp.com%22+%22girls%22+OR+%22dating%22&tbs=qdr:w",
    "https://www.google.com/search?q=site:blogspot.com+%22chat.whatsapp.com%22+%22friendship%22+OR+%22chat%22&tbs=qdr:w",
    "https://www.google.com/search?q=site:blogspot.com+%22chat.whatsapp.com%22+%22adult%22+OR+%2218%2B%22&tbs=qdr:w",
    "https://www.google.com/search?q=site:blogspot.com+%22chat.whatsapp.com%22+%22jobs%22+OR+%22gaming%22+OR+%22earning%22&tbs=qdr:w",
    "https://mbasic.facebook.com/public/whatsapp-group-links",
    "https://mbasic.facebook.com/public/girls-whatsapp-group",
    "https://mbasic.facebook.com/public/dating-whatsapp-group",
    "https://mbasic.facebook.com/public/friendship-whatsapp-group",
    "https://mbasic.facebook.com/public/chat-whatsapp-group",
    "https://mbasic.facebook.com/public/adult-whatsapp-group",
    "https://m.facebook.com/search/posts/?q=chat.whatsapp.com%20girls",
    "https://m.facebook.com/search/posts/?q=chat.whatsapp.com%20dating",
    "https://m.facebook.com/search/posts/?q=chat.whatsapp.com%20friendship",
    "https://m.facebook.com/search/posts/?q=chat.whatsapp.com%20chat",
    "https://m.facebook.com/search/posts/?q=chat.whatsapp.com%20adult",
    "https://www.google.com/search?q=site:facebook.com+%22chat.whatsapp.com%22&tbs=qdr:w",
    "https://www.google.com/search?q=site:facebook.com+%22chat.whatsapp.com%22+%22girls%22+OR+%22dating%22&tbs=qdr:w",
    "https://www.google.com/search?q=site:facebook.com+%22chat.whatsapp.com%22+%22friendship%22+OR+%22chat%22&tbs=qdr:w",
    "https://www.google.com/search?q=site:facebook.com+%22chat.whatsapp.com%22+%22adult%22+OR+%2218%2B%22&tbs=qdr:w",
    "https://www.google.com/search?q=%22chat.whatsapp.com%22+%22whatsapp+group+links%22+%22directory%22&tbs=qdr:w",
    "https://www.google.com/search?q=%22chat.whatsapp.com%22+%22girls+whatsapp+group%22+OR+%22dating+group%22&tbs=qdr:w",
    "https://www.google.com/search?q=%22chat.whatsapp.com%22+%22friendship+group%22+OR+%22chat+group%22&tbs=qdr:w",
    "https://www.google.com/search?q=%22chat.whatsapp.com%22+%22adult+whatsapp+group%22&tbs=qdr:w",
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
        "keywords": [
            "girl", "girls", "dating", "date", "single", "crush",
            "romance", "romantic", "flirt", "couple", "mingle", "ladies", "women"
        ],
        "queries": [
            'site:chat.whatsapp.com "girls" OR "dating"',
            'site:chat.whatsapp.com "single girls" OR "girls dating"',
            '"chat.whatsapp.com" "girls" "dating"'
        ]
    },
    "Friendship & Chatting": {
        "priority": 95,
        "keywords": [
            "friendship", "friends", "friend", "chat", "chatting", "dosti",
            "yaar", "hangout", "social", "talk", "masti", "adda", "meet"
        ],
        "queries": [
            'site:chat.whatsapp.com "friendship" OR "chatting"',
            'site:chat.whatsapp.com "friends chat" OR "dosti"',
            '"chat.whatsapp.com" "friendship" OR "chat group"'
        ]
    },
    "Adult & 18+": {
        "priority": 92,
        "keywords": [
            "adult", "18+", "nsfw", "hot", "sexy", "mature", "bold", "desire"
        ],
        "queries": [
            'site:chat.whatsapp.com "adult" OR "18+"',
            '"chat.whatsapp.com" "adult" "group"'
        ]
    },
    "Gaming": {
        "priority": 55,
        "keywords": ["game", "gaming", "pubg", "free fire", "ff", "bgmi", "cod", "ludo", "minecraft", "esports", "player"],
        "queries": [
            'site:chat.whatsapp.com "gaming" OR "pubg" OR "free fire"'
        ]
    },
    "Online Earning": {
        "priority": 55,
        "keywords": ["earn", "earning", "crypto", "binance", "usdt", "trading", "forex", "money", "airdrop", "invest", "income"],
        "queries": [
            'site:chat.whatsapp.com "earning" OR "crypto" OR "trading"'
        ]
    },
    "Jobs & Career": {
        "priority": 50,
        "keywords": ["job", "jobs", "hiring", "vacancy", "career", "work", "freelance", "rozgar", "interview", "remote"],
        "queries": [
            'site:chat.whatsapp.com "jobs" OR "hiring" OR "vacancy"'
        ]
    },
    "Education & Study": {
        "priority": 45,
        "keywords": ["study", "education", "exam", "notes", "pdf", "student", "university", "college", "school", "course", "test"],
        "queries": [
            'site:chat.whatsapp.com "study" OR "notes" OR "exam"'
        ]
    },
    "Tech & AI": {
        "priority": 45,
        "keywords": ["tech", "ai", "coding", "python", "html", "programming", "software", "android", "apk", "app", "web", "seo"],
        "queries": [
            'site:chat.whatsapp.com "tech" OR "coding" OR "ai"'
        ]
    },
    "Entertainment & Shayari": {
        "priority": 60,
        "keywords": ["status", "shayari", "poetry", "funny", "memes", "movie", "movies", "music", "song", "video", "reels", "drama"],
        "queries": [
            'site:chat.whatsapp.com "shayari" OR "status" OR "funny"'
        ]
    },
    "Business & Shopping": {
        "priority": 50,
        "keywords": ["shop", "shopping", "wholesale", "sale", "deal", "offer", "business", "store", "reseller", "market", "buy"],
        "queries": [
            'site:chat.whatsapp.com "wholesale" OR "shopping" OR "deals"'
        ]
    },
    "General & All Mix": {
        "priority": 65,
        "keywords": ["mix", "all", "join", "welcome", "public", "world", "pakistan", "india", "daily", "updates"],
        "queries": [
            'site:chat.whatsapp.com "join" OR "welcome"'
        ]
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

def build_google_search_url(query):
    encoded = urllib.parse.quote(query)
    return f"https://www.google.com/search?q={encoded}&tbs=qdr:w"

def is_valid_whatsapp_url(url):
    return bool(re.fullmatch(r"https://chat\.whatsapp\.com/[A-Za-z0-9]{20,24}", (url or "").strip()))

def extract_invite_code(invite_url):
    m = re.search(r"https://chat\.whatsapp\.com/([A-Za-z0-9]{20,24})", (invite_url or "").strip())
    return m.group(1) if m else ""

def check_active_via_api(invite_url, fallback_label=""):
    """API-only active status check via Cloudflare Worker without inspecting page title text."""
    clean_url = (invite_url or "").strip()
    if not is_valid_whatsapp_url(clean_url):
        return False, ""
    if not WA_VERIFY_API_URL:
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
            status_code = getattr(resp, "status", 200)
            if status_code != 200:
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
    except Exception:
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
        for kw in cat_data["keywords"]:
            if kw in text:
                return cat_name
    return fallback_category

def fetch_page_html(url):
    try:
        req = urllib.request.Request(url, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=15) as response:
            return response.read().decode("utf-8", errors="ignore")
    except Exception as e:
        print(f"Error fetching {url}: {e}")
        return ""

def extract_wa_links_from_html(html, base_url="", source_label="", deep_crawl=True, max_subpages=12):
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
                if not any(skip in href.lower() for skip in ["google.com", "whatsapp.com", "youtube.com", "instagram.com", "twitter.com", "x.com", "facebook.com"]):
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
    cat_prio = CATEGORIES.get(cat, {}).get("priority", 20)
    score += cat_prio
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

    for custom_url in CUSTOM_SITES:
        custom_url = custom_url.strip()
        if not custom_url:
            continue
        html = fetch_page_html(custom_url)
        for link, ctx in extract_wa_links_from_html(html, base_url=custom_url, source_label=f"CustomSite {custom_url}", deep_crawl=True, max_subpages=15):
            if has_priority_match(ctx):
                priority_candidates.append((link, ctx, "Friendship & Chatting", "Custom Site"))
            else:
                other_candidates.append((link, ctx, "General & All Mix", "Custom Site"))

    priority_sources = [u for u in BLOGSPOT_FB_AND_DIRECTORIES if any(k in u.lower() for k in ["girl", "dating", "friendship", "chat", "adult", "18"])]
    general_sources = [u for u in BLOGSPOT_FB_AND_DIRECTORIES if u not in priority_sources]

    for src_url in priority_sources:
        html = fetch_page_html(src_url)
        src_tag = "Blogspot / Public / FB" if "blogspot" in src_url.lower() else "Public / FB / Directory"
        for link, ctx in extract_wa_links_from_html(html, base_url=src_url, source_label=f"Priority {src_url}", deep_crawl=True, max_subpages=10):
            priority_candidates.append((link, ctx, "Friendship & Chatting", src_tag))

    for cat_name in ["Girls & Dating Chat", "Friendship & Chatting", "Adult & 18+"]:
        for q in CATEGORIES[cat_name]["queries"]:
            g_url = build_google_search_url(q)
            html = fetch_page_html(g_url)
            for link, ctx in extract_wa_links_from_html(html, base_url=g_url, source_label=f"GooglePriority {cat_name}", deep_crawl=True, max_subpages=10):
                priority_candidates.append((link, ctx, cat_name, "Google Search"))

    for src_url in general_sources:
        html = fetch_page_html(src_url)
        src_tag = "Blogspot / Public / FB" if "blogspot" in src_url.lower() else "Public / FB / Directory"
        for link, ctx in extract_wa_links_from_html(html, base_url=src_url, source_label=f"General {src_url}", deep_crawl=True, max_subpages=10):
            other_candidates.append((link, ctx, "General & All Mix", src_tag))

    for cat_name, cat_data in CATEGORIES.items():
        if cat_name in PRIORITY_CATEGORIES:
            continue
        for q in cat_data["queries"]:
            g_url = build_google_search_url(q)
            html = fetch_page_html(g_url)
            for link, ctx in extract_wa_links_from_html(html, base_url=g_url, source_label=f"GoogleOther {cat_name}", deep_crawl=True, max_subpages=10):
                other_candidates.append((link, ctx, cat_name, "Google Search"))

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

    if len(new_priority_groups) < TARGET_PRIORITY_NEW_MIN:
        for link, context_text, default_cat, src_type in other_candidates:
            if len(new_priority_groups) >= TARGET_PRIORITY_NEW_MAX:
                break
            if link in seen_urls:
                continue
            is_live, api_name = check_active_via_api(link, "Friendship & Chatting")
            if not is_live:
                continue
            full_blob = f"{api_name} {context_text}"
            final_category = detect_category(full_blob, default_cat)
            if (final_category in PRIORITY_CATEGORIES) or has_priority_match(full_blob):
                item = {
                    "name": api_name,
                    "description": "",
                    "context_text": context_text[:300],
                    "link": link,
                    "status": "active",
                    "verified": True,
                    "source_type": src_type,
                    "category": final_category if final_category in PRIORITY_CATEGORIES else "Friendship & Chatting",
                    "top_featured": True,
                    "added_at": datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC"),
                    "last_checked": datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")
                }
                item["top_score"] = compute_top_score(item)
                new_priority_groups.append(item)
                seen_urls.add(link)
                print(f"[API EXTRA PRIO | {src_type} | {item['category']}] {link}")

    remaining_slots = MAX_NEW_PER_RUN - len(new_priority_groups)
    for link, context_text, default_cat, src_type in other_candidates:
        if len(new_other_groups) >= max(0, remaining_slots):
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
            "category": final_category,
            "top_featured": is_prio,
            "added_at": datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC"),
            "last_checked": datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")
        }
        item["top_score"] = compute_top_score(item)
        new_other_groups.append(item)
        seen_urls.add(link)
        print(f"[API LIVE OTHER | {src_type} | {final_category}] {link}")

    new_groups = (new_priority_groups + new_other_groups)[:MAX_NEW_PER_RUN]
    combined = new_groups + active_existing

    cat_counts = {}
    balanced = []
    for item in combined:
        cat = item.get("category", "General & All Mix")
        if cat_counts.get(cat, 0) < MAX_GROUPS_PER_CATEGORY:
            balanced.append(item)
            cat_counts[cat] = cat_counts.get(cat, 0) + 1

    sorted_groups = sort_groups_top_priority(balanced)[:MAX_TOTAL_GROUPS]

    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(sorted_groups, f, indent=2, ensure_ascii=False)

    print(
        f"Done! API live total: {len(sorted_groups)} | "
        f"New this run: {len(new_groups)} (Priority: {len(new_priority_groups)}, Other: {len(new_other_groups)})"
    )

if __name__ == "__main__":
    main()
