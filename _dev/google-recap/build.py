"""Read a Google Takeout export and write private/google/<name>/data.js (window.RECAP) for private/google/recap.html.
Update the live page with:  bash _dev/google-recap/update.sh <unzipped Takeout folder> <name>

Usage:  py -I build.py D:/takeout crafty [out.js]
Every product is optional: a missing folder is skipped. What to tick in Takeout, and the phone-only Timeline file: README.md.
"""
import collections, concurrent.futures, csv, datetime as dt, html, json, os, re, sys, unicodedata, urllib.request
from urllib.parse import urlparse, parse_qs

ROOT, NAME = sys.argv[1], sys.argv[2]
T = os.path.join(ROOT, 'Takeout') if os.path.isdir(os.path.join(ROOT, 'Takeout')) else ROOT
OUT = sys.argv[3] if len(sys.argv) > 3 else os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'private', 'google', NAME, 'data.js')  # gitignored: personal, server-only
TOP = 10
FOUND, WARN = {}, []  # what was read / what needs a re-export; both printed and shown in the page footer

# ---------- time: everything ends up as naive UK local time (no tzdata on this machine; same rule as discord-recap) ----------
def _last_sunday(y, m):
    d = dt.date(y, m, 31)
    return d - dt.timedelta(days=(d.weekday() + 1) % 7)

_BST = {}
def uk(t):  # t: naive UTC datetime
    if t.year not in _BST:
        _BST[t.year] = (dt.datetime.combine(_last_sunday(t.year, 3), dt.time(1)), dt.datetime.combine(_last_sunday(t.year, 10), dt.time(1)))
    s, e = _BST[t.year]
    return t + dt.timedelta(hours=1) if s <= t < e else t

def iso(s):  # '2024-03-01T12:00:00.123Z' or '...+01:00' -> UK local
    t = dt.datetime.strptime(s[:19], '%Y-%m-%dT%H:%M:%S')
    m = re.search(r'([+-])(\d\d):?(\d\d)$', s)
    if m:
        off = dt.timedelta(hours=int(m[2]), minutes=int(m[3]))
        t = t - off if m[1] == '+' else t + off
    return uk(t)

def epoch(sec):
    return uk(dt.datetime(1970, 1, 1) + dt.timedelta(seconds=float(sec)))

assert iso('2024-07-01T12:00:00.000Z') == dt.datetime(2024, 7, 1, 13) and iso('2024-01-01T12:00:00+01:00') == dt.datetime(2024, 1, 1, 11)

# ---------- accumulators: P['all' | 'YYYY' | 'YYYY-MM'] ----------
def new_period():
    return {'n': collections.Counter(), 'top': collections.defaultdict(collections.Counter), 'heat': {}}

P = collections.defaultdict(new_period)
UNDATED = collections.Counter()
LAST = [None]  # newest dated entry

def hit(t, metric, n=1, heat=False, **tops):
    """Add n to metric (and to each named top list) for t's month, year and all time. t=None: all time only."""
    if t is None:
        UNDATED[metric] += n
    elif LAST[0] is None or t > LAST[0]:
        LAST[0] = t
    for k in ('all',) if t is None else ('all', str(t.year), f'{t.year}-{t.month:02}'):
        p = P[k]
        p['n'][metric] += n
        for name, item in tops.items():
            if item:
                p['top'][name][item] += n
        if heat:
            p['heat'].setdefault(metric, [[0] * 24 for _ in range(7)])[t.weekday()][t.hour] += 1

# ---------- reading ----------
def load(*parts):
    try:
        with open(os.path.join(*parts), encoding='utf-8') as f:
            return json.load(f)
    except (FileNotFoundError, NotADirectoryError):
        return None

ZONE = {'UTC': 0, 'GMT': 0, 'CET': 1, 'CEST': 2, 'BST': 1}  # Takeout labels its HTML "CET" all year: checked against Chrome's UTC history, it is a fixed +1

