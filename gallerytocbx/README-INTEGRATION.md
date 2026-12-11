# GalleryToCbxWeb source integrated into ComicBox

`Program.cs` and `GalleryToCbxWeb.csproj` are the original downloader/CBX builder source supplied by the user. They are compiled as part of the ComicBox multi-stage Docker build.

This directory is **not** a separate Docker Compose service. The compiled worker is launched by `server/entrypoint.sh` inside the `comicbox-server` container and binds only to `127.0.0.1:8781`. Users interact only with ComicBox at port 8780.
