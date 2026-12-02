# Supernote handwriting → Obsidian daily notes

I handwrite my daily notes on a Supernote (a Manta and a Nomad). A few seconds after the tablet syncs, the handwriting shows up in that day's daily note in Obsidian: first as typed text, then a picture of each page under it. I don't tap anything or run anything on the tablet. I just write and let it sync.

This page explains how it works. The first part is the overview. The rest is the detail, if you want to build the same thing.

---

## The short version

1. **On the tablet** I write in an ordinary notebook in a folder called `Daily`. I make it a *real-time recognition* notebook, so the tablet turns my handwriting into text as I write and saves that text inside the `.note` file.
2. **The tablet syncs** to Supernote's **Private Cloud**, Ratta's own self-hosted sync server, running in Docker on my home NAS. On the NAS disk, the notebooks are ordinary `.note` files.
3. **A small Python script** runs on the NAS in its own Docker container. Every 30 seconds it checks the `Daily` folder. When a notebook changes, it reads the recognised text and the page images straight out of the `.note` file and writes them into `Daily/YYYY-MM-DD.md` in my Obsidian vault.
4. **The vault** also lives on the NAS, and **Syncthing** copies it to my computers (and to the tablets, which run Obsidian too). Obsidian picks up the updated note.

```mermaid
flowchart LR
    A[Supernote<br/>notebook in Note/Daily] -- Private Cloud sync --> B[NAS<br/>.note files on disk]
    B -- read only --> C[Python script<br/>in Docker]
    C -- writes --> D[Vault on the NAS<br/>Daily/2026-12-02.md<br/>+ page PNGs]
    D -- Syncthing --> E[Obsidian on<br/>laptop / desktop / tablets]
```

There's no plugin on the tablet, no Obsidian plugin, no cloud service and no AI. The text comes from the tablet's own handwriting recognition.

### What ends up in the daily note

The script writes one block into the note, between two invisible markers:

```markdown
# Wednesday, December 02, 2026
☀️ Clear +9°C 55% 0mm NW8km/h 1021hPa 🌔

<!-- supernote:start -->
Up early, gym before work. Squats felt heavy but got all the sets.
Need to book the dentist and send the invoice to Alex.

- call the bank
- order printer ink

![[Supernote 2026-12-02 20261202_071512 p1.png|500]]

![[Supernote 2026-12-02 20261202_071512 p2.png|500]]
<!-- supernote:end -->

___
...the rest of my daily note template...
```

- Everything **outside** the markers is mine and the script never touches it, so I can type in the same note as well.
- Every time that day's notebook changes, the block is **rebuilt** from scratch, so the note always matches the tablet.
- If the day has **no daily note yet**, the script creates one in the same format as my Obsidian daily-note template.
- It works with **more than one notebook a day** and **more than one tablet**: each notebook dated that day goes into the block in turn.

---

## What you need

