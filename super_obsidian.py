"""super-obsidian: Supernote handwriting -> Obsidian daily notes.

Watches a folder of Supernote notebooks (.note files, for example the Note/Daily folder of a Supernote Private Cloud)
and, for each day, writes one block into that day's Obsidian daily note: the handwriting as text (the tablet's own
real-time recognition, stored in the file) followed by a picture of each page. The block sits between
<!-- supernote:start --> and <!-- supernote:end --> and is rebuilt whenever a notebook of that day changes; everything
outside it is left alone. A day without a daily note gets one, made from TEMPLATE (or a simple built-in one).
Nothing on the tablet or in the notebooks is ever changed: the notebook folder can be mounted read only.

Every setting is an environment variable; see the README for the full list and how to fit it to your vault.
Run:  python3 super_obsidian.py          (keeps watching)
      python3 super_obsidian.py --once   (one round, then exit; handy for testing)
Needs Python 3.9+ and Pillow.
"""
import base64, datetime as dt, io, json, math, os, re, struct, sys, time, urllib.request, zlib

from PIL import Image


def env(name, default=""):
    return os.environ.get(name, default).strip()


def env_list(name):
    return [x.strip() for x in env(name).split(",") if x.strip()]


# ------------------------------------------------------------------ settings (see the README)
VAULT = env("VAULT")                                   # your Obsidian vault
NOTES = env("NOTES")                                   # the folder of daily notebooks (read only is fine)
DAILY_FOLDER = env("DAILY_FOLDER", "Daily")            # daily notes folder, inside the vault
DAILY_NAME = env("DAILY_NAME", "%Y-%m-%d")             # daily note file name (strftime; may contain / for subfolders)
TITLE_FORMAT = env("TITLE_FORMAT", "%A, %B %d, %Y")    # the heading of a new daily note
PICS_FOLDER = env("PICS_FOLDER", "Assets/Supernote")   # page pictures, inside the vault
PICTURE_WIDTH = env("PICTURE_WIDTH", "500")            # display width in the note ("" = full width)
TEMPLATE = env("TEMPLATE")                             # template for new daily notes, inside the vault ("" = built in)
LATITUDE, LONGITUDE = env("LATITUDE"), env("LONGITUDE")  # for {{weather}}; empty = no weather
PLACE = env("PLACE")                                   # optional name in front of the weather line
AUTOLINK = env("AUTOLINK", "0") == "1"                 # link the first mention of people and notes
PEOPLE_FOLDER = env("PEOPLE_FOLDER")                   # folder whose notes are people (linked by name and first name)
LINK_FOLDERS = env_list("LINK_FOLDERS")                # folders whose multi-word note titles get linked ("." = vault root)
NO_LINK = {x.lower() for x in env_list("NO_LINK")}     # names and titles never to link (your own name, common phrases)
STATE = env("STATE") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "state.json")
INTERVAL = int(env("INTERVAL", "30"))                  # seconds between rounds
SETTLE = int(env("SETTLE", "20"))                      # notebook untouched this long = the sync has finished
QUIET = int(env("QUIET", "180"))                       # daily note untouched this long = nobody is typing in it

START, END = "<!-- supernote:start -->", "<!-- supernote:end -->"

DEFAULT_TEMPLATE = """---
created: {{date}}
---
[[{{yesterday}}]] ← today → [[{{tomorrow}}]]
# {{title}}
{{weather}}

{{supernote}}

___
#### On this day in history
{{history}}
"""


def log(*a):
    print(time.strftime("%F %T"), *a, flush=True)


def get_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "super-obsidian/1.0", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


