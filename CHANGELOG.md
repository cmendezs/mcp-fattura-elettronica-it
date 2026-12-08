# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [Unreleased]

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
