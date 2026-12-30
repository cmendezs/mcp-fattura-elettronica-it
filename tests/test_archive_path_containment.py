"""Archive tools must never read or write outside the configured archive root."""

from __future__ import annotations

import base64
import json
import zipfile
from io import BytesIO
from pathlib import Path
from typing import Any

import pytest
from fastmcp.client import Client

from mcp_fattura_elettronica_it.archive.pacchetto import build_pacchetto_di_versamento
from mcp_fattura_elettronica_it.server import mcp

_DOC = b"<FatturaElettronica/>"
_DOC_B64 = base64.b64encode(_DOC).decode()

_BAD_IDS = [
    "../escaped",
    "../../escaped",
    "sub/escaped",
    "..\\escaped",
    "..",
    ".hidden",
    "a..b",
    "null\x00byte",
    "newline\n",
    "with space",
    "C:evil",
    "x" * 129,
]


@pytest.fixture()
def archive_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path / "outer" / "archive"
    monkeypatch.setenv("CONSERVAZIONE_STORAGE_PATH", str(root))
    return root


async def _call(tool: str, **args: Any) -> dict[str, Any]:
    async with Client(mcp) as client:
        result = await client.call_tool(tool, args)
    return json.loads(result.content[0].text)


def _files_outside(tmp_path: Path, root: Path) -> list[Path]:
    return [p for p in tmp_path.rglob("*") if p.is_file() and not p.is_relative_to(root)]


@pytest.mark.asyncio
@pytest.mark.parametrize("document_id", _BAD_IDS)
async def test_archive_rejects_unsafe_id(document_id: str, archive_root: Path, tmp_path: Path):
    result = await _call("it__archive_invoice", document_base64=_DOC_B64, document_id=document_id)
    assert result.get("error_code") == "INVALID_DOCUMENT_ID"
    assert [p for p in tmp_path.rglob("*") if p.is_file()] == []


@pytest.mark.asyncio
async def test_archive_rejects_absolute_id(archive_root: Path, tmp_path: Path):
    target = tmp_path / "absolute"
    result = await _call("it__archive_invoice", document_base64=_DOC_B64, document_id=str(target))
    assert result.get("error_code") == "INVALID_DOCUMENT_ID"
    assert _files_outside(tmp_path, archive_root) == []


@pytest.mark.asyncio
@pytest.mark.parametrize("tool", ["it__retrieve_archived_invoice", "it__verify_archive_integrity"])
async def test_read_tools_cannot_reach_another_archive(
    tool: str, archive_root: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    other = tmp_path / "outer" / "other"
    monkeypatch.setenv("CONSERVAZIONE_STORAGE_PATH", str(other))
    archived = await _call("it__archive_invoice", document_base64=_DOC_B64, document_id="secret")
    assert archived["document_id"] == "secret"

    monkeypatch.setenv("CONSERVAZIONE_STORAGE_PATH", str(archive_root))
    for document_id in ("../other/secret", str(other / "secret")):
        result = await _call(tool, document_id=document_id)
        assert result.get("error_code") == "INVALID_DOCUMENT_ID"
        assert "document_base64" not in result


@pytest.mark.asyncio
async def test_symlink_out_of_archive_is_refused(archive_root: Path, tmp_path: Path):
    archive_root.mkdir(parents=True)
    victim = tmp_path / "victim"
    victim.write_bytes(b"keep")
    (archive_root / "link.dat").symlink_to(victim)

    written = await _call("it__archive_invoice", document_base64=_DOC_B64, document_id="link")
    assert written.get("error_code") == "INVALID_DOCUMENT_ID"
    read = await _call("it__retrieve_archived_invoice", document_id="link")
    assert read.get("error_code") == "INVALID_DOCUMENT_ID"
    assert victim.read_bytes() == b"keep"


@pytest.mark.asyncio
async def test_existing_document_is_not_overwritten(archive_root: Path):
    await _call("it__archive_invoice", document_base64=_DOC_B64, document_id="inv-1")
    again = await _call(
        "it__archive_invoice",
        document_base64=base64.b64encode(b"other").decode(),
        document_id="inv-1",
    )
    assert again.get("error_code") == "DOCUMENT_EXISTS"
    kept = await _call("it__retrieve_archived_invoice", document_id="inv-1")
    assert base64.b64decode(kept["document_base64"]) == _DOC


@pytest.mark.asyncio
async def test_corrupt_metadata_is_not_echoed(archive_root: Path):
    archive_root.mkdir(parents=True)
    (archive_root / "bad.dat").write_bytes(b"x")
    (archive_root / "bad.meta.json").write_text('{"private": "do-not-leak"}')
    result = await _call("it__retrieve_archived_invoice", document_id="bad")
    assert result["error_code"] == "ARCHIVE_ERROR"
    assert "do-not-leak" not in json.dumps(result)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "document_id", ["IT01234567890_00001.xml", "IT01234567890_00001.xml.p7m", "a-b_C.1", "x" * 128]
)
async def test_legitimate_ids_round_trip(document_id: str, archive_root: Path):
    result = await _call("it__archive_invoice", document_base64=_DOC_B64, document_id=document_id)
    assert result["document_id"] == document_id
    verified = await _call("it__verify_archive_integrity", document_id=document_id)
    assert verified["integrity_valid"] is True


@pytest.mark.parametrize(
    "filename",
    [
        "../evil.xml",
        "/etc/evil",
        "a/b.xml",
        "..\\evil.xml",
        "C:evil",
        "..",
        "",
        "IPdV.xml",
        "ipdv.xml",
        "n\x00l",
    ],
)
def test_pdv_rejects_unsafe_filename(filename: str):
    with pytest.raises(ValueError, match="filename"):
        build_pacchetto_di_versamento([(filename, b"x")], {})


def test_pdv_rejects_duplicate_filename():
    with pytest.raises(ValueError, match="filename"):
        build_pacchetto_di_versamento([("a.xml", b"1"), ("a.xml", b"2")], {})


def test_pdv_accepts_ordinary_filenames():
    pdv = build_pacchetto_di_versamento([("Fattura n. 1 (è).xml", b"1"), ("b.xml.p7m", b"2")], {})
    with zipfile.ZipFile(BytesIO(pdv)) as zf:
        assert zf.namelist() == ["Fattura n. 1 (è).xml", "b.xml.p7m", "IPdV.xml"]
