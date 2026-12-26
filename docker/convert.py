"""Command line used by the Docker image: converts one Postman collection."""
import argparse
import json
import sys

import yaml
from postman2openapi import PostmanToOpenAPIConverter, __version__


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="postman2openapi",
        description="Convert a Postman collection to an OpenAPI 3.0 spec.",
    )
    parser.add_argument("collection", help="exported collection (JSON), or - to read standard input")
    parser.add_argument("-o", "--output", help="file to write (default: print the spec)")
    parser.add_argument("-f", "--format", choices=["yaml", "json"], help="default: json for a .json output file, otherwise yaml")
    parser.add_argument("--version", action="version", version=__version__)
    args = parser.parse_args()

    try:
        if args.collection == "-":
            collection = json.loads(sys.stdin.buffer.read().decode("utf-8-sig"))
        else:
            with open(args.collection, encoding="utf-8-sig") as file:
                collection = json.load(file)
    except OSError as error:
        parser.error(f"cannot read {args.collection}: {error.strerror}")
    except ValueError as error:
        parser.error(f"{args.collection} is not valid JSON: {error}")
    if not isinstance(collection, dict) or "item" not in collection:
        parser.error(f"{args.collection} is not a Postman collection (it has no \"item\" list)")

    spec = PostmanToOpenAPIConverter().parse_postman_collection(collection)
    style = args.format or ("json" if (args.output or "").lower().endswith(".json") else "yaml")
    if style == "json":
        text = json.dumps(spec, indent=2, ensure_ascii=False) + "\n"
    else:
        text = yaml.dump(spec, sort_keys=False, allow_unicode=True)

    if not args.output:
        sys.stdout.buffer.write(text.encode("utf-8"))
        return 0
    try:
        with open(args.output, "w", encoding="utf-8") as file:
            file.write(text)
    except OSError as error:
        parser.error(f"cannot write {args.output}: {error.strerror}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