# ------------------------------------------------------------------ weather and history for new notes
WMO_EMOJI = {0:'☀️',1:'🌤️',2:'⛅️',3:'☁️',45:'🌫️',48:'🌫️',51:'🌦️',53:'🌦️',55:'🌦️',56:'🌧️',57:'🌧️',61:'🌧️',63:'🌧️',65:'🌧️',66:'🌧️',67:'🌧️',71:'🌨️',73:'🌨️',75:'❄️',77:'❄️',80:'🌦️',81:'🌧️',82:'🌧️',85:'🌨️',86:'🌨️',95:'⛈️',96:'⛈️',99:'⛈️'}
WMO_DESC = {0:'Clear',1:'Mainly clear',2:'Partly cloudy',3:'Overcast',45:'Fog',48:'Icy fog',51:'Light drizzle',53:'Drizzle',55:'Heavy drizzle',61:'Light rain',63:'Rain',65:'Heavy rain',71:'Light snow',73:'Snow',75:'Heavy snow',80:'Light showers',81:'Showers',82:'Heavy showers',95:'Thunderstorm',99:'Thunderstorm'}
DIRS = ['N','NE','E','SE','S','SW','W','NW']


def moon(day):
    y, mo = day.year, day.month
    if mo <= 2:
        y -= 1; mo += 12
    A = y // 100; B = 2 - A + A // 4
    JD = math.floor(365.25 * (y + 4716)) + math.floor(30.6001 * (mo + 1)) + day.day + B - 1524.5
    phase = ((JD - 2451549.5) / 29.53058868) % 1
    return ['🌑','🌒','🌓','🌔','🌕','🌖','🌗','🌘'][round((phase + 1 if phase < 0 else phase) * 8) % 8]


def weather(day):
    """One line of weather from Open-Meteo (free, no key): now for today, midday for a past day."""
    if not (LATITUDE and LONGITUDE):
        return ""
    fields = "temperature_2m,relative_humidity_2m,precipitation,weather_code,wind_speed_10m,wind_direction_10m,surface_pressure"
    where = f"latitude={LATITUDE}&longitude={LONGITUDE}&timezone=auto"
    try:
        if day == dt.date.today():
            c = get_json(f"https://api.open-meteo.com/v1/forecast?{where}&current={fields}")["current"]
        else:
            host = "api.open-meteo.com/v1/forecast" if (dt.date.today() - day).days < 80 else "archive-api.open-meteo.com/v1/archive"
            h = get_json(f"https://{host}?{where}&hourly={fields}&start_date={day}&end_date={day}")["hourly"]
            c = {k: v[12] for k, v in h.items() if isinstance(v, list)}
        code = c["weather_code"]
        wind = DIRS[round(c["wind_direction_10m"] / 45) % 8]
        line = (f"{WMO_EMOJI.get(code, '🌡️')} {WMO_DESC.get(code, '')} {c['temperature_2m']:+}°C "
                f"{c['relative_humidity_2m']}% {c['precipitation']}mm {wind}{c['wind_speed_10m']}km/h "
                f"{round(c['surface_pressure'])}hPa {moon(day)}")
        return f"{PLACE}: {line}" if PLACE else line
    except Exception as e:
        log("weather unavailable:", e)
        return "Weather unavailable"


