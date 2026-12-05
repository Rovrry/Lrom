#!/usr/bin/env bash
# 一键构建 Lrom 双形态发布产物：
#   1. dist/lrom_<version>_all.deb      （Debian / Ubuntu 现代桌面版 + CLI）
#   2. dist/lrom-cli-<version>.tar.gz   （免安装零依赖终端 CLI 版）
#   3. dist/SHA256SUMS.txt              （SHA-256 校验清单）

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

"$ROOT_DIR/packaging/deb/build_deb.sh" "$@"
echo
"$ROOT_DIR/packaging/cli/build_cli_tarball.sh"
echo

VERSION="$(python3 -c "import re; print(re.search(r'__version__\s*=\s*\"([^\"]+)\"', open('$ROOT_DIR/src/lrom/__init__.py', encoding='utf-8').read()).group(1))")"
(
  cd "$ROOT_DIR/dist"
  sha256sum "lrom_${VERSION}_all.deb" "lrom-cli-${VERSION}.tar.gz" > SHA256SUMS.txt
)

echo "==> 双形态发布产物与校验和已就绪 (dist/):"
cat "$ROOT_DIR/dist/SHA256SUMS.txt"
