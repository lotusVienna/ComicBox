"""Pure helpers for library directory presentation modes."""


def manual_mode_entries(root_key: str, directory_index: dict[str, dict]) -> dict[str, dict]:
    """Return immediate Mode-A-valid child folders as Mode-C home entries.

    A child is valid when its indexed subtree contains at least one CBZ/CBX.
    This includes container folders with comics deeper below, while excluding
    empty folders. The selected manual root itself is not shown as a card.
    """
    root_record = directory_index.get(root_key, {})
    entries: dict[str, dict] = {}
    children = root_record.get("children", []) if isinstance(root_record, dict) else []
    for child in children:
        record = directory_index.get(child, {})
        if not isinstance(record, dict) or not record.get("has_comics", False):
            continue
        entries[child] = {
            "folder": child,
            "own_files": list(record.get("own_files", [])),
            "child_count": int(record.get("child_count", 0) or 0),
        }
    return entries
