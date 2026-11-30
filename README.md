# ComicBox v0.3.20

## v0.3.20 鈥?鏅鸿兘绯诲垪灏侀潰绠＄悊

**鏅鸿兘绯诲垪灏侀潰绠＄悊锛圫mart Series Cover Management锛?* 鏄?ComicBox 鐨勫熀纭€鍔熻兘锛岀粺涓€璐熻矗绯诲垪灏侀潰鐨勮嚜鍔ㄥ彂鐜般€佹墜鍔ㄥ鍏ャ€佷紭鍏堢骇鍜屾樉绀恒€?
- 鑷姩鍙戠幇绯诲垪鏂囦欢澶逛腑鐨勫懡鍚嶅皝闈紝渚嬪 `<绯诲垪鍚?_cover.webp`銆乣cover.jpg`銆乣poster.png`銆?- 鎵嬪姩瀵煎叆鍥剧墖鍚庯紝淇濈暀鍘熸牸寮忓苟淇濆瓨涓?`<绯诲垪鍚?_cover.<鍚庣紑>`锛涚洰鏍囨枃浠堕獙璇佹垚鍔熴€佸厓鏁版嵁淇濆瓨鍚庢墠鍒犻櫎婧愭枃浠躲€?- 灏侀潰浼樺厛绾э細鐢ㄦ埛淇濆瓨鐨勫皝闈?> 绯诲垪鏂囦欢澶硅嚜鍔ㄥ彂鐜扮殑灏侀潰 > CBZ/CBX 鍐呭祵灏侀潰銆?- 涓婚〉鍗＄墖鍒涘缓鏃跺悓姝ヨ鍙栫郴鍒楀皝闈紝閬垮厤鍙緷璧栧悗鍙版壂鎻忎俊鍙疯€屾樉绀哄崰浣嶅浘銆?- 涓婁紶鎴栧埛鏂板悗鏇存柊婕敾搴撴樉绀猴紱淇濈暀璁剧疆鑿滃崟鐗堟湰鍙峰強 F5 鍒锋柊鍔熻兘銆?- 鑻ョ洰鏍囩洰褰曟病鏈夊啓鍏?閲嶅懡鍚嶆潈闄愶紝瀵煎叆浼氭姤閿欙紝涓嶅簲鎻愮ず鎴愬姛鎴栧垹闄ゆ簮鏂囦欢銆?
## v0.3.17 鈥?灏侀潰璺緞涓?F5 蹇嵎閿慨澶?
- 淇鎵嬪姩涓婁紶绯诲垪灏侀潰鍚庣殑璺緞閿笉涓€鑷撮棶棰橈紝鍏煎 Windows 璺緞澶у皬鍐欏拰瑙勮寖鍖栧樊寮傦紝纭繚鍏冩暟鎹繚瀛樸€佸崱鐗囨樉绀哄拰鍚庡彴鎵弿浣跨敤鍚屼竴鐩綍閿€?- F5 浣跨敤搴旂敤绾у揩鎹烽敭锛屽湪婕敾搴撻椤靛拰绯诲垪椤甸潰鍧囧彲鍒锋柊锛涚嫭绔?Reader 椤甸潰涓嶅搷搴斻€?- 璁剧疆鑿滃崟鐗堟湰鍙风户缁樉绀哄湪鈥滄鏌ユ洿鏂扳€濆悗闈€?

## v0.3.15 鈥?璁剧疆鑿滃崟銆佸皝闈笂浼犱笌 F5 鍒锋柊瀹屽杽

- 鍥剧墖鏂囦欢澶瑰彲鎵撳寘涓?CBX锛堥粯璁わ紝ComicBox 鍘熺敓鏍煎紡锛夋垨 CBZ銆?- 璁剧疆鑿滃崟闅愯棌骞荤伅鐗囪嚜鍔ㄧ炕椤佃缃叆鍙ｏ紝闃呰鍣ㄤ腑鐨勫够鐏墖鍔熻兘淇濈暀銆?
- Removed the extra application-wide toolbar row that caused Refresh to appear above the page controls.
- Home toolbar order is Search 鈫?Cover layout 鈫?Refresh 鈫?Add Directory 鈫?Settings.
- Series toolbar places Refresh immediately after the cover-layout control; it refreshes the library index without adding a separate top row.
- Reader pages do not create or display a library Refresh button.
- Removed the unrequested Ctrl+D toolbar-visibility shortcut; Ctrl+H sidebar behavior and other existing shortcuts remain.
- Kept the hidden vertical scrollbars with native mouse-wheel scrolling and retained removal of the four unused settings actions.

