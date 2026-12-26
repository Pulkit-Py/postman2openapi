![postman2openapi: turn a Postman collection into an OpenAPI 3.0 spec](https://raw.githubusercontent.com/Pulkit-Py/postman2openapi/master/docs/social-preview.png)

# postman2openapi

[![PyPI](https://img.shields.io/pypi/v/postman2openapi)](https://pypi.org/project/postman2openapi/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

Convert Postman collections to **OpenAPI 3.0** (Swagger) specs in YAML or JSON. The only dependency is PyYAML.

## Install

```bash
pip install postman2openapi
```

Requires Python 3.7 or later.

## Usage

Export your collection from Postman as JSON, then run:

```python
from postman2openapi import (
    PostmanToOpenAPIConverter,
    read_postman_collection,
    write_openapi_spec,
)

collection = read_postman_collection("collection.json")
spec = PostmanToOpenAPIConverter().parse_postman_collection(collection)

write_openapi_spec(spec, "openapi.yaml")                 # YAML (default)
write_openapi_spec(spec, "openapi.json", format="json")  # JSON
```

Create a new converter for each collection, because it keeps the paths it has already converted.

## Docker

No Python needed. This converts `collection.json` in the current folder:

```bash
docker run --rm -i ghcr.io/pulkit-py/postman2openapi - < collection.json > openapi.yaml
```

Add `-f json` after the `-` for JSON. The image runs on amd64 and arm64.

## What gets converted

| Postman | OpenAPI |
|---|---|
| Collection name, description, version | `info` |
| Request URL and method | `paths` |
| Request name and description | `summary` and `description` |
| Query parameters and headers | `parameters` |
| Authentication | `securitySchemes` and `security` |
| JSON body | `requestBody` with a schema inferred from the example |
| Form-data body | `multipart/form-data` schema |

### Authentication

Basic, Bearer, JWT, Digest, API key and OAuth 2.0 are supported. Auth set on the collection or a folder is inherited by the requests inside it, and "No Auth" switches it off, just as in Postman. An `Authorization` header typed in by hand is recognised too.

**Your secrets stay out of the spec.** Header values, tokens, passwords and API keys are never copied.

Auth types that OpenAPI can't describe, such as AWS Signature, are skipped with a warning. OAuth 2.0 without its token or authorization URL is written as Bearer, because OpenAPI requires those URLs.

## Limitations

- Folder names become part of the path: `/users` inside a folder called `Admin` becomes `/Admin/users`.
- Postman `:id` path variables are not turned into OpenAPI `{id}` parameters.
- Saved responses use the first sample schema per status and media type. Non-JSON bodies are treated as plain text. Review example values before sharing a spec.

Review the generated spec before publishing it.

## Development

```bash
git clone https://github.com/Pulkit-Py/postman2openapi.git
cd postman2openapi
python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -e ".[dev]"
pytest
```

Issues and pull requests are welcome.

## License

[MIT](LICENSE) © [Pulkit Saini](https://github.com/Pulkit-Py)
