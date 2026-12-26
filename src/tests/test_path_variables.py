from postman2openapi import PostmanToOpenAPIConverter


def test_two_path_variables_with_description_and_query():
    url = {"path": ["teams", ":team", "users", ":id"],
           "variable": [{"key": "id", "description": {"content": "User ID"}}],
           "query": [{"key": "sort", "value": "age"}]}
    spec = PostmanToOpenAPIConverter().parse_postman_collection({"item": [{"request": {"url": url}}]})
    params = spec["paths"]["/teams/{team}/users/{id}"]["get"]["parameters"]
    assert [p["name"] for p in params if p["in"] == "query"] == ["sort"]
    fields = [p for p in params if p["in"] == "path"]
    assert [p["name"] for p in fields] == ["team", "id"]
    assert all(p["required"] for p in fields)
    assert fields[1]["description"] == "User ID"
