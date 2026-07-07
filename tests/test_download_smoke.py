from __future__ import annotations

import json
import zipfile
from datetime import UTC, datetime
from pathlib import Path

import httpx

from garagelens.data.download import (
    DownloadStatus,
    create_manifest_record,
    download_public_nhtsa_data,
    format_inspection_report,
    inspect_nhtsa_raw_files,
    sha256_file,
)
from garagelens.data.sources import NHTSAFileSource, NHTSASourceCategory


def _source(filename: str = "sample.txt", url: str = "https://example.test/sample.txt"):
    return NHTSAFileSource(
        name="sample",
        category=NHTSASourceCategory.COMPLAINTS,
        url=url,
        destination_dir=Path("data/raw/nhtsa/complaints"),
        filename=filename,
        required=True,
        description="Sample source for downloader tests.",
    )


def test_sha256_file_reads_file(tmp_path):
    path = tmp_path / "sample.txt"
    path.write_text("garage lens\n", encoding="utf-8")

    assert sha256_file(path) == "a86c5e6bfb008110b443ca5c07a7f98670eee26d2474055acc9fd375299274b6"


def test_manifest_record_creation_includes_file_metadata(tmp_path):
    source = _source()
    path = tmp_path / source.relative_path
    path.parent.mkdir(parents=True)
    path.write_text("manifest\n", encoding="utf-8")

    record = create_manifest_record(
        source=source,
        local_path=path,
        status=DownloadStatus.DOWNLOADED,
        downloaded_at=datetime(2026, 7, 7, tzinfo=UTC),
    )

    assert record.source_name == "sample"
    assert record.status == "downloaded"
    assert record.file_size == len("manifest\n")
    assert record.sha256 == sha256_file(path)
    assert record.downloaded_at == "2026-07-07T00:00:00+00:00"


def test_downloader_streams_mocked_response_and_writes_manifest(tmp_path):
    source = _source()

    def handler(request: httpx.Request) -> httpx.Response:
        assert str(request.url) == source.url
        return httpx.Response(200, content=b"downloaded bytes")

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        summary = download_public_nhtsa_data(
            project_root=tmp_path,
            manifest_path=Path("data/artifacts/download_manifest.jsonl"),
            sources=(source,),
            client=client,
        )

    downloaded_path = tmp_path / source.relative_path
    manifest_path = tmp_path / "data/artifacts/download_manifest.jsonl"

    assert summary.ok is True
    assert downloaded_path.read_bytes() == b"downloaded bytes"
    assert not downloaded_path.with_name(f"{downloaded_path.name}.part").exists()

    manifest_record = json.loads(manifest_path.read_text(encoding="utf-8").strip())
    assert manifest_record["source_name"] == "sample"
    assert manifest_record["status"] == "downloaded"
    assert manifest_record["file_size"] == len(b"downloaded bytes")
    assert manifest_record["sha256"] == sha256_file(downloaded_path)


def test_downloader_records_failure_without_raising(tmp_path):
    source = _source(url="https://example.test/fail.txt")

    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(404)

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        summary = download_public_nhtsa_data(
            project_root=tmp_path,
            sources=(source,),
            client=client,
        )

    assert summary.ok is False
    assert len(summary.failed) == 1
    assert summary.failed[0].record.status == "failed"
    assert "404" in (summary.failed[0].record.error_message or "")


def test_downloader_skips_existing_non_empty_file(tmp_path):
    source = _source()
    path = tmp_path / source.relative_path
    path.parent.mkdir(parents=True)
    path.write_text("already here", encoding="utf-8")

    def handler(_request: httpx.Request) -> httpx.Response:
        raise AssertionError("existing files should be skipped before network access")

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        summary = download_public_nhtsa_data(
            project_root=tmp_path,
            sources=(source,),
            client=client,
        )

    assert len(summary.skipped) == 1
    assert path.read_text(encoding="utf-8") == "already here"


def test_inspection_handles_missing_files_gracefully(tmp_path):
    source = _source()

    inspections = inspect_nhtsa_raw_files(project_root=tmp_path, sources=(source,))
    report = format_inspection_report(inspections)

    assert inspections[0].exists is False
    assert "missing" in report
    assert "Missing required files" in report


def test_inspection_lists_zip_members_and_dictionary_preview(tmp_path):
    zip_source = _source(filename="sample.zip")
    txt_source = _source(filename="dictionary.txt")
    zip_path = tmp_path / zip_source.relative_path
    txt_path = tmp_path / txt_source.relative_path
    zip_path.parent.mkdir(parents=True)

    with zipfile.ZipFile(zip_path, "w") as archive:
        archive.writestr("one.csv", "a,b\n")
        archive.writestr("nested/two.csv", "c,d\n")
    txt_path.write_text("\n".join(f"line {index}" for index in range(45)), encoding="utf-8")

    inspections = inspect_nhtsa_raw_files(project_root=tmp_path, sources=(zip_source, txt_source))

    assert inspections[0].zip_members == ("one.csv", "nested/two.csv")
    assert len(inspections[1].dictionary_preview) == 40
    assert inspections[1].dictionary_preview[0] == "line 0"
