
import json
import re
import warnings
from typing import Any, Dict, List, Optional

# OpenAPI 3.0 says header parameters with these names are ignored: they are
# described by the request body, the responses and the security schemes.
RESERVED_HEADERS = {"accept", "authorization", "content-type"}

# Postman grant type -> (OpenAPI flow, needs authorizationUrl, needs tokenUrl)
OAUTH2_FLOWS = {
    "authorization_code": ("authorizationCode", True, True),
    "authorization_code_with_pkce": ("authorizationCode", True, True),
    "implicit": ("implicit", True, False),
    "password_credentials": ("password", False, True),
    "client_credentials": ("clientCredentials", False, True),
}


class PostmanToOpenAPIConverter:
    def __init__(self):
        self.openapi_version = "3.0.0"
        self.converted_paths = {}
        self.schemas = {}
        self.security_schemes = {}
        
    def parse_postman_collection(self, collection_data: Dict[str, Any]) -> Dict[str, Any]:
        """Parse a Postman collection and convert it to OpenAPI format."""
        openapi_spec = {
            "openapi": self.openapi_version,
            "info": self._generate_info(collection_data),
            "paths": {},
            "components": {
                "schemas": {},
                "securitySchemes": {}
            }
        }
        
        # Collection-level auth applies to every request that doesn't override it
        security = self._process_auth(collection_data.get("auth"))
        if security:
            openapi_spec["security"] = security

        # Process items in the collection
        if "item" in collection_data:
            self._process_items(collection_data["item"], default_security=security)
            openapi_spec["paths"] = self.converted_paths

        openapi_spec["components"]["securitySchemes"] = self.security_schemes
            
        return openapi_spec
    
    def _generate_info(self, collection_data: Dict[str, Any]) -> Dict[str, Any]:
        """Generate the OpenAPI info section from Postman collection data."""
        info = {
            "title": collection_data.get("info", {}).get("name", "Converted API"),
            "description": collection_data.get("info", {}).get("description", ""),
            "version": collection_data.get("info", {}).get("version", "1.0.0")
        }
        return info
    
    def _process_items(
        self,
        items: List[Dict[str, Any]],
        folders: tuple = (),
        folder_security: Optional[List[Dict[str, Any]]] = None,
        default_security: Optional[List[Dict[str, Any]]] = None,
    ) -> None:
        """Process Postman collection items recursively.

        folder_security is the auth set on the nearest folder that has one;
        default_security is the collection's. None means "not set".
        """
        for item in items:
            if "item" in item:  # This is a folder
                tags = folders + (item["name"],)
                security = self._process_auth(item.get("auth"))
                if security is None:
                    security = folder_security
                self._process_items(item["item"], tags, security, default_security)
            else:  # This is a request
                self._process_request(item, folders, folder_security, default_security)
    
    def _process_request(
        self,
        request_item: Dict[str, Any],
        folders: tuple,
        folder_security: Optional[List[Dict[str, Any]]] = None,
        default_security: Optional[List[Dict[str, Any]]] = None,
    ) -> None:
        """Process a single request item and convert it to OpenAPI path format."""
        if "request" not in request_item:
            return
            
        request = request_item["request"]
        method = request.get("method", "GET").lower()
        
        # Extract URL and path parameters
        url_data = request.get("url", {})
        path = self._process_url(url_data)
        
        variables = (url_data.get("variable") or []) if isinstance(url_data, dict) else []
        descriptions = {v.get("key"): self._description(v) for v in variables if isinstance(v, dict)}
        path = re.sub(r"(?<=/):([\w.-]+)(?=/|$)", r"{\1}", path)

        # Create path item
        if path not in self.converted_paths:
            self.converted_paths[path] = {}
            
        # Create operation object
        operation = {
            "summary": request_item.get("name", ""),
            "description": request.get("description", ""),
            "responses": self._saved_responses(request_item.get("response") or []),
        }
        
        if folders:
            operation["tags"] = list(dict.fromkeys(folders))

        # Process query and header parameters
        headers = self._active_headers(request.get("header"))
        parameters = self._process_query_params(url_data) + self._process_headers(headers)
        for name in dict.fromkeys(re.findall(r"(?<!{){([^{}]+)}(?!})", path)):
            param = {"name": name, "in": "path", "required": True, "schema": {"type": "string"}}
            if descriptions.get(name):
                param["description"] = descriptions[name]
            parameters.append(param)
        if parameters:
            operation["parameters"] = parameters

        # Request auth wins over folder auth, which wins over collection auth
        security = self._process_auth(request.get("auth"))
        if security is None:
            security = folder_security
        if security is None and default_security is None:
            security = self._security_from_headers(headers)
        if security is not None and security != (default_security or []):
            operation["security"] = security
            
        # Process request body
        if "body" in request:
            operation["requestBody"] = self._process_request_body(request["body"])
            
        self.converted_paths[path][method] = operation
    
    def _process_url(self, url_data: Dict[str, Any]) -> str:
        """Process URL data and return OpenAPI path."""
        if isinstance(url_data, str):
            return url_data
            
        path_segments = []
            
        if "path" in url_data:
            for segment in url_data["path"]:
                if isinstance(segment, dict) and "value" in segment:
                    path_segments.append(f"{{{segment['value']}}}")
                else:
                    path_segments.append(str(segment))
                    
        return "/" + "/".join(filter(None, path_segments))
    
    def _process_query_params(self, url_data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Process query parameters from URL data."""
        parameters = []
        if isinstance(url_data, dict) and url_data.get("query"):
            for query in url_data["query"]:
                param = {
                    "name": query.get("key", ""),
                    "in": "query",
                    "description": query.get("description", ""),
                    "required": query.get("required", False),
                    "schema": {
                        "type": "string"
                    }
                }
                parameters.append(param)
        return parameters
    
    def _active_headers(self, headers: Any) -> List[Dict[str, Any]]:
        """Return the enabled headers of a request that have a name."""
        if not isinstance(headers, list):
            return []
        return [
            h for h in headers
            if isinstance(h, dict) and h.get("key") and not h.get("disabled")
        ]

    def _process_headers(self, headers: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Convert request headers to header parameters.

        Header values are left out on purpose: they often hold real secrets.
        """
        parameters = []
        seen = set()
        for header in headers:
            name = header["key"]
            if name.lower() in RESERVED_HEADERS or name.lower() in seen:
                continue
            seen.add(name.lower())
            parameters.append({
                "name": name,
                "in": "header",
                "description": self._description(header),
                "required": False,
                "schema": {"type": "string"},
            })
        return parameters

    @staticmethod
    def _description(item: Dict[str, Any]) -> str:
        """Postman descriptions are either text or {"content": text}."""
        description = item.get("description") or ""
        if isinstance(description, dict):
            description = description.get("content") or ""
        return description

    def _process_auth(self, auth: Any) -> Optional[List[Dict[str, Any]]]:
        """Convert a Postman auth block to an OpenAPI security requirement.

        Returns None when auth is not set (inherit), and [] for "No Auth".
        Tokens, passwords and keys are never copied into the spec.
        """
        if not isinstance(auth, dict) or not auth.get("type"):
            return None
        kind = auth["type"]
        if kind == "noauth":
            return []

        settings = self._auth_settings(auth.get(kind))
        scopes: List[str] = []
        if kind == "basic":
            name, scheme = "basicAuth", {"type": "http", "scheme": "basic"}
        elif kind == "bearer":
            name, scheme = "bearerAuth", {"type": "http", "scheme": "bearer"}
        elif kind == "jwt":
            name, scheme = "jwtAuth", {"type": "http", "scheme": "bearer", "bearerFormat": "JWT"}
        elif kind == "digest":
            name, scheme = "digestAuth", {"type": "http", "scheme": "digest"}
        elif kind == "apikey":
            name = "apiKeyAuth"
            scheme = {
                "type": "apiKey",
                "name": settings.get("key") or "X-API-Key",
                "in": "query" if settings.get("in") == "query" else "header",
            }
        elif kind == "oauth2":
            name = "oauth2"
            scopes = str(settings.get("scope") or "").split()
            scheme = self._oauth2_scheme(settings, scopes)
            if scheme["type"] != "oauth2":
                scopes = []  # only OAuth2 requirements may list scopes in OpenAPI 3.0
        else:
            warnings.warn(f"Postman auth type '{kind}' has no OpenAPI equivalent and was skipped.")
            return None
        return [{self._register_scheme(name, scheme): scopes}]

    @staticmethod
    def _auth_settings(settings: Any) -> Dict[str, Any]:
        """Read auth settings from collection v2.1 (list) or v2.0 (object)."""
        if isinstance(settings, dict):
            return settings
        if isinstance(settings, list):
            return {s["key"]: s.get("value") for s in settings if isinstance(s, dict) and "key" in s}
        return {}

    @staticmethod
    def _oauth2_scheme(settings: Dict[str, Any], scopes: List[str]) -> Dict[str, Any]:
        """Build an OAuth2 scheme, or a bearer scheme if its URLs are missing."""
        grant = settings.get("grant_type") or "authorization_code"
        flow_name, needs_auth_url, needs_token_url = OAUTH2_FLOWS.get(grant, (None, False, False))
        auth_url, token_url = settings.get("authUrl"), settings.get("accessTokenUrl")
        if not flow_name or (needs_auth_url and not auth_url) or (needs_token_url and not token_url):
            # OpenAPI requires these URLs. OAuth2 tokens are sent as bearer tokens.
            return {"type": "http", "scheme": "bearer"}
        flow: Dict[str, Any] = {}
        if needs_auth_url:
            flow["authorizationUrl"] = auth_url
        if needs_token_url:
            flow["tokenUrl"] = token_url
        flow["scopes"] = {scope: "" for scope in scopes}
        return {"type": "oauth2", "flows": {flow_name: flow}}

    def _security_from_headers(self, headers: List[Dict[str, Any]]) -> Optional[List[Dict[str, Any]]]:
        """Recognise auth that was typed in by hand as an Authorization header."""
        for header in headers:
            if header["key"].lower() == "authorization":
                words = str(header.get("value") or "").split()
                if words and words[0].lower() in ("bearer", "basic"):
                    return self._process_auth({"type": words[0].lower()})
        return None

    def _register_scheme(self, name: str, scheme: Dict[str, Any]) -> str:
        """Store a security scheme and return its name, reusing identical ones."""
        candidate, n = name, 2
        while self.security_schemes.get(candidate, scheme) != scheme:
            candidate, n = f"{name}{n}", n + 1
        self.security_schemes[candidate] = scheme
        return candidate

    def _process_request_body(self, body_data: Dict[str, Any]) -> Dict[str, Any]:
        """Process request body data."""
        request_body = {
            "required": True,
            "content": {}
        }
        
        mode = body_data.get("mode", "raw")
        if mode == "raw":
            content_type = "application/json"
            try:
                # Try to parse as JSON to generate schema
                json_data = json.loads(body_data.get("raw", "{}"))
                schema = self._generate_schema(json_data)
                request_body["content"][content_type] = {
                    "schema": schema
                }
            except json.JSONDecodeError:
                # Fallback for non-JSON raw body
                request_body["content"]["text/plain"] = {
                    "schema": {
                        "type": "string"
                    }
                }
        elif mode == "urlencoded":
            fields = [field for field in (body_data.get("urlencoded") or [])
                      if field.get("key") and not field.get("disabled")]
            request_body["content"]["application/x-www-form-urlencoded"] = {
                "schema": self._process_form_data(fields)
            }
        elif mode == "formdata":
            request_body["content"]["multipart/form-data"] = {
                "schema": self._process_form_data(body_data.get("formdata", []))
            }
            
        return request_body
    
    def _generate_schema(self, data: Any) -> Dict[str, Any]:
        """Generate JSON Schema from sample data."""
        if isinstance(data, dict):
            properties = {}
            for key, value in data.items():
                properties[key] = self._generate_schema(value)
            return {
                "type": "object",
                "properties": properties
            }
        elif isinstance(data, list):
            if data:
                return {
                    "type": "array",
                    "items": self._generate_schema(data[0])
                }
            return {
                "type": "array",
                "items": {}
            }
        elif isinstance(data, bool):
            return {"type": "boolean"}
        elif isinstance(data, int):
            return {"type": "integer"}
        elif isinstance(data, float):
            return {"type": "number"}
        elif isinstance(data, str):
            return {"type": "string"}
        elif data is None:
            return {"nullable": True}
        return {}
    
    def _process_form_data(self, formdata: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Process form data parameters."""
        properties = {}
        for item in formdata:
            properties[item.get("key", "")] = {
                "type": "string",
                "description": self._description(item)
            }
        return {
            "type": "object",
            "properties": properties
        }
    
    def _saved_responses(self, examples: List[Dict[str, Any]]) -> Dict[str, Any]:
        responses = {}
        for example in examples:
            code = str(example.get("code", ""))
            if len(code) != 3 or not code.isdecimal() or not 100 <= int(code) <= 599:
                continue
            name = example.get("name") or example.get("status") or f"Response {code}"
            response = responses.setdefault(code, {"description": name})
            body = example.get("body")
            if not isinstance(body, str) or not body:
                continue
            try:
                value = json.loads(body)
                media = "application/json"
            except ValueError:
                value = body
                media = "text/plain"
            content = response.setdefault("content", {})
            if media not in content:
                content[media] = {"schema": self._generate_schema(value)}
        return responses or self._generate_default_response()

    def _generate_default_response(self) -> Dict[str, Any]:
        """Generate a default response object."""
        return {
            "200": {
                "description": "Successful response",
                "content": {
                    "application/json": {
                        "schema": {
                            "type": "object"
                        }
                    }
                }
            }
        }