| # | Thing | What I use | Notes |
|---|---|---|---|
| 1 | A Supernote | Manta (A5 X2) and Nomad (A6 X2), firmware 3.31 | Both work. I've only tested these two. |
| 2 | Somewhere the `.note` files land as real files, on a machine that's always on | Supernote Private Cloud in Docker on a NAS | Private Cloud needs firmware 3.25 or newer. See [Other ways to get the files](#other-ways-to-get-the-notebooks-off-the-tablet). |
| 3 | Something to run a small Python script all the time | Docker on the same NAS | Any always-on Linux box, Raspberry Pi or Mac works. It only needs Python 3 and Pillow. |
| 4 | The vault on that same machine, kept in sync with your devices | Syncthing | If you use Obsidian Sync instead, see [Getting the vault to Obsidian](#5-getting-the-vault-to-obsidian). |

---

# The nitty gritty

## 1. The notebooks on the tablet

- Make a folder `Note/Daily` on the Supernote.
- For each day, create a new notebook in it and choose **real-time recognition** when you create it. This matters: a standard notebook stores no text at all, only the drawing, so only the page pictures would come across.
- **The notebook's name tells the script the date.** The tablet's default name for a new note is a timestamp like `20261202_071512`, and that works as it is. Names like `2026-12-02`, `Dec 2`, `2 Dec` or `Dec 2nd` work too. If the name has no date in it, the script uses the date the file was last changed.
- Any template works, including your own custom PNG templates. They come out in the page picture.
- Subfolders inside `Daily` are fine (for example `Daily/2026/`).

> **Tip:** recognition finishes in the background. If a page syncs before recognition has finished, the note gets the picture but no text yet. Closing the notebook lets recognition finish, and the next sync brings the text, after which the block is rebuilt automatically.

## 2. Getting the `.note` files onto the server

I use **Supernote Private Cloud**, Ratta's official self-hosted version of their sync server. It's a Docker stack (the service itself, MariaDB, Redis and a converter) with an install guide on Supernote's site: <https://ib.supernote.com/private-cloud/>. Once it's running, on the tablet go to **Settings → Security & Privacy → Private Cloud**, enter your server's address, and the tablet syncs to it like it would to Supernote Cloud.

The useful part is that the Private Cloud stores everything as **ordinary files** in a folder on disk, the same layout as the tablet:

```
<data folder>/<your account email>/Supernote/
├── Note/
│   └── Daily/
│       ├── 20261201_210344.note
│       └── 20261202_071512.note
├── Document/
├── MyStyle/
├── EXPORT/
└── ...
```

So the script only has to watch `Note/Daily` in that folder. It mounts it **read only**, so it can't damage the notebooks.

Things I ran into setting it up:

- If you put it behind a reverse proxy (I use Caddy) and want to view notes on its web page, the proxy has to pass `X-Forwarded-Port` and `X-Forwarded-Host`. Without them, pages hang on "Converting".
- If the NAS reboots, the service can start before its database is ready and then never opens the sync port. The tablet then just says "Network connection failure". I fixed it by making the service wait for MariaDB and Redis before it starts (the image comes with a `wait-for-it.sh` script).

### Other ways to get the notebooks off the tablet

I haven't tested these with this script, but the script doesn't care how the files arrive. It only needs a folder of `.note` files that stays up to date:

- **Dropbox / Google Drive / OneDrive sync** (built into the tablet). Run the provider's desktop sync client on an always-on computer and point the script at the synced `Note/Daily` folder.
- **Supernote Cloud** has no desktop sync folder on Linux, so it's harder to use for this.
- **No server at all:** the community [Supernote plugin for Obsidian](https://github.com/philips/supernote-obsidian-plugin) can import and view `.note` files inside Obsidian. It's a different approach (you trigger it inside Obsidian), but it's much less setup.

## 3. The script

It's one Python file of about 450 lines, and its only library is Pillow. Here's what it does each round, every 30 seconds:

### 3a. Group the notebooks by day

It walks `Daily`, works out each notebook's date from its name (see above), and groups notebooks by day. For each day it builds a "signature" from the file names, sizes and change times. If the signature hasn't changed since last time (it keeps them in a small `state.json`), that day is skipped.

### 3b. Wait until it's safe

- **Notebook settled:** it skips a day if any of its notebooks changed in the last **20 seconds**, because the sync might still be writing it.
- **Note not being edited:** it skips a day if that daily note was edited in the last **3 minutes**. This way it never writes over you while you're typing in Obsidian, and Syncthing gets no edit conflicts. It tries again next round.

### 3c. Read the `.note` file

You don't need Ratta's software for this. A `.note` file is fairly simple once you know the layout. Here's what the script relies on (learned from the files themselves and from [jya-dev/supernote-tool](https://github.com/jya-dev/supernote-tool), the reference parser):

- The file starts with `note` followed by a version string (for example `noteSN_FILE_VER_20260016`).
- Data is stored in **blocks**: a 4-byte little-endian length, then that many bytes. Metadata blocks are plain text tags like `<NAME:value>`.
- The **last 4 bytes** of the file are the address of the **footer** block. The footer lists every page as `<PAGE1:address>`, `<PAGE2:address>`, …
- The header (first few KB) has `<APPLY_EQUIPMENT:N5>` for the Manta (1920 × 2560) or `N6` for the Nomad (1404 × 1872). That gives you the page size.
- Each page's metadata block has:
  - `<BGLAYER:addr>`, `<MAINLAYER:addr>`, `<LAYER1:addr>` … `<LAYER3:addr>`: one block per layer, each with a `<LAYERBITMAP:addr>` that points at the image data.
  - `<RECOGNTEXT:addr>`: the recognised text (0 if there isn't any).
  - `<RECOGNSTATUS:n>`: 0 means recognition is done, 2 means it was still running when the file was saved.
  - `<ORIENTATION:1090>` if the page is turned to landscape.

**The recognised text:** the `RECOGNTEXT` block is base64. Decoded, it's JSON with an `elements` list. Take each element whose `type` is `"Text"` and join their `label`s with newlines.

**The page pictures:** each layer bitmap is stored in Ratta's own run-length encoding (`RATTA_RLE`). The one exception is a background from a **custom template**, which is stored as a plain PNG. The decoder reads the data two bytes at a time, *(colour, length)*:

```python
def rle(data, n):                     # n = width * height
    out, i, hold = bytearray(), 0, None
    while i + 1 < len(data):
        c, l = data[i], data[i + 1]; i += 2; done = False
        if hold:                      # a long run is split over two pairs
            pc, pl = hold; hold = None
            if c == pc:
                out += bytes([c]) * (1 + l + (((pl & 0x7f) + 1) << 7)); done = True
            else:
                out += bytes([pc]) * (((pl & 0x7f) + 1) << 7)
        if not done:
            if l == 0xff:   out += bytes([c]) * 0x4000
            elif l & 0x80:  hold = (c, l)
            else:           out += bytes([c]) * (l + 1)
    if hold:
        out += bytes([hold[0]]) * (((hold[1] & 0x7f) + 1) << 7)
    return bytes(out[:n]) if len(out) >= n else None
```

The colour bytes are codes, not grey levels. `0x61` = black, `0x62` = transparent (paper), `0x63`/`0x9d`/`0x9e` = dark grey, `0x64`/`0xc9`/`0xca` = light grey, `0x65` = white. Map them to grey values, then stack the layers by taking the **darkest pixel** at each point (background first). The result is the page as you see it on the tablet.

### 3d. Tidy up the text

Handwriting recognition breaks lines wherever your writing reached the edge of the page, so a paragraph comes out as ten short lines. The script joins them back into paragraphs. It keeps a break at a blank line and before anything that looks like a list item (`-`, `•`, `*`, `1.`, `[ ]`). It also drops stray one-character "lines", which are usually a dot or a mark the recogniser read as `-` or `i`.

**Optional extra:** it also links the **first mention** of people and notes in my vault. It does this for people by name (notes in my References folder tagged as people) and for notes whose title is two or more words. A short skip list stops it linking everyday phrases that happen to be note titles. This part is specific to how my vault is organised, so leave it out or adapt it.

### 3e. Save the pictures

Each page that isn't blank is saved as a greyscale PNG at **half size** in `Assets/Supernote/`, named `Supernote <date> <notebook> p<page>.png`. When it halves the size, it keeps the darkest of every 2 × 2 pixels instead of averaging them, so thin pen strokes don't fade. A Manta page comes out at 960 × 1280 and a Nomad page at 702 × 936. Mine are 5–20 KB each. The note shows them at 500 px wide with `![[name.png|500]]`.

### 3f. Write the block into the daily note

- **If the note already has the markers**, it replaces everything between `<!-- supernote:start -->` and `<!-- supernote:end -->`.
- **If it doesn't**, it puts the block under the note's `# ` heading (and under my weather line), before the first `___` horizontal rule. If your template is different, change where it looks.
- **If the note doesn't exist**, it creates one that matches my Templater daily-note template: frontmatter, links to yesterday and tomorrow, the date as the heading, today's weather from [Open-Meteo](https://open-meteo.com/) (free, no key; past days use the historical archive), a moon phase, and a few "on this day in history" items from Wikipedia's free *On this day* feed. It creates the note itself instead of leaving it to Templater, because Templater only runs when you open a note in Obsidian, and a note made by a script on a server would have the template's raw code in it. If you'd rather your notes stayed as Obsidian makes them, have it create just a heading.
- It writes to a temporary file and then renames it over the note, so Obsidian and Syncthing never see a half-written note.

### Things it deliberately doesn't do

- It **never changes anything on the tablet** or in the notebooks.
- It **never deletes** a daily note or a block. If you delete a day's notebook, the text already in that day's note stays.
- It doesn't use AI or any online recognition. Pages without recognised text just get the picture.

## 4. Running it

My compose file, with my own paths swapped for placeholders:

```yaml
services:
  supernotedaily:
    build: .
    container_name: supernotedaily
    restart: unless-stopped
    user: "1000:100"                      # a user that may write to your vault
    environment:
      - TZ=Europe/London                  # your time zone, so "today" is right
      - VAULT=/vault
      - NOTES=/daily
      - STATE=/data/state.json
      - INTERVAL=30                       # seconds between checks
      - SETTLE=20                         # notebook untouched this long = sync finished
      - QUIET=180                         # daily note untouched this long = nobody typing
    volumes:
      - /path/to/your/ObsidianVault:/vault
      - "/path/to/privatecloud/data/you@example.com/Supernote/Note/Daily:/daily:ro"
      - ./data:/data
```

```dockerfile
FROM python:3.12-slim
RUN pip install --no-cache-dir pillow==11.3.0
WORKDIR /app
COPY supernotedaily.py ./
CMD ["python", "-u", "supernotedaily.py"]
```

You don't need Docker. `python3 supernotedaily.py` with the same environment variables does the same job, as a systemd service, a launchd agent or just in `tmux`. `python3 supernotedaily.py --once` does one round and exits, which is handy for testing.

The log shows one line per day it updates:

```
2026-12-02 07:16:40 2026-12-02: updated daily note from 1 notebook(s), 2 page(s)
```

## 5. Getting the vault to Obsidian

My vault's main copy is on the NAS, and Syncthing keeps it in step with my laptop, desktop and both tablets. The script writes into the NAS copy, Syncthing passes the change on, and Obsidian on each device reloads the note.

- **Syncthing (or any file sync):** just point the script at the folder that gets synced.
- **Obsidian Sync:** Obsidian Sync only runs inside the Obsidian app, so the script would have to write into the vault on a computer that always has Obsidian open. It's simpler to run the script on that computer and get the `.note` files there (for example with the Dropbox route above).
- **iCloud:** it should work if the script runs on a Mac whose iCloud Drive holds the vault. I haven't tried it.

## Gotchas

| # | Problem | Cause / fix |
|---|---|---|
| 1 | Only the picture comes across, no text | The notebook isn't a real-time recognition one, or recognition hadn't finished when it synced. Close the notebook on the tablet and let it sync again. |
| 2 | A day's notes land on the wrong date | The notebook's name has no date, so the file's change date was used. Name it with the date, or keep the tablet's default timestamp name. |
| 3 | Sync conflicts on the tablet | The same notebook was changed on two tablets between syncs. That's the Supernote sync, not the script. Use one notebook per day per tablet, or let one tablet sync before writing on the other. |
| 4 | My typing in the daily note vanished | It shouldn't, as long as it's outside the markers. Anything typed **inside** the block is replaced on the next rebuild. |
| 5 | Nothing happens after a NAS restart | Check the Private Cloud actually came back. The tablet shows "Sync failed" if it didn't (see the start-order fix above). |

## Credits

- **Ratta / Supernote** for the Private Cloud and for storing recognised text inside the file, which makes all of this possible.
- **[jya-dev/supernote-tool](https://github.com/jya-dev/supernote-tool)** and **[allenporter/supernote](https://github.com/allenporter/supernote)** for documenting the `.note` format.
- **[Open-Meteo](https://open-meteo.com/)** for weather and **Wikipedia's *On this day* feed** for the history items.

If you build your own version, or find a format change on newer firmware, I'd like to hear about it. Open an issue.
