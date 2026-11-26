# Vitrivr video search

An Angular 15 + Angular Material update of `vitrivr-ng-min` with a dark interface: text search, JPG/PNG or pasted-screenshot search, uploaded-video search, and video playback with a seekable scene timeline. Search is the only navigation section; results open a video player.

## Run the first demo

The repository includes two MP4s, seven indexed segments, real thumbnails, captions, and precomputed visual descriptors. No indexing server, API generation, DRES login, or model download is needed.

```powershell
npm.cmd install
npm.cmd start
```

Open **http://localhost:4200/**. On shells without the PowerShell execution-policy restriction, `npm` works in place of `npm.cmd`.

1. **Description:** enter `a brown bear in a river`, then click **Search videos**. Expect five wildlife segments. Try `flowers blooming` for two flower segments.
2. **Image upload:** select **Image search**. Download either example frame using the links below the upload area, choose that JPG, and click **Search videos**. The corresponding segment should rank first.
3. **Screenshot paste:** capture the picture area of a playing or paused demo video, return to Video Search, and paste with **Ctrl+V** (or **⌘V**). A preview appears; click **Search videos**. JPG and PNG inputs up to 10 MB are accepted.
4. **Video upload:** select **Video search**, download a sample MP4 using the links in that tab, and choose it. Five preview frames appear. Click **Search videos**; the matching video's segments should rank first. MP4 and WebM files up to 100 MB are accepted.
5. Open the wildlife result at **00:03**. The video player loads the MP4 and seeks after its metadata is ready. Click **Scene 3** to seek to **00:06**, or drag the timeline slider. Refreshing the segment URL restores the selected moment.
6. Use **Back to Video Search** to continue searching.

The bundled demo uses caption-token matching for descriptions and spatial RGB frame similarity for images and videos. Video search samples five frames across the selected video and ranks each indexed segment by its best frame similarity. Live retrieval uses Vitrivr.

## Video search and backend data

The selected video's original browser `File` is available as `videoQuery.file` in `VideoSearchComponent`. Its object URL is `videoQuery.previewUrl`, and sampled images are in `videoQuery.frames` (`base64`, `dataUrl`, `descriptor`, and `time`). The selected file stays in browser memory; it does not alter `index.json`.

`VideoLibraryService.searchVideo(video)` is the backend integration point. With Vitrivr selected, it checks the collection once, sends each sampled frame through the existing IMAGE query endpoint, removes duplicate segment matches, and combines their timelines. The highest frame score determines each segment's rank. This supports the verified image-query contract without assuming a native video-upload API. A backend that accepts original video files can instead receive `videoQuery.file` in `FormData` using its documented upload endpoint.

Video search compares visual frames; it does not search the uploaded video's audio or require permanent ingestion. Removing or replacing the selected video releases its object URL. Cancelling extraction or navigating away during reading stops the pending decoder operation.

## Connect a pre-indexed Vitrivr collection

Expand **Collection settings**, choose **Vitrivr engine**, and enter the actual service addresses. Click **Check connection**, then **Save settings**.

| Setting | Default / meaning |
| --- | --- |
| API base URL | `http://localhost:7070` |
| Collection / schema | `V3C`, retained from the original repository; replace with your indexed TiBaVA schema |
| Query format | Original engine, matching the existing generated client; current factory-operator format is also available |
| CLIP field | `clip`; must accept both TEXT and IMAGE queries |
| Time unit | Nanoseconds, matching the original parser; milliseconds and seconds are selectable |
| MP4 URL template | `http://localhost:8080/media/{collection}/{filename}` |
| Thumbnail URL template | `http://localhost:8080/thumbnails/{collection}/{prefix1}/{prefix2}/{segmentId}.jpg` |

Collection selection is persisted separately in `tibava.video.settings`. The complete schema name is used, including URL encoding. Changing settings clears cached search results.

The app checks **GET /api/schema/list** and requires the selected schema to exist before **POST /api/{schema}/query**. Both modes use the same CLIP retrieval pipeline. Text inputs are `{type: "TEXT", data: "..."}`; images are `{type: "IMAGE", data: "<raw base64>"}`, without the browser data-URL prefix.

