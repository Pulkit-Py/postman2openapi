FROM python:3.13-alpine

LABEL org.opencontainers.image.source="https://github.com/Pulkit-Py/postman2openapi" \
      org.opencontainers.image.description="Convert Postman collections to OpenAPI 3.0 specs" \
      org.opencontainers.image.licenses="MIT"

COPY . /src
RUN pip install --no-cache-dir --root-user-action=ignore /src \
    && install -m 644 /src/docker/convert.py /usr/local/lib/convert.py \
    && rm -rf /src

USER nobody
WORKDIR /data
ENTRYPOINT ["python", "/usr/local/lib/convert.py"]
