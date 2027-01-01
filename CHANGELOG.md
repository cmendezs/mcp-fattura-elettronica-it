# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [Unreleased]

---

## [0.10.0] - 2027-01-01

Specifiche tecniche 1.10 of the Agenzia delle Entrate. AdE publishes them as usable from 11 January 2027.

### Added
- Fiscal regime `RF21` (flat-rate regime under art. 86 of D.Lgs. 117/2017). Do not use it on invoices sent before 11 January 2027; the package does not check the date.

### Fixed
- Fiscal regime `RF20` (cross-border VAT exemption scheme) was refused by `build_cedente_prestatore` and missing from `get_regime_fiscale_codes`, although the bundled schema accepted it.

### Changed
- Ordinary invoice XSD 1.2.3 replaced by 1.2.4, simplified invoice XSD 1.0.2 replaced by 1.0.3. Documents that validated against the earlier schemas validate against these. Code that refers to the bundled schema files by name must use the new names.
- Descriptions of fiscal regimes, document types and Natura codes, and their legal references, now cite D.Lgs. 10/2026 as Specifiche tecniche 1.10 does. Natura codes N3.1, N3.2, N3.4, N4, N6.1 and N6.3 to N6.8 keep their earlier references, because 1.10 gives no new article for them.
- The default `format_id` of `archive_invoice` is `FatturaPA-1.2.4`.
- `.env.example` no longer points `FATTURA_XSD_PATH` at a file that does not exist.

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