def _txt(s):
    return html.unescape(re.sub(r'<[^>]+>', '', s)).replace('\xa0', ' ').strip()

def activity_html(path):
    """Takeout's default HTML activity pages, turned into the same dicts as its JSON: header, title, titleUrl, subtitles, details, time (UTC)."""
    try:
        with open(path, encoding='utf-8') as f:
            s = f.read().replace('\u202f', ' ')
    except FileNotFoundError:
        return None
    out, bad = [], collections.Counter()
    for c in s.split('<div class="outer-cell')[1:]:
        head = re.search(r'mdl-typography--title">(.*?)<br>', c)
        body = re.search(r'body-1">(.*?)</div>', c, re.S)
        parts = [x for x in (body[1] if body else '').split('<br>') if x.strip()]
        m = parts and re.fullmatch(r'(\w{3} \d+, \d{4}, \d+:\d\d:\d\d [AP]M) ([A-Z]{2,5})', parts[-1].strip())
        if not m or m[2] not in ZONE:
            bad[m[2] if m else 'no date'] += 1
            continue
        t = dt.datetime.strptime(m[1], '%b %d, %Y, %I:%M:%S %p') - dt.timedelta(hours=ZONE[m[2]])
        cap = c.split('<b>Details:</b>', 1)[1].split('<b>', 1)[0] if '<b>Details:</b>' in c else ''
        link = re.search(r'<a href="([^"]*)"', parts[0])
        title = _txt(parts[0])
        e = {'header': _txt(head[1]) if head else '', 'title': ('Viewed ' if parts[0].lstrip().startswith('<a') and not title.startswith('Viewed ') else '') + title,
             'time': t.strftime('%Y-%m-%dT%H:%M:%SZ'), 'subtitles': [{'name': _txt(x)} for x in parts[1:-1]],
             'details': [{'name': _txt(x)} for x in re.findall(r'&emsp;(.*?)<br>', cap)]}
        if link:
            e['titleUrl'] = html.unescape(link[1])
        out.append(e)
    if bad:
        WARN.append(f'{os.path.relpath(path, T)}: skipped {sum(bad.values())} entries ({dict(bad)})')
    return out

def activity(product):
    """My Activity/<product>/MyActivity.json, or the .html Takeout gives by default."""
    d = os.path.join(T, 'My Activity', product)
    j = load(d, 'MyActivity.json')
    if j is None:
        j = activity_html(os.path.join(d, 'MyActivity.html'))
    if j:
        FOUND[f'My Activity/{product}'] = len(j)
    return j or []

def real_url(u):  # My Activity wraps some links as google.com/url?q=<real>
    if u and '/url?' in u:
        u = parse_qs(urlparse(u).query).get('q', [u])[0]
    return u

def site(u):
    h = urlparse(real_url(u) or '').hostname or ''
    return h[4:] if h.startswith('www.') else h or None

# ---------- products ----------
HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, 'cache', 'videos.json')  # gitignored: video id -> [1 Short / 0 not, length s], or -1 gone; saves ~1000 API calls per rebuild

def secs_of(duration):  # ISO 8601 'PT1M43S' -> 103; live streams are 'P0D' -> 0
    m = re.fullmatch(r'P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?', duration or '')
    return sum(int(x or 0) * k for x, k in zip(m.groups(), (86400, 3600, 60, 1))) if m else 0

def is_short(secs, w, h):
    """A Short is vertical or square and at most 3 minutes (Takeout doesn't say; the Data API's player size does)."""
    return 0 < secs <= 180 and int(h or 0) >= int(w or 1)

assert secs_of('PT1M43S') == 103 and secs_of('PT1H2S') == 3602 and secs_of('P0D') == 0
assert is_short(103, 400, 400) and is_short(5, 400, 711) and not is_short(356, 400, 711) and not is_short(74, 400, 225) and not is_short(0, 400, 711)

