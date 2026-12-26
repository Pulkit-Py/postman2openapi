# Changelog

## Unreleased

### Changed
- Folders now supply tags in nesting order. Regenerate clients that relied on folder-prefixed paths.

### Added
- Postman `:id` path variables become `{id}` with a required path parameter.
- Saved responses are converted by status code. Their body values are left out of the spec.
- `x-www-form-urlencoded` bodies are converted.
- Docker image on GitHub Packages: `ghcr.io/pulkit-py/postman2openapi`.

### Fixed
- `null` values and form-data descriptions stored as objects no longer produce an invalid spec.

## 1.1.0

### Added
- Request headers are converted to header parameters.
- Authentication is converted to security schemes: Basic, Bearer, JWT, Digest, API key and OAuth 2.0, with folder and collection inheritance.
- Header values and credentials are never copied into the spec.

### Fixed
- A request whose URL is plain text containing the word "query" no longer crashes.

## 1.0.1

- First public release on PyPI.
