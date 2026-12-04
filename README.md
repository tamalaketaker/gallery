# Gallery

English | [日本語](README.ja.md)

A lightweight photo gallery web app for iPad and iPhone.
Plain HTML / CSS / JavaScript only — no framework, no external libraries, no build step.

Live: https://tamalaketaker.github.io/gallery/

The look is a night-time gallery hung with white frames: a black room, and color only in your photos.
Each photo sits in a double-line frame with small corner fittings, the whole screen is framed in a thin
acanthus border, and a photo opened full screen gets an ornate frame of scrolling leaves.
All ornaments are drawn as inline SVG — no image files, no web fonts.

![The photo grid: framed thumbnails grouped by month, with tags along the top](docs/grid.jpg)

![A photo opened full screen in the ornate frame, with the Exif panel open](docs/viewer.jpg)

## Supported devices

| | |
| --- | --- |
| **Recommended** | iPadOS / iOS **16.4 or later**, in Safari or added to the Home Screen |
| **Minimum** | iPadOS / iOS **15** (iPad Air 2, iPad mini 4, iPad 5th gen, every iPad Pro, iPhone 6s and later) |
| Checked on | Screen sizes of iPad Pro 13-inch (M4, portrait / landscape), iPhone 15 Pro (portrait / landscape) and iPhone SE (320px wide) in WebKit, the engine behind Safari |

- Older versions or features that may not work:
  - iPadOS / iOS 14 and earlier: not supported (the grid layout breaks without CSS `aspect-ratio`, among other issues).
  - Below 16.4: a backup that was unzipped and then re-compressed with **Compress** in the Files app can't be read (needs `DecompressionStream`). Backups exported by the app work on 15 and later.
  - HEIC photos: picking from the Photos library converts them to JPEG automatically. HEIC files chosen from the Files app are shown only on iPadOS / iOS 17 or later.
- Chrome / Edge / Firefox on iPad and iPhone use the same engine as Safari, so they should work too. Safari (or the Home Screen app) is still recommended because each browser keeps its own photos.
- Android and computers: it probably runs in recent Chrome, Edge, Safari and Firefox, but these are not tested and the layout and gestures are made for iPad / iPhone.
- For long-term use, **add it to the Home Screen**. A site that is only opened in Safari may have its data cleared by Safari if it isn't used for a while.

## Features

### Grid
- Tap **Add** (or **Choose photos**) to import photos (multiple selection; duplicates are skipped)
- Photos are grouped **by month** using the capture date (Exif DateTimeOriginal, or the file date)
- Toggle **Oldest ⇔ Newest** with the button at the top right (remembered on the device)
- Three thumbnail sizes (larger on iPad; 4 / 3 / 2 columns on iPhone)
- **Select** mode to delete or tag several photos at once
- Filter by tag with the tag cloud (with more than 10 tags, the first 10 are shown — tap **Show N more** to see them all)
- Manage tags right from the grid: **＋ New tag** at the end of the tag cloud creates one, and **Edit** lets you rename a tag (tap its name) or delete it (**Delete**). Renaming to an existing name merges the two. Add tags to photos with **Select** → **Tag**
- Thumbnails load lazily, and ones far off-screen are released from memory

### Full screen (tap a photo)
- Swipe left / right for the next / previous photo; swipe down or tap ✕ to close
- **Pinch to zoom** (up to 6×); drag with one finger while zoomed
- **Double-tap** to zoom to 2.5× and back
- **Single tap** (or the ⓘ button) shows / hides the **Exif info**
  - Date and time, camera and lens, ISO, focal length (35mm equivalent), aperture, shutter speed, exposure compensation
  - File name, resolution, file size, format, flash, white balance, software, location (latitude, longitude, altitude)
- **Notes**: write a note for each photo (retouching details, etc.) at the top of the info panel. Saved automatically as you type. Photos with a note get a small mark on ⓘ
- **Add tag** to add or remove tags on a photo, or create new tags (there are no tags at first — create your own with **New tag**). **Edit** in that menu renames (tap a tag) or deletes tags. With 8 or more tags, a search box at the top of the menu narrows the list
- 🗑 to delete
- Trackpad pinch and scroll on iPad / Mac are supported too

