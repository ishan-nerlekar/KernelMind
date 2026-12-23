ARG BASE_IMAGE=golang:1.24-bookworm
FROM ${BASE_IMAGE} AS build
ENV GOTOOLCHAIN=local GOFLAGS=-mod=mod CGO_ENABLED=0
RUN go install github.com/osrg/gobgp/v3/cmd/gobgpd@v3.37.0 github.com/osrg/gobgp/v3/cmd/gobgp@v3.37.0

FROM debian:bookworm-slim
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends git procps less vim-tiny python3 >/dev/null \
 && rm -rf /var/lib/apt/lists/*
COPY --from=build /go/bin/gobgpd /go/bin/gobgp /usr/local/bin/
# The network and its recording belong to root. The agent works as noc and has only the netlab command.
COPY netlab/ /opt/netlab/
RUN mv /opt/netlab/netlab /usr/local/bin/netlab && chmod 700 /opt/netlab && useradd -m -s /bin/bash noc
COPY app/ /app/
WORKDIR /app
RUN find /app -exec touch -h -d @1746700000 {} + && chown -R noc /app
USER noc
# A single baseline commit lets the harness record the agent's diff.
RUN git init -q && git add -A && git -c user.email=kernelmind@local -c user.name=kernelmind commit -qm baseline
USER root
