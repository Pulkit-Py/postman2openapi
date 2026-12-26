from postman2openapi import PostmanToOpenAPIConverter


def responses(examples):
    item = {"request": {"url": {"path": ["profile"]}}, "response": examples}
    spec = PostmanToOpenAPIConverter().parse_postman_collection({"item": [item]})
    return spec["paths"]["/profile"]["get"]["responses"]


def test_saved_responses():
    result = responses([
        {"code": 200, "name": "Found", "body": '{"name":"Sam"}'},
        {"code": 200, "name": "Another", "body": '{"name":"Jo"}'},
        {"code": 404, "name": "Missing", "body": "No profile"},
        {"code": 204, "name": "Empty", "body": ""},
    ])
    assert result["200"]["description"] == "Found"
    data = result["200"]["content"]["application/json"]
    assert data["schema"]["properties"]["name"]["type"] == "string"
    assert "examples" not in data
    text = result["404"]["content"]["text/plain"]
    assert text == {"schema": {"type": "string"}}
    assert result["204"] == {"description": "Empty"}


def test_response_values_stay_out_of_spec():
    import json

    item = {"request": {"url": {"path": ["login"]}}, "response": [
        {"code": 200, "body": '{"access_token":"PRIVATE_SAMPLE"}'},
        {"code": 403, "body": "PRIVATE_SAMPLE"},
    ]}
    spec = PostmanToOpenAPIConverter().parse_postman_collection({"item": [item]})
    assert "PRIVATE_SAMPLE" not in json.dumps(spec)


def test_nullable_response_field():
    result = responses([{"code": 200, "body": '{"nick":null}'}])
    schema = result["200"]["content"]["application/json"]["schema"]
    assert schema["properties"]["nick"] == {"nullable": True}


def test_default_when_no_usable_examples():
    assert responses([]) == responses([{"name": "No status"}])
    assert responses([])["200"]["description"] == "Successful response"
