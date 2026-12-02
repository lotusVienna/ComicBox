# ComicBox v0.3.46

## Reader shelf presentation and keyboard navigation

- Reader's same-folder comic shelf now displays each CBZ/CBX cover (first page or embedded CBX cover) as a thumbnail icon beside its metadata-oriented label.
- CBX shelf labels use the manifest's title, custom name, and number fields, falling back to the archive filename. CBZ labels use available local metadata and otherwise the filename.
- Up/Down navigation is now intercepted at Reader child widgets as well as the main window, so focus on the shelf or thumbnail strip no longer prevents switching comics.
- Existing folder-scoped shelf discovery, multi-window Reader behavior, WEBP support, and Ctrl+D shelf visibility toggle are retained.
