from comicbox.library_modes import filter_hidden_entries, is_hidden_path


def test_hidden_folder_hides_its_descendants_but_not_siblings(tmp_path):
    hidden = tmp_path / "Series A"
    child = hidden / "Volume 1"
    sibling = tmp_path / "Series B"
    assert is_hidden_path(str(child), [str(hidden)])
    assert not is_hidden_path(str(sibling), [str(hidden)])


def test_hidden_archive_is_exact_and_folder_entries_are_filtered(tmp_path):
    folder = tmp_path / "Series"
    archive = folder / "Book.cbz"
    another = folder / "Other.cbz"
    assert is_hidden_path(str(archive), [str(archive)])
    assert not is_hidden_path(str(another), [str(archive)])
    entries = {str(folder): {"folder": str(folder)}, str(tmp_path / "Other"): {"folder": str(tmp_path / "Other")}}
    assert list(filter_hidden_entries(entries, [str(folder)])) == [str(tmp_path / "Other")]


def test_hidden_path_comparison_is_case_and_separator_normalized(tmp_path):
    folder = tmp_path / "Series"
    child = folder / "Book.cbz"
    assert is_hidden_path(str(child), [str(folder).swapcase()])
