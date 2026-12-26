import json

import pytest
from postman2openapi import PostmanToOpenAPIConverter


def req(name="r", path="r", **request):
    return {"name": name, "request": {"method": "GET", "url": {"path": [path]}, **request}}


def convert(*items, **collection):
    return PostmanToOpenAPIConverter().parse_postman_collection(
        {"info": {"name": "T"}, "item": list(items), **collection}
    )


def auth(kind, **settings):
    return {"type": kind, kind: [{"key": k, "value": v} for k, v in settings.items()]}


def test_headers_become_parameters_without_values():
    spec = convert(req(header=[
        {"key": "X-Request-Id", "value": "secret-value", "description": "Trace id"},
        {"key": "x-request-id", "value": "again"},
        {"key": "X-Off", "value": "1", "disabled": True},
        {"key": "Content-Type", "value": "application/json"},
        {"key": "Accept", "value": "*/*"},
    ]))
    params = spec["paths"]["/r"]["get"]["parameters"]
    assert [(p["name"], p["in"], p["description"]) for p in params] == [("X-Request-Id", "header", "Trace id")]
    assert "secret-value" not in json.dumps(spec)


def test_query_and_headers_are_both_kept():
    spec = convert(req(url={"path": ["r"], "query": [{"key": "page"}]}, header=[{"key": "X-A", "value": "1"}]))
    assert [p["in"] for p in spec["paths"]["/r"]["get"]["parameters"]] == ["query", "header"]


@pytest.mark.parametrize("block,expected", [
    (auth("basic", username="u", password="hunter2"), {"type": "http", "scheme": "basic"}),
    (auth("bearer", token="hunter2"), {"type": "http", "scheme": "bearer"}),
    (auth("jwt", secret="hunter2"), {"type": "http", "scheme": "bearer", "bearerFormat": "JWT"}),
    (auth("digest", password="hunter2"), {"type": "http", "scheme": "digest"}),
    (auth("apikey", key="X-Key", value="hunter2"), {"type": "apiKey", "name": "X-Key", "in": "header"}),
    ({"type": "apikey", "apikey": {"key": "k", "value": "hunter2", "in": "query"}},
     {"type": "apiKey", "name": "k", "in": "query"}),
])
def test_auth_schemes(block, expected):
    spec = convert(req(auth=block))
    (requirement,) = spec["paths"]["/r"]["get"]["security"]
    (name,) = requirement
    assert spec["components"]["securitySchemes"] == {name: expected}
    assert "hunter2" not in json.dumps(spec)


def test_oauth2_flow_and_scopes():
    spec = convert(req(auth=auth(
        "oauth2", grant_type="client_credentials", accessTokenUrl="https://a.test/token",
        scope="read write", clientSecret="hunter2")))
    assert spec["paths"]["/r"]["get"]["security"] == [{"oauth2": ["read", "write"]}]
    assert spec["components"]["securitySchemes"]["oauth2"]["flows"] == {
        "clientCredentials": {"tokenUrl": "https://a.test/token", "scopes": {"read": "", "write": ""}}}
    assert "hunter2" not in json.dumps(spec)


def test_oauth2_without_urls_falls_back_to_bearer():
    spec = convert(req(auth=auth("oauth2", scope="read")))
    assert spec["components"]["securitySchemes"]["oauth2"] == {"type": "http", "scheme": "bearer"}
    assert spec["paths"]["/r"]["get"]["security"] == [{"oauth2": []}]


def test_inheritance_and_no_auth():
    spec = convert(
        req(path="inherits"),
        req(path="public", auth={"type": "noauth"}),
        {"name": "F", "auth": auth("basic"), "item": [
            req(path="folder"),
            {"name": "G", "item": [req(path="nested")]},
            req(path="same-as-collection", auth=auth("bearer")),
        ]},
        auth=auth("bearer"),
    )
    get = {path.split("/")[-1]: item["get"] for path, item in spec["paths"].items()}
    assert spec["security"] == [{"bearerAuth": []}]
    assert spec["paths"]["/folder"]["get"]["tags"] == ["F"]
    assert spec["paths"]["/nested"]["get"]["tags"] == ["F", "G"]
    assert "tags" not in get["inherits"]
    assert "security" not in get["inherits"]
    assert get["public"]["security"] == []
    assert get["folder"]["security"] == get["nested"]["security"] == [{"basicAuth": []}]
    assert "security" not in get["same-as-collection"]


def test_different_api_keys_get_different_names():
    spec = convert(req(path="a", auth=auth("apikey", key="X-A")), req(path="b", auth=auth("apikey", key="X-B")),
                   req(path="c", auth=auth("apikey", key="X-A")))
    assert spec["paths"]["/b"]["get"]["security"] == [{"apiKeyAuth2": []}]
    assert spec["paths"]["/c"]["get"]["security"] == [{"apiKeyAuth": []}]


def test_handwritten_authorization_header():
    spec = convert(req(header=[{"key": "Authorization", "value": "Bearer hunter2"}]))
    operation = spec["paths"]["/r"]["get"]
    assert operation["security"] == [{"bearerAuth": []}]
    assert "parameters" not in operation
    assert "hunter2" not in json.dumps(spec)


def test_unsupported_auth_warns():
    with pytest.warns(UserWarning, match="awsv4"):
        spec = convert(req(auth=auth("awsv4")))
    assert "security" not in spec["paths"]["/r"]["get"]


def test_text_url_containing_query_does_not_crash():
    assert convert(req(url="/query"))["paths"]["/query"]
