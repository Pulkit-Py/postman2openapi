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
    assert [e["value"]["name"] for e in data["examples"].values()] == ["Sam", "Jo"]
    text = result["404"]["content"]["text/plain"]
    assert text["examples"]["example3"]["value"] == "No profile"
    assert result["204"] == {"description": "Empty"}


def test_default_when_no_usable_examples():
    assert responses([]) == responses([{"name": "No status"}])
    assert responses([])["200"]["description"] == "Successful response"
