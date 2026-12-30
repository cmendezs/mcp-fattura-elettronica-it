# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [Unreleased]

---

## [0.9.3] - 2026-12-31

### Security
- `it__archive_invoice`, `it__retrieve_archived_invoice` and `it__verify_archive_integrity` accepted a `document_id` containing `../` or an absolute path, which allowed `.dat` and `.meta.json` files to be written, and archived documents to be read, outside the archive directory (CWE-22, versions 0.5.0 to 0.9.2). The value is now validated and the resolved path must stay inside the archive. Reported by Tongzhao Liu.
- `it__build_pacchetto_versamento` refuses filenames containing a path, duplicate filenames, and the reserved name `IPdV.xml`, so the ZIP cannot write outside the folder it is extracted to.
- Archive tool errors no longer include server paths or the content of stored metadata.

### Changed
- `document_id` accepts 1 to 128 ASCII letters, digits, `.`, `_` and `-`, starting with a letter or digit. Other values return `INVALID_DOCUMENT_ID`. Documents archived earlier under an ID with other characters, such as spaces or `/`, can no longer be retrieved by that ID; their files are untouched.
- Archiving under an existing `document_id` returns `DOCUMENT_EXISTS`. It previously replaced the archived document.
- Lower-bound pin on `mcp-einvoicing-core` raised to `>=1.43.0`.

---

## [0.9.2] - 2026-12-08

### Security
- A confirmation token now only confirms the tool and the arguments it was issued for. Previously any unexpired token was accepted, so a token issued for one sign, submit or delete tool could execute another one, or the same one with different arguments. A mismatched call now returns `awaiting_confirmation` with a new token.

### Changed
- Lower-bound pin on `mcp-einvoicing-core` raised to `>=1.39.0`.

---

## [0.9.1] - 2026-09-12

### Changed
- Lower-bound pin on `mcp-einvoicing-core` raised to `>=1.34.1` (was `>=1.34.0`). This package's own CI now runs `CHECK_PUBLIC_HYGIENE`, the pre-publish audit check that blocks accidental citations of the private orchestration repo.

---

## [0.7.0] - 2026-08-22

### Added
- Initial changelog. Prior release history is recorded in the Git tags and
  GitHub Releases for this repository.
