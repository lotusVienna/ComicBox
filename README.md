# ComicBox v0.2.191

Windows CBZ comic reader and library manager.

## v0.2.191 changes

- Fixes the follow-up startup failure: `QKeyCombination` is imported from `PySide6.QtCore` (its correct module), not `PySide6.QtGui`.
- Retains the keypad `+` / `-` shortcut registration and the existing direct key-event handling.

## v0.2.190 changes (superseded)

- Fixes startup crash in reader shortcut initialization caused by converting PySide6 `KeyboardModifier.KeypadModifier` directly with `int()`.
- Registers numeric keypad `+` / `-` using `QKeyCombination` and window-scoped `QShortcut`, preserving the existing slower/faster interval behavior.
- Keeps the existing direct key-event handling as a fallback for keypad events delivered to the main window.

## v0.2.19 inherited features

- Main-program navigation reuses the existing directory index when returning to the home page; it no longer launches a full NAS scan on every return. Use **Refresh** to force a new scan.
- Backspace now handles reader navigation. During slideshow, the first Backspace pauses; the next returns to the previous view. In standalone mode it closes the reader.
- Left/Right page navigation is registered at window scope for both standalone and main-program reading.
- Numeric keypad `+` increases slideshow interval by one second; numeric keypad `-` decreases it by one second. Interval remains saved in the user library configuration.
- Fullscreen reading keeps a floating slideshow/interval control at the upper-right.
- Ctrl+wheel zoom direction is reversed as requested. Scrollbar chrome is hidden while zoomed; middle-button panning remains available.
- Image rendering performs a second fit after the Qt layout settles, avoiding the early 220x220 minimum-size render.
- CBZ context-menu author metadata is stored per archive, separately from series author metadata.
- Cover search adds Jikan manga/anime and Kitsu catalogue candidates to Wikimedia Commons, Openverse and Google Books. Results remain unverified candidates; source availability and rate limits vary.
- Home navigation uses the persisted directory index rather than rescanning each time. A full scan still occurs on first launch or explicit refresh.

## Important test status

Source compilation and archive integrity are checked in this package. Windows GUI behavior, external image APIs, network rate limits, NAS-scale performance, and PyInstaller/installer builds still require testing on the target Windows machine. Cover search currently performs network requests synchronously in its dialog and may still pause while a slow source responds; this is a known limitation.

## Build

Run `build_windows.bat` on Windows with Python 3 and Inno Setup 6 installed.
