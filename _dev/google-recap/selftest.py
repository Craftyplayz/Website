"""Build a tiny fake Takeout in a temp folder, run build.py on it and check the numbers.  py -I selftest.py"""
import csv, json, os, subprocess, sys, tempfile

def put(root, path, data):
    p = os.path.join(root, *path.split('/'))
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, 'w', encoding='utf-8', newline='') as f:
        if path.endswith('.csv'):
            csv.writer(f).writerows(data)
        else:
            json.dump(data, f)

with tempfile.TemporaryDirectory() as tmp:
    T = os.path.join(tmp, 'Takeout')
    put(T, 'YouTube and YouTube Music/history/watch-history.json', [
        {'header': 'YouTube', 'title': 'Watched Cat video', 'titleUrl': 'https://youtu.be/a', 'subtitles': [{'name': 'Cats'}], 'time': '2024-07-01T11:30:00.000Z'},
        {'header': 'YouTube', 'title': 'Watched Cat video', 'titleUrl': 'https://youtu.be/a', 'subtitles': [{'name': 'Cats'}], 'time': '2025-01-02T10:00:00Z'},
        {'header': 'YouTube', 'title': 'Watched an ad', 'titleUrl': 'x', 'details': [{'name': 'From Google Ads'}], 'time': '2025-01-02T10:00:00Z'},
        {'header': 'YouTube Music', 'title': 'Watched Song', 'titleUrl': 'x', 'subtitles': [{'name': 'Band - Topic'}], 'time': '2025-01-03T10:00:00Z'}])
    put(T, 'YouTube and YouTube Music/history/search-history.json', [{'title': 'Searched for Minecraft', 'time': '2025-01-03T10:00:00Z'}])
    put(T, 'YouTube and YouTube Music/subscriptions/subscriptions.csv', [['Channel Id', 'Channel Url', 'Channel Title'], ['1', 'u', 'A'], ['2', 'u', 'B']])
    put(T, 'Chrome/History.json', {'Browser History': [{'url': 'https://www.example.com/x', 'time_usec': 1719833400000000}]})
    put(T, 'Drive/notes.txt', [])
    os.utime(os.path.join(T, 'Drive', 'notes.txt'), (1719833400, 1719833400))
    put(T, 'Google Photos/Photos from 2024/a.jpg.json', {'title': 'a.jpg', 'photoTakenTime': {'timestamp': '1719833400'}, 'geoData': {'latitude': 51.501, 'longitude': -0.142}})
    put(T, 'Google Photos/Holiday/a.jpg.json', {'title': 'a.jpg', 'photoTakenTime': {'timestamp': '1719833400'}, 'geoData': {'latitude': 51.501, 'longitude': -0.142}})
    put(T, 'Google Photos/Holiday/metadata.json', {'title': 'Holiday'})
    put(T, 'Location History (Timeline)/Semantic Location History/2023/2023_MAY.json', {'timelineObjects': [
        {'placeVisit': {'location': {'name': 'Old Pub', 'latitudeE7': 515000000, 'longitudeE7': -1000000}, 'duration': {'startTimestamp': '2023-05-01T18:00:00Z', 'endTimestamp': '2023-05-01T20:00:00Z'}}},
        {'placeVisit': {'location': {'name': 'Too New'}, 'duration': {'startTimestamp': '2024-08-01T18:00:00Z', 'endTimestamp': '2024-08-01T19:00:00Z'}}}]})
    put(tmp, 'Timeline.json', {'semanticSegments': [
        {'startTime': '2024-07-01T08:00:00.000+01:00', 'endTime': '2024-07-01T10:00:00.000+01:00', 'visit': {'topCandidate': {'semanticType': 'HOME', 'placeLocation': {'latLng': '51.5°, -0.12°'}}}},
        {'startTime': '2024-07-01T10:00:00.000+01:00', 'endTime': '2024-07-01T10:30:00.000+01:00', 'activity': {'distanceMeters': 5000.0, 'topCandidate': {'type': 'IN_PASSENGER_VEHICLE'}}}]})
    put(T, 'Google Pay/Google transactions/transactions_1.csv', [['Time', 'Transaction ID', 'Description', 'Product', 'Payment method', 'Status', 'Amount'],
        ['2024-07-01T12:00:00Z', 'x', 'Steam', 'Google Play', 'Visa', 'Complete', '£4.99'], ['someday', 'y', 'Shop', '', '', '', '£1.00']])
    for path, body in (('My Activity/Google Play Games/MyActivity.html', '<div class="outer-cell mdl-cell"><div class="mdl-grid"><div class="header-cell"><p class="mdl-typography--title">Google Play Games<br></p></div><div class="content-cell mdl-typography--body-1">Played\xa0Tap Titans 2<br>Oct 24, 2026, 2:41:54\u202fAM CET<br></div><div class="content-cell mdl-typography--caption"></div></div></div>'), ('My Activity/Google Pay/MyActivity.html', '<div class="outer-cell mdl-cell"><div class="mdl-grid"><div class="header-cell"><p class="mdl-typography--title">Google Pay<br></p></div><div class="content-cell mdl-typography--body-1">Used Google Pay to attempt contactless payment at a place<br>Dec 1, 2026, 8:10:17\u202fPM CET<br></div><div class="content-cell mdl-typography--caption"><b>Details:</b><br>&emsp;Estimated amount: £13.32<br><b>Why</div></div></div><div class="outer-cell mdl-cell"><div class="mdl-grid"><div class="header-cell"><p class="mdl-typography--title">Google Pay<br></p></div><div class="content-cell mdl-typography--body-1">Used Google Pay to attempt contactless payment that failed at a place<br>Dec 1, 2026, 8:10:17\u202fPM CET<br></div><div class="content-cell mdl-typography--caption"><b>Details:</b><br>&emsp;Estimated amount: £9.00<br></div></div></div>'),
                       ('My Activity/Maps/MyActivity.html', '<div class="outer-cell mdl-cell"><div class="mdl-grid"><div class="header-cell"><p class="mdl-typography--title">Maps<br></p></div><div class="content-cell mdl-typography--body-1"><a href="https://www.google.com/maps/place/Fiji">Fiji</a><br>Nov 22, 2026, 5:48:07\u202fPM CET<br></div><div class="content-cell mdl-typography--caption"></div></div></div><div class="outer-cell mdl-cell"><div class="mdl-grid"><div class="header-cell"><p class="mdl-typography--title">Maps<br></p></div><div class="content-cell mdl-typography--body-1"><a href="x">Viewed area around Poole</a><br>Nov 22, 2026, 5:48:07\u202fPM CET<br></div><div class="content-cell mdl-typography--caption"></div></div></div>'), ('Google Play Games Services/Global/Playtime.html', '<table><tr><td>com.nianticlabs.pokemongo</td><td>1 hour 30 minutes</td><td>August 31, 2024 at 7:00:00\u202fAM UTC</td><td>August 31, 2024 at 8:30:00 AM UTC</td><td>3</td></tr></table>')):
        os.makedirs(os.path.dirname(os.path.join(T, path)), exist_ok=True)
        open(os.path.join(T, path), 'w', encoding='utf-8').write(body)
    out = os.path.join(tmp, 'data.js')
    subprocess.run([sys.executable, '-I', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'build.py'), tmp, 'selftest', out], check=True)
    R = json.loads(open(out, encoding='utf-8').read()[len('window.RECAP='):-2])

