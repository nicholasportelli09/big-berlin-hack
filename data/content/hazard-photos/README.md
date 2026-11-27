# Hazard photo test set (Wikimedia Commons)

A small photo test set for the offline hazard recogniser in the mountaineering app. Every image comes from Wikimedia Commons and is public domain, CC0, CC BY or CC BY-SA.

**Status: incomplete.** On 27 Nov 2026, from about 22:00 UTC, Wikimedia rate-limited the download client (see "Problems" below). Only four of the requested classes have photos so far.

## Counts per class

| Class (folder) | Photos | Status |
|---|---|---|
| crevasse | 8 | done |
| serac_icefall | 6 | done |
| cornice | 6 | done |
| avalanche_debris | 5 | short of the 6 target |
| rockfall_debris | 0 | not downloaded (blocked); 8 candidates shortlisted |
| no_hazard | 0 | not downloaded (blocked); 8 candidates shortlisted |
| wet_snow_glide | 0 | not downloaded (blocked); 7 candidates shortlisted |
| loose_moraine | 0 | not downloaded (blocked); 8 candidates shortlisted |
| glacier_stream | 0 | not downloaded (blocked); 8 candidates shortlisted |
| whiteout_fog | 0 | not downloaded (blocked); 8 candidates shortlisted |
| lightning | 0 | not downloaded (blocked); 8 candidates shortlisted |
| snow_bridge | 0 | probably skipped: too few photos on Commons (see below) |
| **Total** | **25** | about 6 MB |

Empty classes have no folder yet. `pending_candidates.csv` lists the shortlisted Commons files for every unfinished class. Its columns are class, title, author, licence, source_page_url and status. None of these files has been checked by eye yet.

## Files

- `<class>/<short_name>.jpg`: one photo, resized to 1024 px wide (or left at its original width if smaller) and saved as JPEG quality 85.
- `manifest.csv`: one row per photo with the columns `file, class, title, author, licence, licence_url, source_page_url, notes`. `title` is the Commons file name. `notes` is one line on what the photo shows.
- `pending_candidates.csv`: the shortlist for unfinished classes (not part of the test set).

## How it was built

1. **Search.** Candidates came from the Commons MediaWiki API (`https://commons.wikimedia.org/w/api.php`):
   - `generator=categorymembers` on categories such as Crevasses, Seracs, Snow cornices, Rockfall and Snow bridges.
   - Full-text search in the File namespace (`generator=search`, `gsrnamespace=6`, `filetype:bitmap`) with English, German and French terms, for example "Gletscherspalte", "Lawinenkegel", "Felssturz", "corniche", "glide snow" and "supraglacial stream".
   - `prop=imageinfo&iiprop=url|extmetadata|size|mime&iiurlwidth=1024` supplied the author, licence and licence URL.
   - The User-Agent was the generic `hazard-testset-builder/0.1`, with no personal details.
2. **Licence filter.** A file was kept only if its `LicenseShortName` was Public domain, CC0, CC BY or CC BY-SA, in any version or national port. Anything with NC or ND, GFDL-only files and unclear licences were rejected automatically.
3. **Download.** Each photo was fetched from `upload.wikimedia.org` at Commons' standard 1280 px thumbnail size (or the original, if smaller). It was then scaled to 1024 px wide.
4. **Visual check.** Every downloaded photo was looked at by eye. Photos that did not clearly show the class were dropped:
   - `Mer de Glacé, ice climbing.jpg`: reads as a plain ice wall.
   - `KesselwandfernerEisbruch.jpg`: reads as a crevassed glacier tongue, not seracs.
   - `Argentina - Mt Tronador Ascent - 43`: could be either seracs or a crevasse.
   - `Cornice Tragl Austria 2005.jpg`: the cornice is too small in the frame.
   - `Inside Khumbu-Icefall.jpg` (CC BY 2.5): a good serac photo, but Commons gives no author in its metadata, so it cannot be credited reliably.

   Ground-level views were preferred. Aerial photos, satellite images, maps, diagrams, paintings, icons and studio-posed photos were not used.
5. The manifest was generated from the stored API metadata.

Not all photos are from Switzerland, so the set has some regional bias. For example, it includes the Khumbu Icefall, Mt Rainier, Scotland and the Jura.

## Attribution requirement

Whenever a photo is shown (in the app, a demo, slides or a report), credit **the author and the licence** from `manifest.csv`, with a link to the licence (`licence_url`) and ideally to the source page (`source_page_url`). Example: *"Photo: Thomas Guthruf, CC BY-SA 4.0, via Wikimedia Commons"*.

- **CC BY / CC BY-SA:** attribution is mandatory. You must also say that the image was changed: all photos here were resized and re-encoded.
- **CC BY-SA:** if you publish an adapted version of a photo (cropped, annotated and so on), that adaptation must also be released under CC BY-SA.
- **Public domain / CC0:** no attribution is legally required, but crediting the source is good practice. Public-domain rows use the Public Domain Mark URL as `licence_url`.
- Some photos show identifiable people (climbers). That is fine for testing, but think about personality rights before using them in marketing.

## Problems

- **Wikimedia rate limiting.** From about 22:00 UTC, `upload.wikimedia.org` and later the API itself answered HTTP 429 with the message *"Your request does not comply with our robot policy"* (https://w.wiki/4wJS).
  - Wikimedia's User-Agent policy expects contact information (an email address or URL) in the User-Agent. The brief asked for a generic agent without personal details, so the client was heavily throttled on a shared outbound IP.
  - Retry-After was honoured and the client backed off to one request every 8 minutes. Even so, only about one download every 30 minutes got through, so downloading was stopped.
  - **To finish the set:** download the files in `pending_candidates.csv` using a User-Agent that includes a contact the team is happy to share (for example a team email or project URL). Then check each photo by eye, as described above.
- **snow_bridge.** Commons has very few photos of snow bridges over crevasses. Searches for "snow bridge", "Schneebrücke" and "snowbridge" mostly return snow bridges over streams, which would be mislabelled for this class. Only about 2 to 5 crevasse snow-bridge photos were found, and the best one is a historic black-and-white photo from Antarctica. Unless a few more turn up, skip this class (fewer than 5 clear images). Stream snow bridges are available if the class definition is widened.
- **avalanche_debris** has 5 photos, below the 6-photo target. Four more candidates are shortlisted.

## Test a vision model on this set (Mac with Ollama)

`eval_vision.py` (standard library only) sends every photo to a local Ollama model and scores the answers:

```bash
python3 data/content/hazard-photos/eval_vision.py --model qwen2.5vl:3b            # both modes, all photos
python3 data/content/hazard-photos/eval_vision.py --modes classify --limit 5        # quick check
```

- `classify`: one prompt that names five hazard classes and asks for JSON.
- `pack`: the hazards pack's own `vision_prompt` for the photo's class (`data/content/hazards/hazards.json`).
  `no_hazard` photos get all five prompts, so false alarms show up once that class has photos.

It writes `vision_results.csv` and prints, per class, how many photos were found and how long each prompt took
(about 15 s per photo on the Mac for `qwen2.5vl:3b`). With no `no_hazard` photos yet, it can't measure false alarms.

## Finishing the set

Wikimedia rate-limits automated downloads that don't put a contact address in the User-Agent, and none was sent.
To finish, either agree on a team contact address for the User-Agent, or download the files in
`pending_candidates.csv` by hand in a browser, check each by eye, and add rows to `manifest.csv`.
