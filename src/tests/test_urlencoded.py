from postman2openapi import PostmanToOpenAPIConverter


def test_urlencoded_body_skips_disabled_fields():
    body = {"mode": "urlencoded", "urlencoded": [
        {"key": "title", "description": "Display title"}, {"key": "notes"},
        {"key": "draft", "disabled": True},
    ]}
    request = {"method": "POST", "url": {"path": ["posts"]}, "body": body}
    spec = PostmanToOpenAPIConverter().parse_postman_collection({"item": [{"request": request}]})
    content = spec["paths"]["/posts"]["post"]["requestBody"]["content"]
    schema = content["application/x-www-form-urlencoded"]["schema"]
    assert schema["type"] == "object"
    assert set(schema["properties"]) == {"title", "notes"}
    assert schema["properties"]["title"]["description"] == "Display title"


def test_null_fields():
    body = {"mode": "urlencoded", "urlencoded": None}
    content = PostmanToOpenAPIConverter()._process_request_body(body)["content"]
    assert content["application/x-www-form-urlencoded"]["schema"]["properties"] == {}


def test_object_descriptions_in_both_form_modes():
    fields = [{"key": "title", "description": {"content": "Display title"}}]
    for mode in ("urlencoded", "formdata"):
        body = {"mode": mode, mode: fields}
        content = PostmanToOpenAPIConverter()._process_request_body(body)["content"]
        schema = next(iter(content.values()))["schema"]
        assert schema["properties"]["title"]["description"] == "Display title"
