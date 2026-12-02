# Supernote handwriting → Obsidian daily notes

I handwrite my daily notes on a Supernote (a Manta and a Nomad). A few seconds after the tablet syncs, the handwriting shows up in that day's daily note in Obsidian: first as typed text, then a picture of each page under it. I don't tap anything or run anything on the tablet. I just write and let it sync.

This page explains how it works. The first part is the overview. The rest is the detail, if you want to build the same thing. The script is in this repo too, ready to use: see [Set it up yourself](#set-it-up-yourself).

## Two ways to set it up

The work is done by one small script in this repo. All it needs is a folder of your Supernote notebooks that stays up to date. There are two ways to get that folder.

**The simple way (start here):** Dropbox and a computer you already have.

1. On the tablet, switch on its built-in **Dropbox** sync.
2. On a computer that's usually on, install the Dropbox app, so your notebooks appear in an ordinary folder.
3. Run the script on that computer, pointed at that folder and your Obsidian vault.

There's no server, no Docker and nothing to host. The catch is that your daily notes only update while that computer is on and awake. If it's off, they catch up when it's back on. *I haven't run this route myself, but the script doesn't care where the files come from.*

**The self-hosted way (what I do):** Supernote's own Private Cloud on a home NAS, with the script running beside it. Nothing goes through the internet and the notes update day and night. It's a lot more to set up, though: several Docker containers, a database and an email account for sign-up. It's only worth it if you already run a NAS or home server and want your notes kept off other people's clouds. [The short version](#the-short-version) below describes my setup.

## Quickest way: let your AI agent do it

If you use an AI coding agent (Claude Code, Codex, Cursor and so on), you don't need to read the rest of this page. Open the agent on the machine that will run the script and paste this:

> Set up https://github.com/weedwhitesandwine/super-obsidian for me. Read its README first. Unless I already run a NAS or home server, use the simple Dropbox way. Ask me where my Obsidian vault is, how my Supernote notebooks get onto this machine, how my daily notes are named, my time zone and whether I want weather. Then test it on a copy of a few notebooks in a throwaway vault, show me the result, and only then point it at my real vault and leave it running.

The README has everything the agent needs: every setting, the template placeholders, and which part of the code to change for anything unusual. What it can't do for you is the tablet side: making the `Daily` folder and creating your notebooks with real-time recognition switched on (see [section 1](#1-the-notebooks-on-the-tablet)).

---

## The short version

This is my own setup, the self-hosted way.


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
- If the day has **no daily note yet**, the script creates one from a template.
- It works with **more than one notebook a day** and **more than one tablet**: each notebook dated that day goes into the block in turn.

---

## What you need

| # | Thing | The simple way | The self-hosted way (mine) |
|---|---|---|---|
| 1 | A Supernote with real-time recognition notebooks | any recent model | Manta (A5 X2) and Nomad (A6 X2), firmware 3.31, the only two I've tested |
| 2 | The notebooks as ordinary files | Dropbox sync on the tablet + the Dropbox app on a computer | Supernote Private Cloud in Docker on a NAS (needs firmware 3.25 or newer) |
| 3 | Somewhere to run the script | that same computer (Python 3 and Pillow) | Docker on the same NAS |
| 4 | Your Obsidian vault on that machine | where it already is: Obsidian Sync, iCloud and Syncthing all work | on the NAS, copied to my devices by Syncthing |

---

# The nitty gritty

## 1. The notebooks on the tablet

- Make a folder `Note/Daily` on the Supernote.
- For each day, create a new notebook in it and choose **real-time recognition** when you create it. This matters: a standard notebook stores no text at all, only the drawing, so only the page pictures would come across.
- **The notebook's name tells the script the date.** The tablet's default name for a new note is a timestamp like `20261202_071512`, and that works as it is. Names like `2026-12-02`, `Dec 2`, `2 Dec` or `Dec 2nd` work too. If the name has no date in it, the script uses the date the file was last changed.
- Any template works, including your own custom PNG templates. They come out in the page picture.
- Subfolders inside `Daily` are fine (for example `Daily/2026/`).

> **Tip:** recognition finishes in the background. If a page syncs before recognition has finished, the note gets the picture but no text yet. Closing the notebook lets recognition finish, and the next sync brings the text, after which the block is rebuilt automatically.

## 2. Getting the `.note` files off the tablet

### The simple way: Dropbox

1. On the tablet, open the sync settings, choose **Dropbox** and sign in. Turn on automatic sync if you want it to sync by itself. Otherwise tap sync when you've finished writing.
2. On the computer, install the Dropbox app and sign in with the same account. Your notebooks appear in a Supernote folder inside your Dropbox folder. Look for the one with `Note/Daily` in it: that's the folder to give the script as `NOTES`.
3. Keep Dropbox set to keep those files **on the computer**, not "online only". The script needs the real files.

Google Drive and OneDrive should work the same way on Windows and Mac. On Linux use Dropbox, because Google Drive and OneDrive have no official Linux apps.

### The self-hosted way: Supernote Private Cloud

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

### If you have a NAS

This is how mine runs: the Private Cloud and this script both run in Docker on the NAS, so the notebooks never have to go anywhere else. Ratta's guide covers installing the Private Cloud. These are the things that held me up, and the guide doesn't mention them.

**1. Find the folder your notebooks land in.** Open the Private Cloud's compose file and find the volume line that ends in `:/home/supernote/data`. The folder on the left of the colon is where the files go. Your daily notebooks are in `<that folder>/<your account email>/Supernote/Note/Daily`, and that's the path for `NOTES`. I pointed mine at a folder in my NAS's Documents share, so the notebooks are easy to get at and Syncthing copies them to my computers as well. That part is optional.

**2. Make it survive a reboot.** When the NAS starts, Docker starts every container at once. The Private Cloud service can come up before its database is ready, and then it stays half-working: it runs, but it never opens its sync port, so the tablet just says "Network connection failure" until you restart it. The image ships with a `wait-for-it.sh` script, so make the service wait for MariaDB and Redis first. Add this to the service in the Private Cloud's compose file:

```yaml
  supernote-service:
    # ...the rest as in Ratta's file...
    entrypoint: ["bash", "-c", "/home/supernote/wait-for-it.sh mariadb:3306 -t 0 && /home/supernote/wait-for-it.sh redis:6379 -t 0 && sleep 5 && exec docker-entrypoint.sh"]
```

`mariadb` and `redis` must match the service names in your compose file. To test it, stop all the Private Cloud containers and start them all at once (`docker compose down && docker compose up -d`). The tablet should sync again within about 20 seconds.

**3. Set up email before you sign up.** You make your account on the Private Cloud's web page, and it emails you a code. That means it needs a way to send mail. Fill in its email settings with any SMTP account you have: your mail provider's SMTP server and port, plus an app password or SMTP token (Gmail, Fastmail and Proton all offer these).

**4. "Permission denied" on a UGREEN NAS.** On UGOS, folders you create over SSH pick up access rules that stop the MariaDB and Redis containers reading their own data folders, even when the folders look wide open. Other NAS systems with their own access rules might do the same. Two fixes:

- Make those folders from inside a container, which runs as root, instead of over SSH. Run this from the Private Cloud's folder, with the folder names your compose file uses:
  ```sh
  docker run --rm -v "$PWD/sndata:/x" alpine sh -c 'mkdir -p /x/db_data /x/redis_data && chmod 777 /x/db_data /x/redis_data'
  ```
- The same problem can stop MariaDB loading Ratta's database setup file the first time it starts, so the database comes up empty and the service fails. Load the file by hand:
  ```sh
  docker exec -i <mariadb container name> mariadb -u root -p<root password> <database name> < supernotedb.sql
  ```

**5. Let the tablet reach the NAS.** If your tablet is on a separate guest or IoT Wi-Fi, allow it through to the NAS on the Private Cloud's port. Otherwise it can't sync.

**6. Behind a reverse proxy?** If you put it behind one (I use Caddy) and want to view notes on its web page, the proxy has to pass `X-Forwarded-Port` and `X-Forwarded-Host`. Without them, pages hang on "Converting". The tablet syncs fine either way.

Then run this repo's script on the same NAS, as in [Set it up yourself](#set-it-up-yourself). Mount the Daily folder from step 1 as `NOTES` (read only) and the vault as `VAULT`.

### Other ways

The script only needs a folder of `.note` files that stays up to date, so anything that gives you one works.

- **Supernote Cloud** has no desktop sync folder on Linux, so it's harder to use for this.
- **No server at all:** the community [Supernote plugin for Obsidian](https://github.com/philips/supernote-obsidian-plugin) can import and view `.note` files inside Obsidian. It's a different approach (you trigger it inside Obsidian), but it's much less setup.

## 3. The script

It's one Python file, [`super_obsidian.py`](super_obsidian.py), and its only library is Pillow. Here's what it does each round, every 30 seconds:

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

**Optional extra (off unless you switch it on):** it can link the **first mention** of people and notes in your vault. People are the notes in a folder you name, matched by their full name and, when no one else shares it, their first name. Notes are matched by any title of two or more words in the folders you name. A skip list stops it linking your own name or everyday phrases that happen to be note titles. See `AUTOLINK` in the settings below.

### 3e. Save the pictures

Each page that isn't blank is saved as a greyscale PNG at **half size** in `Assets/Supernote/` (you can change the folder), named `Supernote <date> <notebook> p<page>.png`. When it halves the size, it keeps the darkest of every 2 × 2 pixels instead of averaging them, so thin pen strokes don't fade. A Manta page comes out at 960 × 1280 and a Nomad page at 702 × 936. Mine are 5–20 KB each. The note shows them at 500 px wide with `![[name.png|500]]` (you can change that too).

### 3f. Write the block into the daily note

- **If the note already has the markers**, it replaces everything between `<!-- supernote:start -->` and `<!-- supernote:end -->`.
- **If it doesn't** (a note you made yourself), it goes after whatever you've written under the note's first `# ` heading, just before the next horizontal rule (`___`, `---` or `***`). With no rule, it goes at the end of the note.
- **If the note doesn't exist**, it creates one from a template. The built-in one has links to yesterday and tomorrow, the date as the heading, a weather line from [Open-Meteo](https://open-meteo.com/) (free, no key; past days use the historical archive) with the moon phase, and five "on this day in history" items from Wikipedia's free *On this day* feed. You can give it your own template instead. The script fills in the template itself instead of leaving it to Templater, because Templater only runs when you open a note in Obsidian, and a note made by a script on a server would have the template's raw code in it.
- It writes to a temporary file and then renames it over the note, so Obsidian and Syncthing never see a half-written note.

### Things it deliberately doesn't do

- It **never changes anything on the tablet** or in the notebooks.
- It **never deletes** a daily note or a block. If you delete a day's notebook, the text already in that day's note stays.
- It doesn't use AI or any online recognition. Pages without recognised text just get the picture.

## 4. Running it

The repo has everything you need: [`super_obsidian.py`](super_obsidian.py), a [`Dockerfile`](Dockerfile), a [`compose.yaml`](compose.yaml) and an example [`template.md`](template.md). The step-by-step is in [Set it up yourself](#set-it-up-yourself) below.

The log shows one line per day it updates:

```
2026-12-02 07:16:40 2026-12-02: updated daily note from 1 notebook(s), 2 page(s)
```

## 5. Getting the vault to Obsidian

The script writes into the vault on the machine it runs on. Whatever already syncs that vault carries the note to your other devices.

- **The simple way:** the script runs on your own computer, so it writes into the vault Obsidian already uses. If you use **Obsidian Sync**, it uploads the change the next time Obsidian is open on that computer. **iCloud** and **Syncthing** pick it up by themselves.
- **The self-hosted way (mine):** the vault's main copy is on the NAS, and Syncthing keeps it in step with my computers and both tablets. The script writes into the NAS copy, Syncthing passes the change on, and Obsidian on each device reloads the note. Obsidian Sync doesn't fit this way, because it only runs inside the Obsidian app and there's no Obsidian on a NAS.

## Gotchas

| # | Problem | Cause / fix |
|---|---|---|
| 1 | Only the picture comes across, no text | The notebook isn't a real-time recognition one, or recognition hadn't finished when it synced. Close the notebook on the tablet and let it sync again. |
| 2 | A day's notes land on the wrong date | The notebook's name has no date, so the file's change date was used. Name it with the date, or keep the tablet's default timestamp name. |
| 3 | Sync conflicts on the tablet | The same notebook was changed on two tablets between syncs. That's the Supernote sync, not the script. Use one notebook per day per tablet, or let one tablet sync before writing on the other. |
| 4 | My typing in the daily note vanished | It shouldn't, as long as it's outside the markers. Anything typed **inside** the block is replaced on the next rebuild. |
| 5 | Nothing happens after a NAS restart | Check the Private Cloud actually came back. The tablet shows "Sync failed" if it didn't (see [If you have a NAS](#if-you-have-a-nas), point 2). |

# Set it up yourself

You need a folder of `.note` files that stays up to date ([section 2](#2-getting-the-note-files-off-the-tablet)), on a machine that can write to your vault ([section 5](#5-getting-the-vault-to-obsidian)).

## Step 1: get the files

```sh
git clone https://github.com/weedwhitesandwine/super-obsidian.git
cd super-obsidian
```

## Step 2a: the simple way, on your computer

```sh
python3 -m pip install pillow
VAULT="$HOME/Obsidian/MyVault" NOTES="$HOME/Dropbox/Supernote/Note/Daily" python3 super_obsidian.py --once
```

Use your own vault folder and the Dropbox folder from [section 2](#the-simple-way-dropbox). Add any other settings from the table below the same way (`LATITUDE=51.5 LONGITUDE=-0.12 …` in front of `python3`). On Windows, set each one with `set NAME=value` in Command Prompt first. I haven't tried it on Windows.

`--once` does one round and stops. When it does what you want, run it without `--once` and it keeps watching. To have it start by itself when you log in, use a systemd user service on Linux, a launchd agent on a Mac, or Task Scheduler on Windows. Any AI agent can set that up for you.

## Step 2b: the self-hosted way, on a NAS or server with Docker

Open `compose.yaml` and change the two folder paths on the left of the `volumes:` lines:

| # | Line | Change it to |
|---|---|---|
| 1 | `/path/to/your/vault:/vault` | your Obsidian vault folder on this machine |
| 2 | `/path/to/Supernote/Note/Daily:/daily:ro` | the folder your daily notebooks sync into. For Private Cloud that's `<data folder>/<your account email>/Supernote/Note/Daily`. |

Then go through the settings in the same file (the table below explains each one). At the very least:

- set `TZ` to your time zone, so "today" is your today;
- set `user:` to a user and group that's allowed to write to your vault (`id` on the machine shows yours);
- set `LATITUDE`/`LONGITUDE` for the weather line, or delete those two lines if you don't want weather.

Then start it:

```sh
docker compose up -d --build
docker compose logs -f        # watch it work; Ctrl+C to stop watching
```

**Try it on a copy first.** Point `VAULT` at an empty test folder and `NOTES` at a copy of a few notebooks, run `--once`, and check what it writes before you let it near your real vault. To make it redo every day from scratch, delete `state.json` (in `./data` with Docker, next to the script otherwise).

## The settings

Only `VAULT` and `NOTES` are required. Everything else has a default.

| # | Setting | Default | What it does |
|---|---|---|---|
| 1 | `VAULT` | (required) | Your Obsidian vault folder. |
| 2 | `NOTES` | (required) | The folder of daily notebooks. Subfolders are included. Read only is fine. |
| 3 | `DAILY_FOLDER` | `Daily` | Your daily notes folder, inside the vault. |
| 4 | `DAILY_NAME` | `%Y-%m-%d` | Daily note file name, in [strftime](https://strftime.org/) codes, without `.md`. Match Obsidian's Daily notes setting: Obsidian's `YYYY-MM-DD` is `%Y-%m-%d`, `DD-MM-YYYY` is `%d-%m-%Y`. Use a `/` for subfolders, for example `%Y/%Y-%m-%d`. |
| 5 | `TITLE_FORMAT` | `%A, %B %d, %Y` | The heading of a new note (`Wednesday, December 02, 2026`). `%d %B %Y` gives `02 December 2026`. |
| 6 | `TEMPLATE` | (built in) | Your own template for new notes, as a path inside the vault, for example `Templates/Supernote daily.md`. See below. |
| 7 | `PICS_FOLDER` | `Assets/Supernote` | Where page pictures go, inside the vault. |
| 8 | `PICTURE_WIDTH` | `500` | How wide pictures show in the note, in pixels. Empty = full width. |
| 9 | `LATITUDE`, `LONGITUDE` | (none) | Where the weather comes from, in decimal degrees (London is `51.5`, `-0.12`). Leave them out for no weather. |
| 10 | `PLACE` | (none) | Optional name in front of the weather line (`London: ☁️ Overcast…`). |
| 11 | `AUTOLINK` | `0` | `1` switches on the automatic links. |
| 12 | `PEOPLE_FOLDER` | (none) | For `AUTOLINK`: the folder of your people notes. A note's name comes from a `name:` property in its frontmatter, or else its file name. |
| 13 | `LINK_FOLDERS` | (none) | For `AUTOLINK`: folders whose note titles get linked, separated by commas. `.` means the top of the vault. Only titles of two or more words are used, so single common words don't turn into links. |
| 14 | `NO_LINK` | (none) | For `AUTOLINK`: names and titles never to link, separated by commas. Put your own first name here, or every "I" note will link to you. |
| 15 | `TZ` | the machine's | Your time zone, for example `Europe/London` or `America/New_York`. |
| 16 | `INTERVAL` | `30` | Seconds between checks. |
| 17 | `SETTLE` | `20` | A notebook must be unchanged this many seconds before it's read, so a sync in progress is left alone. |
| 18 | `QUIET` | `180` | A daily note must be unchanged this many seconds before it's written to, so it never writes over you while you're typing. |
| 19 | `STATE` | `state.json` beside the script | Where it remembers what it has done. |

## Your own template

Copy [`template.md`](template.md) into your vault, change it however you like, and set `TEMPLATE` to its path inside the vault. These placeholders are filled in:

| # | Placeholder | Becomes |
|---|---|---|
| 1 | `{{supernote}}` | The block of handwriting and pictures. Put it where you want it. Without it, the block goes after the heading (see 3f). |
| 2 | `{{title}}` | The date in `TITLE_FORMAT`. |
| 3 | `{{date}}` | The date as `2026-12-02`, handy for a `created:` property. |
| 4 | `{{yesterday}}`, `{{tomorrow}}`, `{{last_year}}` | The names of those days' notes, ready to put in `[[ ]]`. |
| 5 | `{{weather}}` | The weather line (empty if `LATITUDE`/`LONGITUDE` aren't set). |
| 6 | `{{history}}` | Five "on this day in history" items. |

Anything else in the template, such as frontmatter, headings, Bases or Dataview blocks, is copied as it is. Templater code (`<% … %>`) is **not** run, so take it out of the copy you give the script.

**If you'd rather Obsidian made your daily notes:** the script only creates a note when the day doesn't have one yet. If your note already exists, for example because you open today's note in Obsidian each morning, the script just adds its block to it.

## Things you might want to change in the code

The script is meant to be read and changed. The parts most likely to need it are:

| # | What | Where in `super_obsidian.py` |
|---|---|---|
| 1 | Dates in notebook names in some other form | `day_of()` |
| 2 | Where the block goes in a note that has no markers yet | `put_section()` |
| 3 | The weather line's look, or Fahrenheit and mph | `weather()` (Open-Meteo takes `&temperature_unit=fahrenheit&wind_speed_unit=mph`) |
| 4 | History in another language | `history()`: change `en.wikipedia.org` to `de.`, `fr.`, `ja.` and so on |
| 5 | How lines are joined into paragraphs | `reflow()` |
| 6 | Picture names or size | `png()` and the `name = …` line in `once()` |
| 7 | Other or newer Supernote models | `SIZES` (page size per `APPLY_EQUIPMENT` code). Anything unknown is treated as a Manta. |

## Credits

- **Ratta / Supernote** for the Private Cloud and for storing recognised text inside the file, which makes all of this possible.
- **[jya-dev/supernote-tool](https://github.com/jya-dev/supernote-tool)** and **[allenporter/supernote](https://github.com/allenporter/supernote)** for documenting the `.note` format.
- **[Open-Meteo](https://open-meteo.com/)** for weather and **Wikipedia's *On this day* feed** for the history items.

If you build your own version, or find a format change on newer firmware, I'd like to hear about it. Open an issue.

## Licence

MIT. See [LICENSE](LICENSE).
