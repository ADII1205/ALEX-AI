FROM python:3.12-slim-bookworm AS download
ARG TARGETARCH
# Official v0.2.9 Linux archives, without stealth or WebGL.
RUN set -eu; \
    case "$TARGETARCH" in \
      amd64) arch=x86_64; digest=c96b3997f6a9993b113d3f680d4c0799583dace51bc6329803b34d9ec9c71b25 ;; \
      arm64) arch=aarch64; digest=ef709abd0ebe8f1c777c8bf6b143420a9469a4982e3426f3eb626adcf029a527 ;; \
      *) echo 'Expected amd64 or arm64' >&2; exit 1 ;; \
    esac; \
    python -c 'import sys, urllib.request; urllib.request.urlretrieve(sys.argv[1], "browser.tgz")' \
      "https://github.com/h4ckf0r0day/obscura/releases/download/v0.2.9/obscura-${arch}-linux.tar.gz"; \
    echo "$digest  browser.tgz" | sha256sum --check -; \
    tar -xzf browser.tgz obscura obscura-worker

FROM python:3.12-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends libstdc++6 ca-certificates \
    && rm -rf /var/lib/apt/lists/*
COPY --from=download /obscura /obscura-worker /usr/local/bin/
COPY reader.py /app/reader.py
USER 10002:10002
RUN obscura --version
CMD ["python", "-B", "/app/reader.py"]