def history(day):
    """Five 'on this day' events from Wikipedia's free feed, spread across the centuries."""
    try:
        ev = get_json(f"https://en.wikipedia.org/api/rest_v1/feed/onthisday/selected/{day:%m}/{day:%d}").get("selected", [])
        n = len(ev)
        idx = [0, n // 4, n // 2, 3 * n // 4, n - 1] if n >= 5 else list(range(n))
        return "\n".join(f"- **{ev[i]['year']}** — {ev[i]['text']}" for i in idx)
    except Exception as e:
        log("history unavailable:", e)
        return "_History unavailable_"


def note_name(day):
    return day.strftime(DAILY_NAME)


def new_daily(day, block):
    """A new daily note from TEMPLATE (or the built-in one), with the block where {{supernote}} is."""
    tpl = DEFAULT_TEMPLATE
    if TEMPLATE:
        try:
            tpl = open(os.path.join(VAULT, TEMPLATE), encoding="utf-8").read()
        except OSError as e:
            log(f"template {TEMPLATE} unreadable ({e}); using the built-in one")
    try:
        last_year = day.replace(year=day.year - 1)
    except ValueError:      # 29 February
        last_year = day - dt.timedelta(days=365)
    link = lambda d: os.path.basename(note_name(d))
    values = {
        "date": day.isoformat(),
        "title": day.strftime(TITLE_FORMAT),
        "yesterday": link(day - dt.timedelta(days=1)),
        "tomorrow": link(day + dt.timedelta(days=1)),
        "last_year": link(last_year),
    }
    # only call the web for the parts the template actually uses
    if "{{weather}}" in tpl:
        values["weather"] = weather(day)
    if "{{history}}" in tpl:
        values["history"] = history(day)
    for k, v in values.items():
        tpl = tpl.replace("{{%s}}" % k, v)
    tpl = re.sub(r"\n{3,}", "\n\n", tpl)          # an empty {{weather}} leaves no gap
    if "{{supernote}}" in tpl:
        return tpl.replace("{{supernote}}", block)
    return put_section(tpl, block)


# ------------------------------------------------------------------ automatic links (optional, AUTOLINK=1)
def front_name(path):
    try:
        head = open(path, encoding="utf-8").read(1500)
    except OSError:
        return ""
    m = re.match(r"---\n(.*?)\n---", head, re.S)
    n = re.search(r"^name:\s*(.+)$", m.group(1), re.M) if m else None
    return n.group(1).strip().strip('"') if n else ""


def md_files(folder):
    d = os.path.join(VAULT, folder)
    return sorted(f for f in os.listdir(d) if f.endswith(".md")) if os.path.isdir(d) else []


def link_index():
    """(phrase, target) pairs: people by full name and unique first name, notes by multi-word title."""
    pairs, firsts = [], {}
    if PEOPLE_FOLDER:
        for f in md_files(PEOPLE_FOLDER):
            target = f[:-3]
            name = front_name(os.path.join(VAULT, PEOPLE_FOLDER, f)) or target
            if name.lower() in NO_LINK:
                continue
            pairs.append((name, target))
            first = name.split()[0]
            firsts.setdefault(first.lower(), []).append((first, target))
    for k, v in firsts.items():
        if len(v) == 1 and k not in NO_LINK:      # a first name shared by two people is ambiguous: skip it
            pairs.append(v[0])
    for folder in LINK_FOLDERS:
        for f in md_files("" if folder == "." else folder):
            title = f[:-3]
            if len(title.split()) < 2 or title.lower() in NO_LINK or "," in title or re.match(r"\d", title):
                continue
            pairs.append((title, title))
    pairs.sort(key=lambda p: -len(p[0]))   # longest phrase first: "Rethinking Obsidian" before "Obsidian"
    return pairs


def autolink(text, pairs):
    """Link the first mention of each person / note, never inside an existing [[link]]."""
    done = set()
    for phrase, target in pairs:
        if target in done:
            continue
        rx = re.compile(r"(?<![\w\[|])" + re.escape(phrase) + r"(?![\w\]])", re.I)
        protected = [(m.start(), m.end()) for m in re.finditer(r"\[\[.*?\]\]", text)]
        for m in rx.finditer(text):
            if any(a <= m.start() < b for a, b in protected):
                continue
            seen = m.group(0)
            link = f"[[{target}]]" if seen == target else f"[[{target}|{seen}]]"
            text = text[:m.start()] + link + text[m.end():]
            done.add(target)
            break
    return text


# ------------------------------------------------------------------ tidying recognised text
LIST = re.compile(r"^\s*([-•*–]|\d+[.)]|\[[ xX]?\])\s")
HEAD = re.compile(r"^(?!I\b)[A-Z]")


def reflow(text):
    """Handwriting recognition breaks the text wherever the writing wrapped on the page. Join those short lines into
    paragraphs, keeping a break at a blank line and before a list item (-, •, *, 1., [ ])."""
    paras, cur = [], []
    for line in text.strip().split("\n"):
        line = line.strip()
        if not line:
            if cur: paras.append(" ".join(cur)); cur = []
            paras.append("")
        elif len(line) == 1 or not re.search(r"[^\W_]", line):
            continue                                # a stray mark the recogniser read as "-", "•", "<" or "i"
        elif LIST.match(line) and cur:
            paras.append(" ".join(cur)); cur = [line]
        elif cur and LIST.match(cur[0]) and len(cur) == 1 and len(cur[0].split()) <= 6 and HEAD.match(line):
            paras.append(cur[0]); cur = [line]      # "• Shopping" then a new sentence: a heading, not a wrap
        else:
            cur.append(line)
    if cur: paras.append(" ".join(cur))
    return re.sub(r"\n{3,}", "\n\n", "\n".join(paras)).strip()


# ------------------------------------------------------------------ which day a notebook belongs to
MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}