def video_info(ids):
    """id -> [1 if Short else 0, length in seconds] via YouTube Data API videos.list (50 ids per call, 1 quota unit each). Gone videos: -1; failed lookups: missing."""
    cache = {k: v for k, v in (load(CACHE) or {}).items() if v == -1 or isinstance(v, list)}  # the first cache held only 0/1: those get looked up again
    todo = sorted(i for i in ids if i not in cache)
    try:
        key = re.search(r"\$youtubekey\s*=\s*['\"]([^'\"]+)", open(os.path.join(HERE, '..', '..', 'php', 'config.php')).read())[1]
    except (FileNotFoundError, TypeError):
        key = None
    if todo and not key:
        WARN.append(f'No $youtubekey in php/config.php: {len(todo)} videos not checked for Shorts, counted as videos')
        todo = []
    def fetch(batch):
        url = 'https://www.googleapis.com/youtube/v3/videos?part=contentDetails,player&maxWidth=400&id=' + ','.join(batch) + '&key=' + key
        with urllib.request.urlopen(url, timeout=30) as r:
            got = {}
            for v in json.load(r).get('items', []):
                sec = secs_of(v['contentDetails'].get('duration'))
                got[v['id']] = [int(is_short(sec, v['player'].get('embedWidth'), v['player'].get('embedHeight'))), sec]
        return {i: got.get(i, -1) for i in batch}
    if todo:
        print(f'  checking {len(todo)} videos for Shorts...', flush=True)
        failed, err = 0, None
        with concurrent.futures.ThreadPoolExecutor(8) as pool:
            for f in concurrent.futures.as_completed([pool.submit(fetch, todo[i:i + 50]) for i in range(0, len(todo), 50)]):
                try:
                    cache.update(f.result())
                except OSError as e:  # quota or network: those stay unchecked, counted as videos, retried next build
                    failed, err = failed + 1, e
        if failed:
            WARN.append(f'Shorts lookup failed for {failed} batches of 50 ({err}); they count as videos until a rebuild')
        os.makedirs(os.path.dirname(CACHE), exist_ok=True)
        with open(CACHE, 'w', encoding='utf-8') as f:
            json.dump(cache, f, separators=(',', ':'))
    return {i: cache[i] for i in ids if i in cache}

UNKNOWN_LEN = 600  # deleted video, length unknown: count at most 10 min
LIVE_LEN = 4 * 3600  # live streams report no length

def estimate(watches, info):
    """Seconds watched per entry: each video runs until the next one starts, but no longer than its own length. watches: sorted (t, id, short)."""
    out = []
    for (t, i, short), nxt in zip(watches, watches[1:] + [None]):
        gap = (nxt[0] - t).total_seconds() if nxt else float('inf')
        v = info.get(i)
        out.append(min(gap, (v[1] or LIVE_LEN) if isinstance(v, list) else UNKNOWN_LEN))
    return out

_t0 = dt.datetime(2026, 1, 1, 20)
assert estimate([(_t0, 'a', 0), (_t0 + dt.timedelta(minutes=4), 'b', 1), (_t0 + dt.timedelta(hours=3), 'c', 0)],
                {'a': [0, 600], 'b': [1, 30], 'c': -1}) == [240, 30, UNKNOWN_LEN]  # cut short by the next video / full Short / gone video

def watch_time(watches, info):
    watches.sort(key=lambda w: w[0])
    for (t, _, short), secs in zip(watches, estimate(watches, info)):
        hit(t, 'yt_short_hours' if short else 'yt_video_hours', secs / 3600)
    if watches:
        YT_SPAN[:] = [watches[0][0].date().isoformat(), watches[-1][0].date().isoformat()]

YT_SPAN = []  # first and last day of the watch history, so the page can divide by days covered