### Backup
Use **Export backup** / **Import backup** in the ⋯ menu at the top right.

- **Export backup** saves every photo with its tags, notes and dates into one file (`gallery-backup-YYYY-MM-DD.gallerybackup`). When it's ready, tap **Save** and choose where to keep it from the share sheet (e.g. "Save to Files" → iCloud Drive)
- **Import backup** restores from that file — on another iPad / iPhone too. Photos already in the app aren't added twice; their tags are combined, and a note is filled in only if the photo has none
- Also available as **Import backup** on the empty screen
- The file is an uncompressed ZIP: `manifest.json` (tags, notes, dates) + `photos/` (original files, Exif intact) + `thumbs/`. It uses its own extension so that tapping it in the Files app doesn't unzip it. To look inside, rename it to `.zip`
- If a backup does get unzipped, long-press the folder in the Files app → **Compress**, then import the resulting `.zip`. Backups saved as `.zip` by earlier versions can be imported as they are

### Other
- Switch between **English / Japanese** from the header on iPad, or the ⋯ menu on iPhone (English by default; your choice is remembered on the device; tag names are not translated)
- Dark theme
- Layouts for iPad and iPhone, portrait and landscape (on narrow screens like iPhone SE, the logo shows only the crow)
- Installable PWA that works offline once opened

## Privacy

Photos are stored **only on your device (Safari's IndexedDB)**.
Nothing is uploaded and the app makes no external requests.
The service worker caches only the app's own files.
Exif location is shown as numbers only — it is never sent to a map service.
A backup file goes only where you choose to save it. It contains your original photos, including their Exif location.

Deleting in the app does not affect the Photos app on your iPad (imported photos are copies).

> **Notes**
> - Clearing Safari's "History and Website Data" also deletes your saved photos. Export a backup from time to time.
>   To make this less likely, the app requests persistent storage with `navigator.storage.persist()` when importing.
> - The Home Screen app and the page opened in Safari use separate storage.
> - Location data may be removed when you pick photos (see "Options" in the photo picker).

## How to use

### Add to the Home Screen on iPad / iPhone

Open the live URL in Safari, then tap Share → "Add to Home Screen".

### Updates

When a new version is published, it is picked up the next time you open the app (it may reload once automatically).
If it doesn't show up right away, close and reopen the app, or reload in Safari.

## Development

1. Make changes on a working branch and push
2. Open a pull request to `main` and merge it
3. GitHub Pages republishes from `main` automatically (done when the "pages build and deployment" action is ✅)

GitHub Pages settings: **Settings → Pages**, Source "Deploy from a branch", Branch `main` / `/ (root)`.
All paths are relative, so it works under a sub-path (`/gallery/`) as is.

### When changing files

After changing any app file, bump `CACHE` in `sw.js` (e.g. `gallery-v11` → `gallery-v12`)
so old caches are replaced reliably.

The service worker is network-first: when online it always fetches the latest files,
and the cache is used only offline (to avoid mixing file versions).

UI text lives in `STR` (`ja` / `en`) at the top of `app.js`. When adding text, add both languages.

### Run locally

```sh
python3 -m http.server 8000
# open http://localhost:8000/
```

## Files

```
index.html             Markup (icons are inline SVG)
style.css              Styles (dark theme, iPhone layout)
app.js                 The app (IndexedDB storage, Exif reading, grid, full screen, gestures, Japanese/English text)
sw.js                  Service worker (offline cache of the app files)
manifest.webmanifest   PWA manifest
icons/                 Icons (192 / 512 / apple-touch-icon)
.nojekyll              Disables Jekyll on GitHub Pages
README.ja.md           This README in Japanese
LICENSE                MIT License
docs/                  Screenshots for this README (not part of the app)
```

### Data format (IndexedDB `gallery`)

| Store | Contents |
| --- | --- |
| `meta` | `{ id, sig, added, date, tags, memo }` for the grid (`date` is the capture time, `memo` is the photo's note) |
| `thumbs` | `{ id, blob }` thumbnail (JPEG, 400px on the short side) |
| `photos` | `{ id, blob, name }` original image |

## License

[MIT](LICENSE). You may use, modify and redistribute it; keep the copyright notice and license text.