a, y24, n = R['periods']['all'], R['periods']['2024'], R['periods']['all']['n']
assert n['yt_video_hours'] == 0.33 and R['yt_span'] == ['2024-07-01', '2025-01-02'], (n, R.get('yt_span'))  # 2 deleted-length videos x 10 min
assert n['yt_watched'] == 2 and n['ytm_plays'] == 1 and n['yt_searches'] == 1 and n['yt_subs'] == 2, n  # ad skipped
assert a['top']['yt_channel'] == [['Cats', 2]] and a['top']['ytm_artist'] == [['Band', 1]]
assert R['periods']['2024-07']['heat']['yt_watched'][0][12] == 1  # Mon 1 Jul 2024 11:30 UTC = 12:30 BST
assert a['top']['site'] == [['example.com', 1]]
assert n['photos'] == 1 and n['album_items'] == 1 and a['top']['album'] == [['Holiday', 1]], n  # year folder + album = one photo
assert a['top']['photo_spot'] == [['51.50, -0.14', 1]]
assert n['map_visits'] == 2 and a['top']['place_h'] == [['Home', 2.0], ['Old Pub', 2.0]], a['top']  # 'Too New' is after the phone export starts
assert n['map_km'] == 5.0 and a['top']['travel'] == [['passenger vehicle', 5.0]]
assert n['payments'] == 3 and n['spend_GBP'] == 19.31 and y24['n']['spend_GBP'] == 4.99, n  # HTML tap counted, failed tap skipped  # 'someday' counts as undated
assert any('date format' in w for w in R['warn'])
assert n['drive_files'] == 1 and R['years'] == [2023, 2024, 2025, 2026] and R['last_day'] == '2026-12-01', (R['years'], R['last_day'])
assert a['top']['game'] == [['Tap Titans 2', 1]] and R['periods']['2026-10']['n']['play_events'] == 1  # 02:41 CET = 01:41 UTC = 02:41 BST
assert a['top']['game_h'] == [['Pokémon GO', 1.5]] and n['play_sessions'] == 3
assert a['top']['map_place'] == [['Fiji', 1], ['Poole', 1]], a['top']['map_place']
print('selftest ok')