def youtube():
    yt = os.path.join(T, 'YouTube and YouTube Music')
    h = lambda n: load(yt, 'history', n + '.json') or activity_html(os.path.join(yt, 'history', n + '.html')) or []
    rows = h('watch-history') + h('search-history')
    if rows:
        FOUND['YouTube history'] = len(rows)
    else:
        rows = activity('YouTube')
    rows = [e for e in rows if not any(d.get('name') == 'From Google Ads' for d in e.get('details', []))]
    vid_id = lambda e: (re.search(r'[?&]v=([\w-]{11})', e.get('titleUrl') or '') or [None, None])[1]
    info = video_info({vid_id(e) for e in rows if e.get('title', '').startswith('Watched ') and e.get('header') != 'YouTube Music'} - {None})
    watches = []
    for e in rows:
        title, t = e.get('title', ''), iso(e['time'])
        ch = (e.get('subtitles') or [{}])[0].get('name')
        if title.startswith('Watched '):
            vid = title[8:] if e.get('titleUrl') and not title[8:].startswith('http') else None  # removed/private videos have no usable name
            if e.get('header') == 'YouTube Music':
                hit(t, 'ytm_plays', heat=True, ytm_artist=ch and ch.removesuffix(' - Topic'), ytm_song=vid)
            else:
                short = isinstance(info.get(vid_id(e)), list) and info[vid_id(e)][0] == 1
                watches.append((t, vid_id(e), short))
                if short:
                    hit(t, 'yt_shorts', heat=True, yt_short_channel=ch, yt_short=vid)
                else:
                    hit(t, 'yt_watched', heat=True, yt_channel=ch, yt_video=vid)
        elif title.startswith('Searched for '):
            hit(t, 'yt_searches', yt_search=title[13:].strip().lower())
    watch_time(watches, info)
    try:
        with open(os.path.join(yt, 'subscriptions', 'subscriptions.csv'), encoding='utf-8-sig') as f:
            hit(None, 'yt_subs', sum(1 for _ in csv.DictReader(f)))
    except FileNotFoundError:
        pass

def chrome():
    # Chrome/History.json (synced, recent months, every visit) wins where it exists;
    # My Activity (years back, but thinner) fills in only before it starts, so nothing counts twice
    hist = (load(T, 'Chrome', 'History.json') or {}).get('Browser History', [])
    if hist:
        FOUND['Chrome/History.json'] = len(hist)
    start = None
    for e in hist:
        t = epoch(e['time_usec'] / 1e6)
        start = min(start or t, t)
        hit(t, 'web_visits', heat=True, site=site(e.get('url')))
    for e in activity('Chrome'):
        if e.get('title', '').startswith('Visited '):
            t = iso(e['time'])
            if not start or t < start:
                hit(t, 'web_visits', heat=True, site=site(e.get('titleUrl')))

KIND = {**dict.fromkeys('doc docx odt rtf txt pdf md'.split(), 'Documents'), **dict.fromkeys('xls xlsx ods csv'.split(), 'Spreadsheets'),
        **dict.fromkeys('ppt pptx odp'.split(), 'Slides'), **dict.fromkeys('jpg jpeg png gif webp heic bmp svg'.split(), 'Images'),
        **dict.fromkeys('mp4 mov webm mkv avi'.split(), 'Videos'), **dict.fromkeys('mp3 wav ogg flac m4a'.split(), 'Audio'),
        **dict.fromkeys('zip rar 7z gz'.split(), 'Archives')}

def drive():
    files = []
    for dp, _, fs in os.walk(os.path.join(T, 'Drive')):
        files += [os.path.join(dp, f) for f in fs]
    if not files:
        return
    FOUND['Drive files'] = len(files)
    now = dt.datetime.now().timestamp()
    if sum(now - os.path.getmtime(f) < 2 * 86400 for f in files) > len(files) * .9:
        WARN.append('Drive file dates look like the unzip time: unzip with a tool that keeps dates (Windows Explorer or 7-Zip do)')
    for f in files:
        st = os.stat(f)
        t = dt.datetime.fromtimestamp(st.st_mtime)  # this PC runs on UK time already
        kind = KIND.get(f.rsplit('.', 1)[-1].lower() if '.' in os.path.basename(f) else '', 'Other')
        hit(t, 'drive_files', drive_kind=kind)
        hit(t, 'drive_mb', st.st_size / 1e6, drive_kind_mb=kind)

