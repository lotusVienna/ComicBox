# ComicBox 0.3.59 — Admin directory picker refinement

## Changes
- Kept the settings reload button at 42×42 px and reduced only its refresh glyph from 38 px to 19 px.
- Added a server-side directory picker for the library root setting.
- The picker lists only readable child directories within the original configured Docker library mount.
- Added parent navigation, current-path display, selection confirmation, and mobile-friendly modal layout.
- The selected path is copied into the path input; the user must still click “应用路径” to commit the change.
- Kept the existing path validation, persistent runtime configuration, and background re-indexing behavior.

## Validation
- Python source compilation passed.
- JavaScript syntax check (`node --check`) passed.
- ZIP integrity check passed.
