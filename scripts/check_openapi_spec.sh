#!/usr/bin/env bash

set -ex
[[ -d ${VIRTUAL_ENV:-} ]] || unset VIRTUAL_ENV

pushd backend
  set -a
  source .test.env
  set +a
  poetry run python -m app.open_api_export ../docs/user-facing/static/openapi.json
popd

if [[ -n "${CI}" ]]; then
  if [[ -z "$(git status --porcelain docs/user-facing/static/openapi.json)" ]];
  then
    exit 0
  else
    echo "Git is dirty"
    git status --porcelain docs/user-facing/static/openapi.json
    git --no-pager diff
    exit 1
  fi
fi