def day_of(name, mtime):
    stem = re.sub(r"\.note$", "", name, flags=re.I)
    clean = re.sub(r"[ᵗʰˢᵗⁿᵈʳ]", "", stem).lower()             # "Nov 20ᵗʰ" -> "nov 20"
    m = re.match(r"(\d{4})(\d{2})(\d{2})_\d{6}", clean)          # the tablet's default name: 20261121_111445
    if m:
        return dt.date(int(m[1]), int(m[2]), int(m[3]))
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})", clean)
    if m:
        return dt.date(int(m[1]), int(m[2]), int(m[3]))
    year = dt.datetime.fromtimestamp(mtime).year
    m = re.search(r"\b([a-z]{3})[a-z]*\.?\s+(\d{1,2})(?:st|nd|rd|th)?\b", clean)
    if m and m[1] in MONTHS:
        return dt.date(year, MONTHS[m[1]], int(m[2]))
    m = re.search(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+([a-z]{3})", clean)
    if m and m[2] in MONTHS:
        return dt.date(year, MONTHS[m[2]], int(m[1]))
    return dt.datetime.fromtimestamp(mtime).date()              # no date in the name: the day it was written


SIZES = {"N5": (1920, 2560), "N6": (1404, 1872)}     # Manta (A5 X2), Nomad (A6 X2)
GREY = {0x61: 0, 0x62: 255, 0x63: 0x9d, 0x64: 0xc9, 0x65: 255, 0x9d: 0x9d, 0xc9: 0xc9, 0x9e: 0x9d, 0xca: 0xc9}
PALETTE = bytes(GREY.get(i, 255) for i in range(256))


# ------------------------------------------------------------------ reading a .note
def rle(data, n):
    """Supernote RATTA_RLE layer bitmap -> n palette bytes (None if it doesn't fill the page)."""
    out = bytearray(); i = 0; hold = None
    while i + 1 < len(data):
        c, l = data[i], data[i + 1]; i += 2; done = False
        if hold:
            pc, pl = hold; hold = None
            if c == pc:
                out += bytes([c]) * (1 + l + (((pl & 0x7f) + 1) << 7)); done = True
            else:
                out += bytes([pc]) * (((pl & 0x7f) + 1) << 7)
        if not done:
            if l == 0xff:
                out += bytes([c]) * 0x4000
            elif l & 0x80:
                hold = (c, l)
            else:
                out += bytes([c]) * (l + 1)
    if hold:
        out += bytes([hold[0]]) * (((hold[1] & 0x7f) + 1) << 7)
    return bytes(out[:n]) if len(out) >= n else None


def flat(data, w, h):
    """A PNG (a custom template) -> greyscale page pixels, transparency shown as white paper."""
    im = Image.open(io.BytesIO(data)).convert("RGBA")
    if im.size != (w, h):
        im = im.resize((w, h))
    paper = Image.new("RGBA", im.size, "white")
    return Image.alpha_composite(paper, im).convert("L").tobytes()


class Note:
    def __init__(self, path):
        self.b = open(path, "rb").read()
        if not self.b.startswith(b"note"):
            raise ValueError("not a Supernote notebook")
        self.foot = self.block(int.from_bytes(self.b[-4:], "little")).decode("latin1")
        head = self.b[:4096].decode("latin1")
        m = re.search(r"<APPLY_EQUIPMENT:(\w+)>", head)
        self.size = SIZES.get(m[1] if m else "", SIZES["N5"])

    def block(self, a):
        n = int.from_bytes(self.b[a:a + 4], "little")
        return self.b[a + 4:a + 4 + n]

    def pages(self):
        ps = sorted((int(p), int(a)) for p, a in re.findall(r"<PAGE(\d+):(\d+)>", self.foot))
        return [self.block(a).decode("latin1") for _, a in ps]

    def picture(self, meta):
        """(width, height, greyscale pixels) of a page: all visible layers over the background."""
        w, h = self.size
        px = None
        for name in ("BGLAYER", "MAINLAYER", "LAYER1", "LAYER2", "LAYER3"):
            m = re.search(r"<%s:(\d+)>" % name, meta)
            if not m or not int(m[1]):
                continue
            lm = self.block(int(m[1])).decode("latin1")
            bm = re.search(r"<LAYERBITMAP:(\d+)>", lm)
            if not bm or not int(bm[1]):
                continue
            data = self.block(int(bm[1]))
            if data.startswith(b"\x89PNG"):            # a custom template is kept as a plain picture
                g = flat(data, w, h)
            else:
                raw = rle(data, w * h)
                if raw is None:
                    continue
                g = raw.translate(PALETTE)
            px = g if px is None else bytes(map(min, px, g))
        if px is None:
            px = b"\xff" * (w * h)
        if re.search(r"<ORIENTATION:1090>", meta):     # a page turned sideways: the bitmap is stored landscape
            w, h = h, w
        return w, h, px

    def text(self, meta):
        """The page's handwriting as recognised by the tablet ('' when it was not recognised)."""
        m = re.search(r"<RECOGNTEXT:(\d+)>", meta)
        if not m or not int(m[1]):
            return ""
        try:
            j = json.loads(base64.b64decode(self.block(int(m[1]))))
        except Exception:
            return ""
        return reflow("\n".join(e.get("label", "") for e in j.get("elements", []) if e.get("type") == "Text"))


def png(path, w, h, px, step=2):
    """Write the page at half size as a greyscale PNG, keeping the darkest pixel of each 2x2 block so thin pen
    strokes keep their weight."""
    ow, oh = w // step, h // step
    def row(y):
        a, c = px[y * w:(y + 1) * w], px[(y + 1) * w:(y + 2) * w]
        return bytes(map(min, a[0::2], a[1::2], c[0::2], c[1::2]))
    rows = b"".join(b"\x00" + row(y)[:ow] for y in range(0, oh * step, step))
    chunk = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    data = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", ow, oh, 8, 0, 0, 0, 0)) + \
        chunk(b"IDAT", zlib.compress(rows, 9)) + chunk(b"IEND", b"")
    tmp = path + ".tmp"
    open(tmp, "wb").write(data); os.replace(tmp, path)


# ------------------------------------------------------------------ the daily note
HRULE = re.compile(r"^\s*(___+|---+|\*\*\*+)\s*$")


def put_section(note, block):
    """Replace the block if the note has one; otherwise put it after the text under the note's first # heading,
    just before the next horizontal rule (or at the end of the note)."""
    if START in note and END in note:
        a = note.index(START); b = note.index(END) + len(END)
        return note[:a] + block + note[b:]
    lines = note.split("\n")
    body = 0
    if lines and lines[0].strip() == "---":                      # skip the frontmatter
        body = next((i + 1 for i in range(1, len(lines)) if lines[i].strip() == "---"), 0)
    head = next((i for i in range(body, len(lines)) if lines[i].startswith("# ")), body - 1)
    sep = next((i for i in range(head + 1, len(lines)) if HRULE.match(lines[i])), len(lines))
    end = sep
    while end > head + 1 and lines[end - 1].strip() == "":
        end -= 1
    return "\n".join(lines[:end] + [""] + [block, "", ""] + lines[sep:]).rstrip("\n") + "\n"


def load_state():
    try:
        return json.load(open(STATE))
    except Exception:
        return {}


def save_state(s):
    os.makedirs(os.path.dirname(STATE) or ".", exist_ok=True)
    tmp = STATE + ".tmp"
    json.dump(s, open(tmp, "w"), indent=1); os.replace(tmp, STATE)


def notebooks():
    for root, _, files in os.walk(NOTES):
        for f in sorted(files):
            if f.lower().endswith(".note"):
                yield os.path.join(root, f)


def once():
    if not os.path.isdir(NOTES):
        log("notebook folder not found:", NOTES)
        return
    state = load_state()
    now = time.time()
    days = {}
    for path in notebooks():
        st = os.stat(path)
        days.setdefault(day_of(os.path.basename(path), st.st_mtime), []).append((path, st))
    pics_dir = os.path.join(VAULT, PICS_FOLDER)
    width = f"|{PICTURE_WIDTH}" if PICTURE_WIDTH else ""
    for day, books in sorted(days.items()):
        sig = "|".join(f"{os.path.relpath(p, NOTES)}:{int(st.st_mtime)}:{st.st_size}" for p, st in sorted(books))
        if state.get(str(day)) == sig:
            continue                                             # nothing new for this day
        if any(now - st.st_mtime < SETTLE for _, st in books):
            continue                                             # still syncing
        target = os.path.join(VAULT, DAILY_FOLDER, note_name(day) + ".md")
        if os.path.exists(target) and now - os.path.getmtime(target) < QUIET:
            continue                                             # someone is typing in that note: next round
        try:
            parts, pics = [], 0
            os.makedirs(pics_dir, exist_ok=True)
            for path, _ in sorted(books):
                stem = re.sub(r"\.note$", "", os.path.basename(path), flags=re.I)
                nb = Note(path)
                for n, meta in enumerate(nb.pages(), 1):
                    txt = nb.text(meta)
                    if txt:
                        parts.append(txt)
                    w, h, px = nb.picture(meta)
                    if px.strip(b"\xff"):                        # leave out blank pages
                        name = f"Supernote {day} {stem} p{n}.png"
                        png(os.path.join(pics_dir, name), w, h, px)
                        parts.append(f"![[{name}{width}]]")
                        pics += 1
            body = "\n\n".join(parts)
            if AUTOLINK:
                try:
                    body = autolink(body, link_index())
                except Exception as e:
                    log(f"{day}: automatic links skipped: {e}")
            block = "\n".join([START, body, END])
            existed = os.path.exists(target)
            if existed:
                note = put_section(open(target, encoding="utf-8").read(), block)
            else:
                os.makedirs(os.path.dirname(target), exist_ok=True)
                note = new_daily(day, block)
            tmp = target + ".super-obsidian.tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                f.write(note)
            os.replace(tmp, target)
            state[str(day)] = sig
            save_state(state)
            log(f"{day}: {'updated' if existed else 'created'} daily note from {len(books)} notebook(s), {pics} page(s)")
        except Exception as e:
            log(f"{day}: error: {e}")


if __name__ == "__main__":
    if not VAULT or not NOTES:
        sys.exit("Set VAULT (your Obsidian vault) and NOTES (the folder of daily notebooks). See the README.")
    if len(sys.argv) > 1 and sys.argv[1] == "--once":
        once(); sys.exit(0)
    log("watching", NOTES)
    while True:
        once()
        time.sleep(INTERVAL)
