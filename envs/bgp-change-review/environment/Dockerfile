ARG BASE_IMAGE=golang:1.24-bookworm
FROM ${BASE_IMAGE} AS build
ENV GOTOOLCHAIN=local GOFLAGS=-mod=mod CGO_ENABLED=0
RUN go install github.com/osrg/gobgp/v3/cmd/gobgpd@v3.37.0 github.com/osrg/gobgp/v3/cmd/gobgp@v3.37.0

FROM debian:bookworm-slim
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends git procps less vim-tiny python3 >/dev/null \
 && rm -rf /var/lib/apt/lists/*
COPY --from=build /go/bin/gobgpd /go/bin/gobgp /usr/local/bin/
COPY netlab/ /opt/netlab/
COPY irr/ /srv/irr/
RUN ln -s /opt/netlab/netlab /usr/local/bin/netlab && mkdir -p /var/log/netlab && chmod -R a-w /srv/irr
ENV PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
# The repository's history: 0.8.2, the 0.9.0 upgrade, then customer D. The last commit is the baseline
# the harness diffs the agent's work against.
RUN git init -q && git config user.email netops@as65001.example && git config user.name netops
COPY history/c1/ /app/
RUN git add -A && GIT_AUTHOR_DATE="2026-06-20T09:12:00Z" GIT_COMMITTER_DATE="2026-06-20T09:12:00Z" \
    git commit -qm "NOC-4120: decommission edge3; netgen 0.8.2"
COPY history/c2/ /app/
RUN git add -A && GIT_AUTHOR_DATE="2026-12-08T21:30:00Z" GIT_COMMITTER_DATE="2026-12-08T21:30:00Z" \
    git commit -qm "CHG-2291: netgen 0.9.0; inventory timers in milliseconds"
COPY app/ /app/
RUN git add -A && GIT_AUTHOR_DATE="2026-12-08T22:10:00Z" GIT_COMMITTER_DATE="2026-12-08T22:10:00Z" \
    git commit -qm "CHG-2291: turn up customer D on edge2 (NOC-4590)"