def _place(name, sem, lat, lng):  # Timeline phone exports have no place names, only a type and coordinates
    if name:
        return name
    if sem in ('HOME', 'WORK', 'INFERRED_HOME', 'INFERRED_WORK'):
        return sem.replace('INFERRED_', '').title()
    return f'{lat:.3f}, {lng:.3f}' if lat is not None else None

def _latlng(v):  # '51.5°, -0.12°' or 'geo:51.5,-0.12' or {'latLng': ...}
    if isinstance(v, dict):
        v = v.get('latLng', '')
    n = re.findall(r'-?\d+\.?\d*', str(v or ''))
    return (float(n[0]), float(n[1])) if len(n) >= 2 else (None, None)

def _visit(t, hours, place):
    hit(t, 'map_visits', place=place)
    hit(t, 'map_hours', hours, place_h=place)

def _trip(t, km, how):
    hit(t, 'map_trips')
    hit(t, 'map_km', km, travel=(how or 'unknown').replace('IN_', '').replace('_', ' ').lower())

def timeline():
    first = None
    # phone export (Settings > Location > Timeline > Export), dropped next to Takeout; first one found wins
    src = next(((d, fn) for d in dict.fromkeys((ROOT, T)) for fn in ('Timeline.json', 'location-history.json') if os.path.isfile(os.path.join(d, fn))), None)
    if src:
        for d, fn in [src]:
            j = load(d, fn)
            segs = j.get('semanticSegments', []) if isinstance(j, dict) else j
            FOUND[fn] = len(segs)
            for s in segs:
                if 'startTime' not in s:
                    continue
                t, end = iso(s['startTime']), iso(s.get('endTime', s['startTime']))
                first = min(first or t, t)
                if 'visit' in s:
                    c = s['visit'].get('topCandidate', {})
                    _visit(t, (end - t).total_seconds() / 3600, _place(None, c.get('semanticType'), *_latlng(c.get('placeLocation'))))
                elif 'activity' in s:
                    a = s['activity']
                    _trip(t, float(a.get('distanceMeters') or 0) / 1000, (a.get('topCandidate') or {}).get('type'))
    # old Takeout Timeline (before it moved to phones): only months before the phone export starts, so nothing counts twice
    for name in ('Location History (Timeline)', 'Location History'):
        sem = os.path.join(T, name, 'Semantic Location History')
        n = 0
        for dp, _, fs in os.walk(sem):
            for f in fs:
                for o in (load(dp, f) or {}).get('timelineObjects', []):
                    v, a = o.get('placeVisit'), o.get('activitySegment')
                    dur = (v or a or {}).get('duration', {})
                    ts = dur.get('startTimestamp') or dur.get('startTimestampMs')
                    if not ts:
                        continue
                    t = iso(ts) if 'T' in str(ts) else epoch(int(ts) / 1000)
                    te = dur.get('endTimestamp') or dur.get('endTimestampMs') or ts
                    end = iso(te) if 'T' in str(te) else epoch(int(te) / 1000)
                    if first and t >= first:
                        continue
                    n += 1
                    if v:
                        loc = v.get('location', {})
                        lat, lng = loc.get('latitudeE7'), loc.get('longitudeE7')
                        _visit(t, (end - t).total_seconds() / 3600, _place(loc.get('name'), loc.get('semanticType'), lat and lat / 1e7, lng and lng / 1e7))
                    else:
                        _trip(t, (a.get('distance') or 0) / 1000, a.get('activityType'))
        if n:
            FOUND[name + '/Semantic Location History'] = n