# ComicBox v0.3.14

## v0.3.14
- Added Ctrl+D to hide/show the top toolbar; the preference is saved and restored on next launch.
- Added Ctrl+D to the configurable shortcut settings dialog.
- Fixed Ctrl+H shortcut routing by using application-wide shortcut context; it toggles the left navigation/sidebar on Home, Series, and Reader pages.
- Added right-click actions to both Recent Added lists: open comic, reveal in Explorer, copy path, and remove from Recent Added (without deleting the archive).
- Made Home and Series navigation sidebars resizable with a clearer splitter handle; widths persist between launches.

## v0.3.11
- Homepage display options are limited to 2:3 portrait covers, 1:1 square covers, and list view.
- List/card layout switching rebuilds from the in-memory library index and does not trigger a NAS rescan.
- CBX volume cards show display name, series, page count, archive type, and Tags.
- The right-click menu always includes 鈥滄墦寮€浣滃搧缃戦〉鈥? it is enabled only when the CBX Web field contains a valid HTTP(S) URL.

# ComicBox v0.3.10

Windows CBZ comic reader and library manager.

## v0.3.5 changes (based on the published v0.2.192 source)

### Persistent and incremental library index
- Load the local directory index first and display the last successful library immediately.
- Compare directory modification timestamps in a background worker. Unchanged folders reuse their cached direct CBZ/child-directory listing, while child folders are still checked independently so nested changes are found.
- A changed folder is enumerated again; newly discovered CBZ files enter the recent-added list, and removed CBZ files/directories disappear from the refreshed index.
- A missing cached CBZ forces its containing folder to be enumerated again, even if the NAS timestamp did not change.
- NAS/root access errors abort the current index generation. The previous successful index remains in place and the existing library stays visible.
- Index writes use a temporary file and atomic replacement; the previous index is copied to `directory_index.json.bak` before replacement.
- A malformed index is reported on startup and is not silently replaced by an empty index or automatically followed by a full scan. An explicit Refresh starts a rebuild.
- An unfinished scan never emits or commits a partial directory index.

### Navigation and UI
- Switching A/B/C browse mode automatically starts a background index comparison.
- The series page now has a persistent left-side CBZ list and a Hide List control. `Ctrl+H` toggles it on the series page and in the reader; entering reading mode switches to the reader's own volume list.
- Removed the hidden update button from the status bar and removed status-bar item borders/size grip to eliminate the extra separators near Ready.

### Faster CBZ opening
- ZIP central-directory enumeration now runs in a worker for both Explorer standalone launch and in-app opening. The UI no longer waits synchronously for `ZipFile.namelist()`.
- Page decoding and thumbnail work continue to use background workers.

## Test status
- Python syntax compilation and ZIP integrity are checked when packaging.
- Windows GUI behavior, NAS timestamp behavior, real NAS disconnect/reconnect, PyInstaller build, and perceived startup/opening speed still require testing on the target Windows machine.

## Build
Run `build_windows.bat` on Windows with Python 3 and Inno Setup 6 installed.


## 鐙珛闃呰鍣紙v0.3.5锛?
浠庢湰鐗堟湰寮€濮嬶紝ComicBox 閲囩敤鍗曚粨搴撱€佸弻杩涚▼/鍙?EXE 鏋舵瀯锛?
- `ComicBox.exe`锛氭极鐢诲簱銆佺洰褰曠储寮曞拰绠＄悊鐣岄潰銆?- `ComicBoxReader.exe`锛氱嫭绔?CBZ 闃呰杩涚▼銆?
浠庢极鐢诲簱鎵撳紑 CBZ 鏃讹紝浼氬惎鍔ㄧ嫭绔?Reader 杩涚▼锛沇indows 鐨?`.cbz` 鏂囦欢鍏宠仈涔熸寚鍚?`ComicBoxReader.exe`銆備袱涓▼搴忎娇鐢ㄥ悓涓€ Windows 鐢ㄦ埛閰嶇疆鐩綍锛屼互鍏变韩闃呰杩涘害鍜岃缃€?
杩愯 `build_windows.bat` 浼氬垎鍒瀯寤轰袱涓?EXE銆傚綋鍓嶆媶鍒嗛樁娈靛鐢ㄧ幇鏈?Reader UI/瑙ｇ爜浠ｇ爜锛屽悗缁啀閫愭鎶婇槄璇诲櫒瀹炵幇浠?`comicbox/reader.py` 涓娊绂讳负鐙珛妯″潡銆?

