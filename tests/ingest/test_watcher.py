"""Watched folder stability and client folder checks."""

from app.ingest.watcher import FolderWatcher


def test_partial_file_is_ignored_until_stable(upload_context, tmp_path):
    watch = tmp_path / "watch"
    inbox = watch / "NORTH"
    inbox.mkdir(parents=True)
    source = inbox / "partial.pdf"
    source.write_bytes(b"%PDF-1.4 sample")
    watcher = FolderWatcher(watch, upload_context.factory, 1_000_000, upload_context.settings.data_dir)
    watcher.scan_once(now=0)
    assert source.exists()
    watcher.scan_once(now=1.9)
    assert source.exists()
    watcher.scan_once(now=2.1)
    assert not source.exists()
    assert (inbox / "processed" / "partial.pdf").exists()


def test_unknown_client_folder_is_ignored(upload_context, tmp_path, caplog):
    watch = tmp_path / "watch"
    unknown = watch / "UNKNOWN"
    unknown.mkdir(parents=True)
    source = unknown / "invoice.pdf"
    source.write_bytes(b"%PDF-1.4 sample")
    watcher = FolderWatcher(watch, upload_context.factory, 1_000_000, upload_context.settings.data_dir)
    watcher.scan_once(now=0)
    watcher.scan_once(now=3)
    assert source.exists()
    assert "unknown watched folder" in caplog.text