def maps():
    timeline()
    mp = os.path.join(T, 'Maps (your places)')
    saved = (load(mp, 'Saved Places.json') or {}).get('features', [])
    reviews = (load(mp, 'Reviews.json') or {}).get('features', [])
    if saved or reviews:
        FOUND['Maps (your places)'] = len(saved) + len(reviews)
        hit(None, 'map_saved', len(saved))
        hit(None, 'map_reviews', len(reviews))
    for e in activity('Maps'):
        title = e.get('title', '')
        for pre, metric, top in (('Searched for ', 'map_searches', 'map_search'), ('Directions to ', 'map_directions', 'map_dest'), ('Viewed ', 'map_viewed', 'map_place')):
            if title.startswith(pre) and title != 'Viewed your Timeline':
                hit(iso(e['time']), metric, **{top: title[len(pre):].removeprefix('area around ')})

VID = {'mp4', 'mov', 'webm', 'mkv', 'avi', '3gp', 'm4v', 'mts'}

def photos():
    seen, n = set(), 0
    for dp, _, fs in os.walk(os.path.join(T, 'Google Photos')):
        album = os.path.basename(dp)
        in_album = not re.fullmatch(r'Photos from \d{4}', album)
        for f in fs:
            if not f.endswith('.json'):
                continue
            j = load(dp, f) or {}
            ts = (j.get('photoTakenTime') or {}).get('timestamp') if isinstance(j, dict) else None
            if not ts:
                continue  # album metadata.json, not a photo
            n += 1
            t, title = epoch(ts), j.get('title', f)
            if in_album:
                hit(t, 'album_items', album=album)
            if (title, ts) in seen:  # the same photo sits in its year folder and in every album
                continue
            seen.add((title, ts))
            geo = j.get('geoData') or {}
            spot = f"{geo['latitude']:.2f}, {geo['longitude']:.2f}" if geo.get('latitude') or geo.get('longitude') else None
            hit(t, 'videos' if title.rsplit('.', 1)[-1].lower() in VID else 'photos', heat=True, photo_spot=spot)
    if n:
        FOUND['Google Photos sidecars'] = n

DUR = {'hour': 3600, 'minute': 60, 'second': 1}

GENERIC = {'app', 'android', 'gp', 'free', 'paid', 'google', 'game', 'games', 'mobile', 'global'}
# packages whose app title isn't in Installs/Library under a matching name; add more as they show up
KNOWN = {'com.nianticlabs.pokemongo': 'Pokémon GO', 'com.mojang.minecraftpe': 'Minecraft', 'com.miniclip.eightballpool': '8 Ball Pool',
         'com.wgkammerer.testgui.basiccharactersheet.app': '5e Character Sheet'}

def _key(s):
    return re.sub(r'[^a-z0-9]', '', unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower())

def game_name(pkg, names):
    """com.nianticlabs.pokemongo -> 'Pokemon GO': the longest installed title (before any ' - ' or ':') found inside the package name."""
    if pkg in KNOWN:
        return KNOWN[pkg]
    pk = _key(''.join(pkg.split('.')[1:]))
    found = max((n for n in names if len(_key(re.split(r' - |:', n)[0])) >= 4 and _key(re.split(r' - |:', n)[0]) in pk),
                key=lambda n: len(_key(re.split(r' - |:', n)[0])), default=None)
    if found:
        return re.split(r' - ', found)[0].replace('_', ':')
    part = next((x for x in reversed(pkg.split('.')) if x.lower() not in GENERIC), pkg)
    return re.sub(r'(?<=[a-z])(?=[A-Z])', ' ', part)[:1].upper() + re.sub(r'(?<=[a-z])(?=[A-Z])', ' ', part)[1:]

assert game_name('com.mojang.minecraftpe', ['Minecraft']) == 'Minecraft' and game_name('com.geoguessr.app', []) == 'Geoguessr'
assert game_name('com.nianticlabs.pokemongo', ['Pok\u00e9mon GO', 'Go']) == 'Pok\u00e9mon GO'

