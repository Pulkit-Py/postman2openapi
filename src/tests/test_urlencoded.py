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
