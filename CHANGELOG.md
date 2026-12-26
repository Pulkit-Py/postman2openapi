# Changelog

## Unreleased

### Changed
- Folders now supply tags in nesting order. Regenerate clients that relied on folder-prefixed paths.

### Added
- Postman `:id` path variables become `{id}` with a required path parameter.
- Docker image on GitHub Packages: `ghcr.io/pulkit-py/postman2openapi`.

## 1.1.0

### Added
- Request headers are converted to header parameters.
- Authentication is converted to security schemes: Basic, Bearer, JWT, Digest, API key and OAuth 2.0, with folder and collection inheritance.
- Header values and credentials are never copied into the spec.

### Fixed
- A request whose URL is plain text containing the word "query" no longer crashes.

## 1.0.1

- First public release on PyPI.
