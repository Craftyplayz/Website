# Google recap

Private page at `/private/google/<name>/` (shared `private/google/recap.html` + that person's `data.js`), the Google twin of `_dev/discord-recap`.
`data.js` is gitignored and only reaches the server through `update.sh`.

```
py -I _dev/google-recap/selftest.py                       # fake mini Takeout -> checks every parser
bash _dev/google-recap/update.sh "D:/Takeout export" crafty  # build + upload
```

## Exporting the data

1. Go to takeout.google.com, click **Deselect all**, then tick:
   - **YouTube and YouTube Music** (under "Multiple formats", set history to **JSON**)
   - **Chrome**
   - **Drive** (big: untick it if you only want counts later)
   - **Maps (your places)** and **Maps**
   - **Google Photos** (big: the sidecar `.json` files are all the recap needs)
   - **Google Play Games Services**, **Google Play Store**
   - **Google Pay** and **Google Wallet**
   - **My Activity**: click "Multiple formats" and change **HTML to JSON**. This is the one that matters most: it holds years of Chrome, Maps and Play Games activity. HTML is skipped with a warning.
2. Export as .zip, 50 GB parts. Unzip every part into the same folder (Windows Explorer or 7-Zip; they keep file dates, which the Drive stats use).
3. **Location history is no longer in Takeout** (Google moved Timeline onto phones in 2024). On the phone: Settings > Location > Location services > Timeline > **Export Timeline data**. Put the `Timeline.json` (Android) or `location-history.json` (iPhone) in the top of the unzipped folder, next to `Takeout/`.
   Old Takeout Timeline files (`Location History (Timeline)/Semantic Location History`) are read too, but only for months before the phone file starts, so nothing counts twice.

## What each product gives

| Product | Read from | Stats |
|---|---|---|
| YouTube | `YouTube and YouTube Music/history/*.json`, else `My Activity/YouTube` | videos watched, top channels/videos, YouTube Music plays + artists/songs, searches, subscriptions, hour heatmap. No watch time: Google doesn't export it. Ads skipped. |
| Chrome | `My Activity/Chrome`, else `Chrome/History.json` (~90 days only) | pages visited, top sites, heatmap |
| Drive | `Drive/` files | files and MB by type, dated by last change |
| Maps | phone Timeline, old Semantic Location History, `Maps (your places)`, `My Activity/Maps` | places visited, hours per place, km by travel type, Maps searches, saved places, reviews. The phone file has no place names, only Home/Work or coordinates. |
| Photos | `Google Photos/**/*.json` sidecars | photos, videos, albums, photo spots (~1 km grid), heatmap. Year folder + album copies count once. |
| Play Games | `My Activity/*Play Games*`, `Google Play Store/Installs.json`, `Google Play Games Services/` | game activity, installs, games with save data. **Guessed formats**: check against the real export. |
| Wallet | `Google Pay/**/*.csv`, `Google Wallet/**/*.csv` | payments, spend per currency, top merchants. **Guessed columns** (Time, Description, Amount): check against the real export. |

Times are UK local. Undated items (subscriptions, saved places, unknown date formats) count in "All time" only.

## Still to do once the real export arrives

- Check the Play Games and Wallet parsers against the real files (marked `shortcut:` in `build.py`).
- Story mode like the Discord recap (the page is dashboard-only for now).
- Optional: names for coordinate-only Timeline places.
