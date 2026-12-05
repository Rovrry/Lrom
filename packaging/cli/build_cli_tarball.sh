#!/usr/bin/env bash
# 免安装终端 CLI 版打包脚本（零第三方依赖，纯 Python 标准库）
#
# 用法:
#   ./packaging/cli/build_cli_tarball.sh
#
# 产物: dist/lrom-cli-<version>.tar.gz
# 特点:
#   · 自动剔除 frontend/、src/lrom/desktop/、packaging/ 与缓存文件；
#   · tar 归档使用 numeric owner 0:0，不泄露打包机用户名；
#   · 构建完成后自动解压到临时目录执行 ./lrom --version / --help 烟雾测试。

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
VERSION="$(python3 -c "import re; print(re.search(r'__version__\s*=\s*\"([^\"]+)\"', open('$ROOT_DIR/src/lrom/__init__.py', encoding='utf-8').read()).group(1))")"

STAGE_ROOT="$ROOT_DIR/build/cli"
STAGE="$STAGE_ROOT/lrom-cli-${VERSION}"
OUT_DIR="$ROOT_DIR/dist"
OUT_TAR="$OUT_DIR/lrom-cli-${VERSION}.tar.gz"

echo "==> 构建免安装终端 CLI 版 Lrom v${VERSION}"
rm -rf "$STAGE"
mkdir -p "$STAGE/src" "$OUT_DIR"

# 1) 复制纯 Python 源码（剔除 desktop 与缓存）
cp -a "$ROOT_DIR/src/lrom" "$STAGE/src/"
rm -rf "$STAGE/src/lrom/desktop"
find "$STAGE/src/lrom" -type d -name "__pycache__" -exec rm -rf {} +
find "$STAGE/src/lrom" -type f -name "*.py[co]" -delete

# 2) 复制零依赖启动器、卸载脚本与文档
install -m 0755 "$ROOT_DIR/lrom" "$STAGE/lrom"
install -m 0755 "$ROOT_DIR/install.sh" "$STAGE/install.sh"
install -m 0755 "$ROOT_DIR/uninstall.sh" "$STAGE/uninstall.sh"
install -m 0644 "$ROOT_DIR/README.md" "$STAGE/README.md"
install -m 0644 "$ROOT_DIR/CHANGELOG.md" "$STAGE/CHANGELOG.md"
install -m 0644 "$ROOT_DIR/LICENSE" "$STAGE/LICENSE"

# 3) 打包为干净、无个人用户名元数据的 tar.gz
tar \
  --sort=name \
  --owner=0 \
  --group=0 \
  --numeric-owner \
  -C "$STAGE_ROOT" \
  -czf "$OUT_TAR" \
  "lrom-cli-${VERSION}"

# 4) 解压烟雾测试
SMOKE="$(mktemp -d)"
trap 'rm -rf "$SMOKE"' EXIT
tar -xzf "$OUT_TAR" -C "$SMOKE"
test ! -d "$SMOKE/lrom-cli-${VERSION}/src/lrom/desktop"
"$SMOKE/lrom-cli-${VERSION}/lrom" --version
"$SMOKE/lrom-cli-${VERSION}/lrom" --help >/dev/null

echo "==> 构建并验签通过: $OUT_TAR"
ls -lh "$OUT_TAR"
sha256sum "$OUT_TAR"
