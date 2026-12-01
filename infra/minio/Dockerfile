# MinIO image built from the official release binary.
# Docker Hub / mirrors do not expose the minio/minio manifest in this
# environment, so the pinned binary is fetched from the official Chinese
# mirror and baked into a locally available base image.
FROM redis:7-alpine

COPY minio /usr/local/bin/minio
RUN chmod +x /usr/local/bin/minio && mkdir -p /data

EXPOSE 9000 9001
VOLUME ["/data"]

ENTRYPOINT ["/usr/local/bin/minio"]
CMD ["server", "/data", "--console-address", ":9001"]
