# d:\Work\bot telegram\replace_images_bgg_static.py
import os, re, json, html, time, random, requests

BASE = os.path.dirname(os.path.abspath(__file__))
QPATH = os.path.join(BASE, "questions.json")
BAK   = os.path.join(BASE, "questions.bgg_backup.json")

UA = {"User-Agent": "BGG-Replacer/1.0 (+contact@example.com)"}
SESSION = requests.Session()
SESSION.headers.update(UA)

# Фиксированные страницы BGG -> достаём og:image (без поиска)
BGG_PAGES = {
    # ключ: паттерн для детекта темы в тексте вопроса/вариантов
    r"king of tokyo|король токио|кинг оф токио": "https://boardgamegeek.com/boardgame/70323/king-tokyo",
    r"\bкатан|\bcatan\b": "https://boardgamegeek.com/boardgame/13/catan",
    r"\buno\b|уно": "https://boardgamegeek.com/boardgame/2223/uno",
    r"\bazul\b|азул": "https://boardgamegeek.com/boardgame/230802/azul",
    r"\bsplendor\b|сплендор": "https://boardgamegeek.com/boardgame/148228/splendor",
    r"ticket to ride|тикет ту райд": "https://boardgamegeek.com/boardgame/9209/ticket-ride",
    r"\bdixit\b|диксит": "https://boardgamegeek.com/boardgame/39856/dixit",
    r"\bcodenames\b|кодовые имена|коднеймс": "https://boardgamegeek.com/boardgame/178900/codenames",
    r"\bpandemic\b|пандемия": "https://boardgamegeek.com/boardgame/30549/pandemic",
    r"\bшахмат|chess": "https://boardgamegeek.com/boardgame/171/chess",
}

BGG_PAGES.update({
    r"\bcarcassonne|\bкаркассон": "https://boardgamegeek.com/boardgame/822/carcassonne",
    r"\bgloomhaven|\bглумхавен|\bглумхейвен": "https://boardgamegeek.com/boardgame/174430/gloomhaven",
    r"\bscythe|\bсерп": "https://boardgamegeek.com/boardgame/169786/scythe",
    r"terraforming\s*mars|терраформ(инг|ирование)\s*марс(а)?": "https://boardgamegeek.com/boardgame/167791/terraforming-mars",
    r"7\s*wonders|seven\s*wonders|7\s*чудес": "https://boardgamegeek.com/boardgame/68448/7-wonders",
    r"\broot|\bрут": "https://boardgamegeek.com/boardgame/237182/root",
    r"spirit\s*island|остров\s*духов": "https://boardgamegeek.com/boardgame/162886/spirit-island",
    r"\bpatchwork|\bп[эе]тчворк|\bпатчворк": "https://boardgamegeek.com/boardgame/163412/patchwork",
    r"\bkingdomino|\bкингдомино": "https://boardgamegeek.com/boardgame/204583/kingdomino",
    r"\beverdell|\bэверд[еэ]лл": "https://boardgamegeek.com/boardgame/199792/everdell",
})

def detect_page(text: str) -> str|None:
    t = (text or "").lower()
    for pat, url in BGG_PAGES.items():
        if re.search(pat, t, flags=re.I):
            return url
    return None

def get_og_image(page_url: str) -> str|None:
    # небольшой бэкофф, чтобы не спамить
    time.sleep(random.uniform(0.6, 1.2))
    r = SESSION.get(page_url, timeout=15)
    r.raise_for_status()
    m = re.search(r'<meta property=\"og:image\" content=\"([^\"]+)\"', r.text)
    return html.unescape(m.group(1)) if m else None

def main():
    with open(QPATH, "r", encoding="utf-8-sig") as f:
        data = json.load(f)
    with open(BAK, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    replaced = 0
    for q in data:
        # определяем страницу по вопросу/вариантам
        page = detect_page(q.get("q",""))
        if not page:
            for opt in q.get("options", []):
                page = detect_page(opt)
                if page: break
        if not page:
            continue

        try:
            img = get_og_image(page)
            if img:
                q["image"] = img
                replaced += 1
        except Exception:
            continue

    with open(QPATH, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    print(f"Заменены ссылки на BGG у {replaced} вопросов из {len(data)}")
    print(f"Резервная копия: {BAK}")

if __name__ == "__main__":
    main()