## v0.3.5 Reader startup optimization

- ComicBoxReader is now packaged as PyInstaller `onedir` instead of `onefile`. This avoids extracting the full application bundle into a temporary directory on every CBZ double-click.
- The installer places the Reader runtime under `ComicBoxReader\`, and the library launches that executable.
- Standalone path normalization uses `abspath` rather than `Path.resolve` to avoid unnecessary path resolution against a network share before the window appears.
- This is an architectural startup optimization; actual timing improvement must be measured on the target Windows/NAS environment.


## v0.3.5

- 涓荤▼搴忛椤典笌绯诲垪椤甸潰宸︿晶鏍忔敼涓哄彲鎷栧姩鍒嗛殧鍣紝鍙敤榧犳爣宸﹀彸璋冩暣瀹藉害銆?- 鍒嗛殧绾挎偓鍋滄椂楂樹寒锛岄椤典笌绯诲垪椤甸潰鍒嗗埆璁颁綇涓婃璋冩暣鐨勫搴︺€?

## v0.3.5

- 鍙嶈浆 Reader 鐨?Ctrl + 榧犳爣婊氳疆缂╂斁鏂瑰悜锛氬悜鍓嶆粴鍔ㄦ斁澶э紝鍚戝悗婊氬姩缂╁皬銆?

## v0.3.6

- 鍦ㄤ富绋嬪簭璁剧疆鑿滃崟涓柊澧炩€滃皢鍥剧墖鏂囦欢澶规墦鍖呬负 CBZ鈥濄€?- 鏀寔閫掑綊鏀堕泦甯歌鍥剧墖鏍煎紡锛屾寜鑷劧鏂囦欢鍚嶉『搴忓啓鍏?CBZ锛屽苟淇濈暀瀛愮洰褰曠浉瀵硅矾寰勩€?- 浣跨敤 ZIP_STORED锛岄伩鍏嶅 JPEG/PNG/WebP 绛夊凡鍘嬬缉鍥剧墖閲嶅鍘嬬缉锛涘悗鍙版墦鍖呭苟鏄剧ず杩涘害锛屽彲鍙栨秷銆?

## v0.3.7 鈥?CBX native archive foundation

- Added the ComicBox-native `.cbx` ZIP container with `manifest.json`, `index.json`, original image bytes under `pages/`, and a generated `cover.jpg`.
- Added CBZ-to-CBX conversion from Settings. Conversion runs in a worker, validates the source ZIP and generated CBX, and only then replaces the source CBZ. A same-name CBX is never overwritten.
- CBX metadata schema follows the user's selected fields: Title, Series, CustomName (replacing Volume), Number, Summary, Writer, Source, Date, LanguageISO, image formats, AgeRating, BlackAndWhite, reading direction, PageCount, Characters, Genre, Tags, and Web.
- The library scanner, recent-added list, archive launcher, and standalone reader now recognize `.cbx` alongside `.cbz`.
- CBX v1 stores original page bytes without recompressing images. Page order is natural-sorted and original filenames are retained in the index.

### Current CBX v1 limitations
- Metadata editing UI and SQLite-backed CBX catalog records are not yet implemented. Metadata is currently initialized during conversion; this is the first integration milestone, not the complete CBX roadmap.
- Cover is generated from the first naturally sorted page. Thumbnail cache continues to use the existing ComicBox cache pipeline.
- Windows GUI, NAS rename/rollback behavior, and PyInstaller packaging still require testing on the target Windows machine.

### Test status
- `python -m py_compile comicbox/*.py run.py reader_run.py` 鈥?passed.
- `python -m unittest discover -s tests -v` 鈥?passed (3 tests).


## v0.3.8 鈥?Installer registry fix
- 淇 CBX 鏂囦欢鍏宠仈娉ㄥ唽椤硅鏀惧湪 `[Run]` 鍖烘瀵艰嚧 Inno Setup 缂栬瘧澶辫触鐨勯棶棰樸€?- 灏?CBX 娉ㄥ唽琛ㄩ」绉诲叆 `[Registry]` 鍖烘锛屽惎鍔ㄧ▼搴忛」淇濈暀鍦?`[Run]`銆?
## v0.3.9 鈥?CBX metadata and catalog integration
- Added a CBX metadata editor for Title, Series, CustomName, Number, Summary, Writer, Source, Date, LanguageISO, AgeRating, BlackAndWhite, reading direction, Characters, Genre, Tags, and Web.
- Format and PageCount are displayed as automatically detected/read-only values.
- Metadata edits rewrite only `manifest.json` into a temporary archive, validate it, and replace the original with a rollback backup retained until validation succeeds.
- Added a SQLite sidecar catalog keyed by absolute path, file size, and nanosecond mtime. It stores manifest metadata, page index, and reading progress.
- CBX reader startup can reuse a matching SQLite page index; stale entries fall back to reading the archive.
- CBX cards now display their actual file type instead of hard-coded `CBZ`; directory status labels use the neutral 鈥滄湰婕敾鈥?count.
- SQLite failures are non-fatal to reading; existing JSON reading-progress storage remains the fallback.
- NAS disconnect/reconnect, Windows GUI interaction, installer build, and filesystem-specific atomic rename behavior still require target-machine verification.


## v0.3.10 鈥?CBX metadata workflow and library card improvements
- Metadata archive rewriting and SQLite catalog updates now run in a background QRunnable so the main window remains responsive during large CBX saves.
- `manifest.json` `display_name` is derived from `CustomName` plus an optional `Number`, separated by one space (example: `鐖变附鍎?01`).
- CBX volume cards show the indexed page count and expose a clickable 鈥滄墦寮€浣滃搧缃戦〉鈥?link when `Web` contains an HTTP(S) URL.
- Added library search across indexed archive paths and metadata JSON, covering title/name, characters, genres, and tags. Search results filter matching library folder cards.
- Added home/series cover presentation ratios: 3:5 portrait, 2:3 portrait, and 1:1 square.
- Added regression checks for derived display_name and SQLite metadata search.
- Automated tests pass in the development environment; Windows GUI responsiveness, real NAS performance, and full library search coverage still require target-machine testing.


## v0.3.17 鍚姩绱㈠紩琛屼负

- 姝ｅ父鍚姩鏃朵紭鍏堜粠 `%APPDATA%\ComicBox\directory_index.json` 鍜?`library.json` 璇诲彇鏈湴鐩綍蹇収銆?- 瀛樺湪鏈夋晥绱㈠紩鏃讹紝涓嶈嚜鍔ㄩ亶鍘?NAS锛屼篃涓嶉€愪釜 stat 婕敾鏂囦欢锛涙渶杩戞坊鍔犻『搴忎粠鏈湴 `library.json` 蹇収鎭㈠銆?- 娌℃湁绱㈠紩鏃堕娆℃坊鍔?鍚姩婕敾搴撲細寤虹珛瀹屾暣绱㈠紩銆?- 鐢ㄦ埛鐐瑰嚮鈥滃埛鏂扳€濇垨娣诲姞婕敾鐩綍鏃讹紝鎵嶆墽琛岀洰褰曟壂鎻忓苟鏇存柊绱㈠紩銆?- NAS 绂荤嚎鏃朵繚鐣欐湰鍦板揩鐓э紱鎵弿澶辫触涓嶄細瑕嗙洊涓婁竴娆℃垚鍔熺殑绱㈠紩銆?- 鍒囨崲 A/B/C 鎴栧崱鐗囨樉绀烘ā寮忓彧閲嶇粯鐣岄潰锛屼笉瑙﹀彂鎵弿銆?
