from pathlib import Path

ROOT = Path(__file__).parents[2]


def test_compose_uses_configurable_host_library_path_with_legacy_default():
    compose = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    assert '"${COMICBOX_LIBRARY_HOST_PATH:-/mnt/MyCloudHome/Comics}:/library:ro"' in compose
    assert "COMICBOX_LIBRARY_ROOT: /library" in compose
    assert "comicbox_data:/data" in compose


def test_env_example_documents_single_host_library_path():
    example = (ROOT / ".env.example").read_text(encoding="utf-8")
    assert "COMICBOX_LIBRARY_HOST_PATH=/mnt/MyCloudHome/Comics" in example
