#!/usr/bin/env bash
# 설치 목록과 플러그인 형식을 점검한다. 둘 다 통과하면 VALID를 출력한다.
set -e
cd "$(dirname "$0")/.."
claude plugin validate .
claude plugin validate plugins/agent-builder
echo VALID
