# music-tools

Small tools for a self-hosted music library. The scheduled ones are one-shots
for cron: each does its job, logs what it did, and exits. The ones you use by
hand have a small web UI as well as commands. Standard library only.

- **`deemix`: follow favourite artists.** Every album, EP and single that an
  artist favourited on Deezer releases is queued in a
  [deemix](https://github.com/bambanah/deemix) server on the day it comes out.
  A replacement for Lidarr's "monitor artist", driven by the Deezer account
  deemix is already logged in to.
- **`deemix`: keep deemix logged in.** deemix stores one Deezer login cookie
  (the ARL). When Deezer stops accepting it, every download fails until
  someone pastes a new one. music-tools keeps the last ARL that worked and
  gives it back when deemix loses it, and tells you when only a fresh one
  will do.
- **`artist`: tell artists apart.** Many artists share a name. Artists are
  always named by id, and `artist search` shows the evidence to pick the right
  one.
- **`links`: one album in two categories.** Put an artist, an album or a song
  of one library category into another as a link, not a copy: Frozen lives in
  Soundtracks and shows up in Kids too. Every link is listed, hand-made and
  broken ones included, with a Remove button.
- **`serve`: the web UI.** Links, artist search and favouriting, what is
  followed and queued, and deemix's login, in a browser (phone too).

Filing downloads into a library is
[music-sort](https://github.com/jhaycr/music-sort)'s job (to fold in here
later). For Bandcamp purchases, [BandcampSync](https://github.com/meeb/bandcampsync)
already does the job well and can drop them in the same place.

> **Personal project, no support.** Built largely with AI code-generation tools
> to scratch my own itch. Shared in case it's useful to you too. Issues and
> feature requests are welcome and I read them all, but responses and fixes
> happen on hobby-project time. Review and test before relying on it.

## Quick start

music-tools talks to deemix over its web API and reads deemix's config
folder for the stored login. Run it next to deemix, on the same Docker
network, with deemix in single-user mode (its default).

```yaml
services:
  music-tools:
    image: ghcr.io/jhaycr/music-tools:latest
    user: 1000:1000
    restart: "no"            # a one-shot: cron starts it (docker start -a music-tools)
    volumes:
      - ./music-tools:/config                    # its state (SQLite) and the kept login
      - ./deemix/config:/deemix:ro               # deemix's config folder, for login.json
      - ./music:/music:ro                        # optional: the library, for artist search
    environment:
      DEEMIX_URL: http://deemix:6595
      # APPRISE_URL: http://apprise:8000/notify/<key>   # optional
```

The default command is `run`: every scheduled tool, each on its own (today,
`deemix run`). From the host's crontab, every hour:

```
17 * * * * docker start -a music-tools
```

The web UI is the same image running `serve`, as a second service. It has no
sign-in of its own: publish it on loopback or a private network and put one in
front (Authentik, a VPN). It writes links into the library, so its library
mount is read-write.

```yaml
  music-tools-web:
    image: ghcr.io/jhaycr/music-tools:latest
    command: serve
    user: 1000:1000
    restart: unless-stopped
    ports:
      - "127.0.0.1:8000:8000"
    volumes:
      - ./music-tools:/config
      - ./deemix/config:/deemix:ro
      - ./music:/music                           # read-write: links are written here
    environment:
      DEEMIX_URL: http://deemix:6595
      MT_LINKS_EXCLUDE: Family                   # optional: categories another tool owns
```

## Commands

```
music-tools run                           every scheduled tool, each on its own (the default)
music-tools deemix run                    deemix arl restore if needed, then deemix follow
music-tools deemix follow [--dry-run]     queue new releases of the favourite artists
music-tools deemix arl check              does deemix's stored login still work?
music-tools deemix arl restore            give deemix back the last login that worked, if it lost it
music-tools deemix favorite add ID        favourite an artist: Deezer artist id or URL, or a
                                          MusicBrainz artist id. Never a name
music-tools deemix status                 artists followed, latest releases queued
music-tools artist search NAME            Deezer artists of that name, told apart (below)
music-tools links list                    every link between categories, broken ones too
music-tools links add PATH CATEGORY       link Category/Artist[/Album[/song]] into another category
music-tools links remove LINK             remove a link (only a link)
music-tools serve [--host H] [--port N]   the web UI for all but the scheduled tools
```

`docker exec` does not work on a stopped one-shot container; use
`docker compose run --rm music-tools artist search she`.

## When something is wrong

Every event is one line in the log, `<UTC time> <INFO|WARN|ERROR> <tool>: <message>`;
alert on `ERROR`. `run` runs each tool on its own: one failing, or crashing
outright (logged with its traceback), never stops the others, and `run` exits
1 naming the ones that failed.

| Situation | What happens |
|---|---|
| deemix's login gone, the kept one still works | deemix is given the kept one back; one notification |
| login expired, and the kept one too | `ERROR` saying to paste a fresh ARL; nothing is queued; deemix's stored login is left alone; one alert while it lasts |
| deemix's session won't log in while queueing | `ERROR`; deemix's login, which that wiped, is put back in the same run; the releases queue next run |
| Deezer can't be reached | `ERROR`; deemix's login is left alone (an outage is not an expired login) |
| a release deemix won't queue | `ERROR` for that release; the rest queue; it is tried again next run |
| `artist search` without a working login | `WARN`; the search runs, favourites just aren't marked |

Each problem is also notified once (with `APPRISE_URL`), not on every run
while it lasts. Credentials are never printed: messages name the setting or
the file, never its contents.

## Telling artists apart

Many artists share a name: Deezer has at least four called "She". So
music-tools never takes a name for an artist, only an id:

- a **Deezer artist id** (or `deezer.com/artist/...` URL), which is what the
  account's favourites hold;
- a **MusicBrainz artist id**, as in a library tagged by Picard or beets. It is
  resolved by MusicBrainz's own Deezer link, then Wikidata's, then by the
  release titles both catalogues share, and refused when no match is clear.

`artist search` shows the evidence for each match:

```
$ music-tools artist search she

She  Deezer 117840782  * a favourite
  367 fans, 23 releases
  latest: Salvo (single, 2025-05-02); Chiptronica (single, 2025-03-10); ...
  MusicBrainz 99e34e68-0320-4c3e-901d-0a307ed504a4: Polish electronic musician
    based in Sweden, Person, Sweden, from 1983 (22 release titles in common)
  Wikipedia: she is a musical project formed in 2003 by ...
  in your library: General/she (18 of its 30 albums are this artist's)

SHE  Deezer 365804512
  7 fans, 6 releases
  latest: Rain All Over Me (single, 2026-08-14); ...
```

The library line needs the library mounted read-only at `/music`
(`MT_LIBRARY`), laid out `<Category>/<Artist>/<Album (Year)>`. Folders are
matched by album titles, and a folder of that name that none of the matches
accounts for is listed too.

## How following works

- **An artist is followed from the day it is favourited**, on the first run
  or any later one: everything it has already released is recorded as a
  baseline, and nothing of it downloads. From then on, its new releases do.
- Albums, EPs and singles; not compilations. Deezer often lists the explicit
  and clean versions of a release separately: the explicit one is taken. A
  release dated in the future waits for its day.
- At most 100 releases are queued a run (`MT_MAX_QUEUE`); the rest wait for
  the next run. A release deemix would not queue is tried again next run.
- Unfavouriting an artist stops it being followed. Its downloads stay.

Downloads land wherever deemix's settings say, as if you had queued them in
the web UI.

## How the login is kept

1. Each run checks deemix's stored ARL (`login.json`) against Deezer. One
   that logs in is kept in `MT_ARL_KEEP` (owner-only).
2. If Deezer can't be reached, nothing happens: that is not an expired login.
3. If deemix's login is gone or no longer logs in, but the kept ARL still
   does, deemix is given the kept one back (`/api/loginArl`; in single-user
   mode deemix saves it), and music-tools confirms it was saved. Any failed
   `/api/loginArl`, even a passing network error inside deemix, makes deemix
   forget its stored login while the ARL itself is still good; this undoes
   that. When it happens while queueing, deemix is given the kept ARL back in
   the same run (and its session is not retried once per release, which would
   wipe it again each time); the releases are queued next run.
4. Otherwise the login has really expired: log deemix in with a fresh ARL
   from a browser (the `arl` cookie on deezer.com), and the next run keeps
   that one. An ARL that doesn't log in is never handed to deemix, because a
   failed `/api/loginArl` would make deemix forget its stored login.

There is no email-and-password renewal: Deezer refuses the email login
deemix's own login page uses (HTTP 403 for its app, for every account, since
October 2026).

The ARL is never logged or printed.

## Links between categories

- **A link sits at the same place in the other category.**
  `Soundtracks/Various Artists/Frozen (2013)` linked into Kids is
  `Kids/Various Artists/Frozen (2013)`. An artist link covers every album the
  artist gets later; a song link makes plain artist and album folders above
  it and links just the file.
- **Links are relative** (`../../Soundtracks/...`), so they resolve the same
  on the host and in any container that mounts the library elsewhere.
- **Only symlinks are written**, and the plain folders a song link needs.
  Nothing already there is replaced: a real folder in the way, an existing
  link, or a place already covered by a link above it. Linking a link links
  what that one points at.
- **Remove deletes only the link**, then any folder above it left empty, never
  the category and never what the link pointed at.
- [music-sort](https://github.com/jhaycr/music-sort) counts a folder of links
  as no home of the artist, so a link never makes it ask about an artist twice.

## The web UI

`serve` has four pages: **Links** (browse or search the library, add to a
category, every link with Remove), **Artists** (`artist search` side by side,
with a Favourite button), **Following** (`deemix status`) and **Deezer login**
(check it; put the last working login back). The scheduled tools stay with
cron. Forms post and redirect back, so it works without JavaScript; a POST
whose `Origin` names another site is refused. Links also have a JSON API:

```
GET    /api/links                       every link: path, target, kind, broken
POST   /api/links  {"path", "category"} make a link (201), or {"error"} (400)
DELETE /api/links?link=<path>           remove a link
GET    /healthz
```

And read-only JSON of playlists to copy, for a tool that builds playlists in
your own player from them:

```
GET    /api/deezer/playlists            the Deezer account's own playlists: id, title, songs
GET    /api/deezer/playlists/<id>       one of them, its songs in order (private ones too)
GET    /api/spotify/playlists/<id>      a PUBLIC Spotify playlist, by its id
```

Deezer's come through deemix's login, so only that account's own playlists are
served (404 for any other). Spotify's need no login: the page a shared link opens
lists the songs. A private Spotify playlist, and the songs its owner hid, are not
on that page, so nothing here can see them.

And one write, for a tool that picks songs to download:

```
POST   /api/deemix/queue  {"tracks": [3135556, "https://www.deezer.com/track/916424"]}
                          queue Deezer tracks in deemix: {"queued": [ids], "failed": [{"id", "error"}]}
```

It takes tracks only, as ids or `deezer.com/track/<id>` links (with or without a
language part), at most `MT_MAX_QUEUE` a request; an album, playlist or anything
else is refused whole (400). deemix's login is checked first (503 when it is
broken), and a track deemix refuses is listed in `failed` while the rest still
queue. If deemix's session fails to log in, which wipes its stored login, the
last login that worked is put back in the same request, as `deemix follow` does.

## Settings

| Variable | Default | |
|---|---|---|
| `DEEMIX_URL` | `http://deemix:6595` | deemix's web server |
| `DEEMIX_LOGIN` | `/deemix/login.json` | deemix's stored login |
| `MT_DB` | `/config/music-tools.db` | state |
| `MT_ARL_KEEP` | `/config/last-good-arl` | the last ARL that logged in, to restore a wiped login |
| `MT_BITRATE` | deemix's own | e.g. `9` FLAC, `3` MP3 320 |
| `MT_MAX_QUEUE` | `100` | releases queued per run, and tracks per `/api/deemix/queue` request |
| `MT_LIBRARY` | `/music` | the library, `<Category>/<Artist>/<Album>`: read by `artist search`, written by `links` |
| `MT_LINKS_EXCLUDE` | none | categories `links` never shows or touches, comma-separated (another tool's output) |
| `MT_WEB_HOST`, `MT_WEB_PORT` | `0.0.0.0`, `8000` | where `serve` listens |
| `APPRISE_URL` | unset | an apprise-api `/notify/<key>` URL |

Notifications: releases queued, a login restored, and problems (each problem
once, not on every run while it lasts).

## Development

```
python -m pytest -q
```

Standard library only. The tests run against a fake Deezer, MusicBrainz and
deemix, build a small library in a temp folder for `links`, and drive the web
UI over HTTP.