Indexed segments need start/end times, source `partOf` relations, and a source `file.path`. The adapter accepts the original flat `source.parts` response and the current nested `segment.relationship.partOf` response with descriptors. It converts backend time units to seconds once. Source filenames keep their original extension, dots, and spaces.

Media templates support `{collection}`, `{videoId}`, `{filename}`, `{path}`, `{segmentId}`, `{prefix1}`, and `{prefix2}`. Values are URL encoded. `{path}` keeps directory separators; use it only when the server serves the indexed directory layout. For example, an indexed `interview.final.mp4` stays `interview.final.mp4`.

Serve browser-compatible MP4s with `Content-Type: video/mp4`, a content length, and HTTP byte-range support for seeking. The API must allow the Angular origin via CORS. Use HTTPS service URLs when hosting the Angular app over HTTPS.

The demo timeline contains all indexed segments. Live playback shows the segments returned by the search, sorted by start time; it does not assume an undocumented endpoint for retrieving an entire video timeline. Live video metadata is retained for refresh in the same browser session.

## API and playback checks

At implementation time:

- The local generated engine client and original settings were inspected. The local API on port 7070 did not respond.
- Port 8080 returned an EnterpriseDB landing page, so it was not a verified video origin.
- Public `team/video` branch lookups for Vitrivr engine, Cineast, and UI repositories returned 404. A running deployment of that branch was not available to validate.
- The current upstream [OpenAPI document](https://github.com/vitrivr/vitrivr-engine/blob/dev/vitrivr-engine-server/doc/oas.json), [input model](https://github.com/vitrivr/vitrivr-engine/blob/dev/vitrivr-engine-query/src/main/kotlin/org/vitrivr/engine/query/model/api/input/InputData.kt), [query example](https://github.com/vitrivr/vitrivr-engine/blob/dev/example-configs/query-clip-deduplicated.json), and [result model](https://github.com/vitrivr/vitrivr-engine/blob/dev/vitrivr-engine-query/src/main/kotlin/org/vitrivr/engine/query/model/api/result/QueryResultRetrievable.kt) were checked to implement the optional current dialect.
- The bundled MP4s were decoded in Chrome, indexed at three-second intervals, and used for real playback/seek checks. Live retrieval remains dependent on your deployment's schema, field configuration, exporters, and API version.

## Build and checks

```powershell
npm.cmd run build
npm.cmd run test:video
npm.cmd run test:video:browser
```

The production output is `dist/vitrivr-ng-min`. The existing Angular size budgets remain in place; the Material app can emit budget warnings below the hard limits. Production builds inline the existing Google Fonts stylesheet and need network access.

`test:video` runs the focused adapter, collection, image/video validation, frame-result merging, and playback-seeking tests in ChromeHeadless. Set `CHROME_BIN` if Chrome is not detected:

```powershell
$env:CHROME_BIN = 'C:/Program Files/Google/Chrome/Application/chrome.exe'
npm.cmd run test:video
```

The browser smoke script requires Node 22+ and an installed Chrome. It starts a temporary server for the built app and tests text search, JPG upload, pasted PNG, both sample MP4 uploads, invalid-video recovery, result seeking, timeline seeking, refresh, and mobile width. Screenshots are saved under ignored `tmp/video-qa/`. To use another browser path:

```powershell
node scripts/smoke-video.mjs 'C:/path/to/chrome.exe'
```

Regenerate thumbnails and the caption/visual index after replacing the demo videos:

```powershell
npm.cmd run index:demo
```

Edit the video descriptions in `scripts/index-demo.mjs` when using other clips. The script verifies decoded timestamps and rejects an index whose segment thumbnails are all identical.

Sample media sources: [MDN flower MP4](https://interactive-examples.mdn.mozilla.net/media/cc0-videos/flower.mp4) and [W3Schools wildlife MP4](https://www.w3schools.com/html/movie.mp4). The original competition components remain in the source tree; the TiBaVA app uses a typed HttpClient adapter and does not require regenerated OpenAPI clients for its build.

## License

See [LICENSE](LICENSE).
