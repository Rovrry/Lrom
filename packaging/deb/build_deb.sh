#!/usr/bin/env bash
# 标准 Debian (.deb) 打包构建脚本
#
# 用法:
#   ./packaging/deb/build_deb.sh
#   ./packaging/deb/build_deb.sh --skip-frontend
#
# 产物: dist/lrom_<version>_all.deb

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
PKG_DIR="$ROOT_DIR/packaging/deb"
SKIP_FRONTEND=0

for arg in "$@"; do
  case "$arg" in
    --skip-frontend) SKIP_FRONTEND=1 ;;
    *) echo "未知参数: $arg" >&2; exit 2 ;;
  esac
done

VERSION="$(python3 -c "import re; print(re.search(r'__version__\s*=\s*\"([^\"]+)\"', open('$ROOT_DIR/src/lrom/__init__.py', encoding='utf-8').read()).group(1))")"
echo "==> 构建 Lrom v${VERSION} (.deb)"

# 1) 构建前端静态资源到 src/lrom/desktop/static/
if [ "$SKIP_FRONTEND" -eq 0 ]; then
  echo "==> 编译前端 (frontend -> src/lrom/desktop/static)"
  if command -v pnpm >/dev/null 2>&1; then
    (cd "$ROOT_DIR/frontend" && pnpm install --frozen-lockfile 2>/dev/null || pnpm install)
    (cd "$ROOT_DIR/frontend" && pnpm build)
  elif command -v npm >/dev/null 2>&1; then
    (cd "$ROOT_DIR/frontend" && npm install && npm run build)
  else
    echo "错误: 需要 pnpm 或 npm 以构建前端资源" >&2
    exit 1
  fi
fi

if [ ! -f "$ROOT_DIR/src/lrom/desktop/static/index.html" ]; then
  echo "错误: 缺少前端构建产物 src/lrom/desktop/static/index.html" >&2
  exit 1
fi

# 2) 组装标准 FHS 打包根目录
STAGE="$ROOT_DIR/build/deb/lrom_${VERSION}_all"
OUT_DIR="$ROOT_DIR/dist"
rm -rf "$STAGE"
mkdir -p \
  "$STAGE/DEBIAN" \
  "$STAGE/usr/lib/lrom" \
  "$STAGE/usr/bin" \
  "$STAGE/usr/share/applications" \
  "$STAGE/usr/share/icons/hicolor/scalable/apps" \
  "$STAGE/usr/share/doc/lrom" \
  "$OUT_DIR"

# 复制 Python 源码与静态前端（排除缓存）
cp -a "$ROOT_DIR/src/lrom" "$STAGE/usr/lib/lrom/"
find "$STAGE/usr/lib/lrom" -type d -name "__pycache__" -exec rm -rf {} +
find "$STAGE/usr/lib/lrom" -type f -name "*.py[co]" -delete

# CLI / TUI 启动器 (/usr/bin/lrom)
cat > "$STAGE/usr/bin/lrom" <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
export PYTHONPATH="/usr/lib/lrom${PYTHONPATH:+:$PYTHONPATH}"
exec python3 -m lrom "$@"
EOF
chmod 0755 "$STAGE/usr/bin/lrom"

# 桌面端启动器 (/usr/bin/lrom-desktop)
cat > "$STAGE/usr/bin/lrom-desktop" <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
export PYTHONPATH="/usr/lib/lrom${PYTHONPATH:+:$PYTHONPATH}"
exec python3 -m lrom.desktop "$@"
EOF
chmod 0755 "$STAGE/usr/bin/lrom-desktop"

# 桌面快捷方式与矢量图标
install -m 0644 "$PKG_DIR/lrom.desktop" "$STAGE/usr/share/applications/lrom.desktop"
install -m 0644 "$PKG_DIR/lrom.svg" "$STAGE/usr/share/icons/hicolor/scalable/apps/lrom.svg"
install -m 0644 "$ROOT_DIR/LICENSE" "$STAGE/usr/share/doc/lrom/copyright"
install -m 0644 "$ROOT_DIR/README.md" "$STAGE/usr/share/doc/lrom/README.md"

# postinst：刷新桌面数据库与图标缓存（容错）
cat > "$STAGE/DEBIAN/postinst" <<'EOF'
#!/bin/sh
set -e
if command -v update-desktop-database >/dev/null 2>&1; then
  update-desktop-database -q /usr/share/applications || true
fi
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
  gtk-update-icon-cache -q -t -f /usr/share/icons/hicolor || true
fi
exit 0
EOF
chmod 0755 "$STAGE/DEBIAN/postinst"

# 3) 生成 DEBIAN/control
INSTALLED_SIZE="$(du -sk "$STAGE/usr" | awk '{print $1}')"
sed \
  -e "s/@VERSION@/${VERSION}/g" \
  -e "s/@INSTALLED_SIZE@/${INSTALLED_SIZE}/g" \
  "$PKG_DIR/control.in" > "$STAGE/DEBIAN/control"

# 4) 生成 .deb
OUT_DEB="$OUT_DIR/lrom_${VERSION}_all.deb"
dpkg-deb --root-owner-group --build "$STAGE" "$OUT_DEB"

echo
echo "==> 构建完成: $OUT_DEB"
ls -lh "$OUT_DEB"
sha256sum "$OUT_DEB"
echo
dpkg-deb --info "$OUT_DEB"