def playtime(names):
    """Google Play Games Services/Global/Playtime.html: per day, per app package, how long it ran."""
    try:
        with open(os.path.join(T, 'Google Play Games Services', 'Global', 'Playtime.html'), encoding='utf-8') as f:
            text = _txt(re.sub(r'<[^>]+>', ' | ', f.read().replace('\u202f', ' ')))
    except FileNotFoundError:
        return
    text = re.sub(r'(\s*\|\s*)+', ' | ', text)
    rows = re.findall(r'\| ([A-Za-z]\w*(?:\.\w+)+) \| ((?:\d+ (?:hour|minute|second)s? ?)+) \| (\w+ \d+, \d{4}) at [\d:]+ [AP]M UTC \|[^|]*\| (\d+) \|', text)
    FOUND['Play Games Playtime.html'] = len(rows)
    for pkg, dur, day, sessions in rows:
        secs = sum(int(n) * DUR[u] for n, u in re.findall(r'(\d+) (hour|minute|second)', dur))
        t = dt.datetime.strptime(day, '%B %d, %Y')  # whole days only: every session is stamped 7:00 AM
        hit(t, 'play_hours', secs / 3600, game_h=game_name(pkg, names))
        hit(t, 'play_sessions', int(sessions))

def games():
    for prod in sorted(os.listdir(os.path.join(T, 'My Activity'))) if os.path.isdir(os.path.join(T, 'My Activity')) else []:
        if 'Play Games' in prod:
            for e in activity(prod):
                title = e.get('title', '')
                hit(iso(e['time']), 'play_events', game=title.split(' ', 1)[1] if ' ' in title else title)
    inst = load(T, 'Google Play Store', 'Installs.json') or []
    if inst:
        FOUND['Google Play Store/Installs.json'] = len(inst)
    for e in inst:
        i = e.get('install', {})
        ts = i.get('firstInstallationTime')
        hit(iso(ts) if ts else None, 'play_installs', app=i.get('doc', {}).get('title'))
    g = os.path.join(T, 'Google Play Games Services', 'Games')
    names = [d for d in os.listdir(g) if os.path.isdir(os.path.join(g, d))] if os.path.isdir(g) else []
    if names:
        FOUND['Google Play Games Services/Games'] = len(names)
    for d in names:
        hit(None, 'pgs_games', pgs_game=d)
    lib = load(T, 'Google Play Store', 'Library.json') or []
    playtime(names + [i.get('install', {}).get('doc', {}).get('title') or '' for i in inst]
             + [d['libraryDoc']['doc'].get('title') or '' for d in lib if d.get('libraryDoc', {}).get('doc', {}).get('documentType') == 'Android Apps'])

CUR = {'£': 'GBP', '$': 'DOLLARS', '€': 'EUR'}  # "$" alone could be US or Australian
TIME_FMTS = ('%Y-%m-%dT%H:%M:%S', '%Y-%m-%d %H:%M:%S', '%d %b %Y, %H:%M:%S', '%d %b %Y, %H:%M', '%b %d, %Y, %I:%M:%S %p', '%b %d, %Y, %I:%M %p', '%d/%m/%Y %H:%M:%S', '%d/%m/%Y %H:%M', '%d/%m/%Y')

def when(s):  # Google Pay CSV dates vary by region; unknown formats count as undated
    s = re.sub(r'\s+(?!AM$|PM$)[A-Z]{2,5}([+-]\d+)?$', '', (s or '').replace('\u202f', ' ').strip())  # drop a trailing ' GMT' / ' UTC+1'
    for f in TIME_FMTS:
        try:
            return dt.datetime.strptime(s[:19] if 'T' in f else s, f)
        except ValueError:
            pass
    return None

assert when('Nov 5, 2026, 6:06 AM') == dt.datetime(2026, 11, 5, 6, 6) and when('2024-07-01T12:00:00Z') == dt.datetime(2024, 7, 1, 12)

