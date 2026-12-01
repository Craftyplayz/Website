"""Read a Google Takeout export and write private/google/<name>/data.js (window.RECAP) for private/google/recap.html.
Update the live page with:  bash _dev/google-recap/update.sh <unzipped Takeout folder> <name>

Usage:  py -I build.py D:/takeout crafty [out.js]
Every product is optional: a missing folder is skipped. What to tick in Takeout, and the phone-only Timeline file: README.md.
"""
import collections, csv, datetime as dt, json, os, re, sys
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

def activity(product):
    """My Activity/<product>/MyActivity.json. Takeout's default for My Activity is HTML, which this skips."""
    d = os.path.join(T, 'My Activity', product)
    j = load(d, 'MyActivity.json')
    if j is None and os.path.exists(os.path.join(d, 'MyActivity.html')):
        WARN.append(f'My Activity/{product} came as HTML: export My Activity again with format JSON')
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
def youtube():
    yt = os.path.join(T, 'YouTube and YouTube Music')
    rows = (load(yt, 'history', 'watch-history.json') or []) + (load(yt, 'history', 'search-history.json') or [])
    if rows:
        FOUND['YouTube history'] = len(rows)
    else:
        rows = activity('YouTube')
    for e in rows:
        if any(d.get('name') == 'From Google Ads' for d in e.get('details', [])):
            continue
        title, t = e.get('title', ''), iso(e['time'])
        ch = (e.get('subtitles') or [{}])[0].get('name')
        if title.startswith('Watched '):
            vid = title[8:] if e.get('titleUrl') and not title[8:].startswith('http') else None  # removed/private videos have no usable name
            if e.get('header') == 'YouTube Music':
                hit(t, 'ytm_plays', heat=True, ytm_artist=ch and ch.removesuffix(' - Topic'), ytm_song=vid)
            else:
                hit(t, 'yt_watched', heat=True, yt_channel=ch, yt_video=vid)
        elif title.startswith('Searched for '):
            hit(t, 'yt_searches', yt_search=title[13:].strip().lower())
    try:
        with open(os.path.join(yt, 'subscriptions', 'subscriptions.csv'), encoding='utf-8-sig') as f:
            hit(None, 'yt_subs', sum(1 for _ in csv.DictReader(f)))
    except FileNotFoundError:
        pass

def chrome():
    rows = activity('Chrome')  # years of history if Web & App Activity kept it
    for e in rows:
        if e.get('title', '').startswith('Visited '):
            hit(iso(e['time']), 'web_visits', heat=True, site=site(e.get('titleUrl')))
    if rows:
        return
    hist = (load(T, 'Chrome', 'History.json') or {}).get('Browser History', [])  # fallback: synced history, ~90 days
    FOUND['Chrome/History.json'] = len(hist)
    for e in hist:
        hit(epoch(e['time_usec'] / 1e6), 'web_visits', heat=True, site=site(e.get('url')))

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
        for pre in ('Searched for ', 'Directions to '):
            if title.startswith(pre):
                hit(iso(e['time']), 'map_searches', map_search=title[len(pre):])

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

def games():
    # shortcut: guessed from Takeout docs, not a real export yet; check against the owner's files when they arrive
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
    pgs = os.path.join(T, 'Google Play Games Services')
    if os.path.isdir(pgs):
        g = os.path.join(pgs, 'Games') if os.path.isdir(os.path.join(pgs, 'Games')) else pgs
        names = [d for d in os.listdir(g) if os.path.isdir(os.path.join(g, d))]
        FOUND['Google Play Games Services'] = len(names)
        for d in names:
            hit(None, 'pgs_games', pgs_game=d)

CUR = {'£': 'GBP', '$': 'USD', '€': 'EUR'}
TIME_FMTS = ('%Y-%m-%dT%H:%M:%S', '%Y-%m-%d %H:%M:%S', '%d %b %Y, %H:%M:%S', '%d %b %Y, %H:%M', '%b %d, %Y, %I:%M:%S %p', '%b %d, %Y, %I:%M %p', '%d/%m/%Y %H:%M:%S', '%d/%m/%Y %H:%M', '%d/%m/%Y')

def when(s):  # Google Pay CSV dates vary by region; unknown formats count as undated
    s = re.sub(r'\s+[A-Z]{2,5}([+-]\d+)?$', '', (s or '').strip())  # drop a trailing ' GMT' / ' UTC+1'
    for f in TIME_FMTS:
        try:
            return dt.datetime.strptime(s[:19] if 'T' in f else s, f)
        except ValueError:
            pass
    return None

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
                        hit(t, 'spend_' + cur, abs(float(m[0].replace(',', ''))), spend_where=where)
    if n:
        FOUND['Google Pay / Wallet CSV rows'] = n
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
             'last_day': LAST[0].date().isoformat() if LAST[0] else None, 'found': FOUND, 'warn': WARN, 'periods': data}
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
