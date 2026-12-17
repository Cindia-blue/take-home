#!/bin/sh
set -eu
cd "$(dirname "$0")"
mkdir -p ../.work
CGO_ENABLED=0 GOOS=linux GOARCH=arm64 go build -trimpath -o ../.work/runtime-observer .