def wallet():
    # shortcut: column names guessed from Google Pay transaction CSVs (Time, Description, Amount); check against the owner's files
    n = bad = 0
    for name in ('Google Pay', 'Google Wallet'):
        for dp, _, fs in os.walk(os.path.join(T, name)):
            for f in fs:
                if not f.endswith('.csv'):
                    continue
                with open(os.path.join(dp, f), encoding='utf-8-sig') as fh:
                    for r in csv.DictReader(fh):
                        amt = r.get('Amount') or ''
                        m = re.search(r'-?[\d,]*\.?\d+', amt)
                        if not m or not r.get('Time'):
                            continue
                        n += 1
                        sym = next((c for c in CUR if c in amt), None)
                        cur = CUR.get(sym) or (re.search(r'[A-Z]{3}', amt) or [None])[0] or 'GBP'
                        t = when(r['Time'])
                        bad += t is None
                        where = r.get('Description') or r.get('Merchant') or r.get('Product')
                        hit(t, 'payments', heat=t is not None, pay_where=where)
                        hit(t, 'spend_' + cur, abs(float(m[0].replace(',', ''))), spend_where=where if cur == 'GBP' else f'{where} ({cur})')
    if n:
        FOUND['Google Pay / Wallet CSV rows'] = n
    for e in activity('Google Pay'):  # card taps: no shop name, only an estimated amount
        title = e.get('title', '')
        amt = next((m for d in e.get('details', []) if 'amount' in d['name'].lower() for m in [re.search(r'([£$€])\s*([\d,]+\.?\d*)', d['name'])] if m), None)
        if not amt or 'failed' in title:
            continue
        t = iso(e['time'])
        where = 'Transit' if 'transit' in title else 'Contactless'
        hit(t, 'payments', heat=True, pay_where=where)
        hit(t, 'spend_' + CUR[amt[1]], float(amt[2].replace(',', '')), spend_where=where if amt[1] == '£' else f'{where} ({amt[1]})')
    if bad:
        WARN.append(f'{bad} payments had a date format build.py does not know (add it to TIME_FMTS)')

# ---------- finish ----------
def finish():
    r = lambda v: round(v, 2) if isinstance(v, float) else v  # 2 places: money
    return {k: {'n': {m: r(v) for m, v in p['n'].items()},
                'top': {n: [[i, r(v)] for i, v in c.most_common(TOP)] for n, c in p['top'].items()},
                'heat': p['heat']} for k, p in P.items()}

def main():
    for step in (youtube, chrome, drive, maps, photos, games, wallet):
        step()
        print(step.__name__, 'done', flush=True)
    data = finish()
    years = sorted(int(k) for k in data if len(k) == 4)
    # self-check: years + undated add up to all time, months add up to years
    for m, v in P['all']['n'].items():
        assert abs(sum(P[str(y)]['n'][m] for y in years) + UNDATED[m] - v) < 1e-6 * max(1, v), m
        for y in years:
            assert abs(sum(P[k]['n'][m] for k in P if k.startswith(f'{y}-')) - P[str(y)]['n'][m]) < 1e-6 * max(1, v), (m, y)
    if not years and not P['all']['n']:
        sys.exit(f'Nothing found under {T}: is that the unzipped Takeout folder?')
    recap = {'generated': dt.datetime.now().strftime('%Y-%m-%d %H:%M'), 'tz': 'UK', 'years': years,
             'last_day': LAST[0].date().isoformat() if LAST[0] else None, 'yt_span': YT_SPAN or None, 'found': FOUND, 'warn': WARN, 'periods': data}
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, 'w', encoding='utf-8') as f:
        f.write('window.RECAP=' + json.dumps(recap, ensure_ascii=False, separators=(',', ':')) + ';\n')
    print(f'wrote {OUT} ({os.path.getsize(OUT) // 1024} KB)')
    for k, v in FOUND.items():
        print(f'  read {k}: {v}')
    for w in WARN:
        print('  WARNING', w)

if __name__ == '__main__':
    main()
