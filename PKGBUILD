pkgname=ai-usage-tray-git
pkgver=0.1.0
pkgrel=1
pkgdesc="System tray monitor for AI usage limits"
arch=('any')
url="https://github.com/RythenGlyth/AIUsageTray"
license=('WTFPL')
depends=(
  'python'
  'python-pyqt6'
  'python-keyring'
  'python-requests'
  'python-cryptography'
  'python-secretstorage'
)
makedepends=('git' 'python-build' 'python-installer' 'python-setuptools' 'python-wheel')
checkdepends=('python-pytest')
provides=('ai-usage-tray')
conflicts=('ai-usage-tray')
source=("$pkgname::git+$url.git#branch=main")
sha256sums=('SKIP')

build() {
  cd "$pkgname"
  python -m build --wheel --no-isolation
}

check() {
  cd "$pkgname"
  python -m pytest
}

package() {
  cd "$pkgname"

  python -m installer --destdir="$pkgdir" dist/*.whl

  install -Dm0644 packaging/systemd/ai-usage-tray.service \
    "$pkgdir/usr/lib/systemd/user/ai-usage-tray.service"
  sed -i 's|@LAUNCHER_PATH@|/usr/bin/ai-usage-tray|g' \
    "$pkgdir/usr/lib/systemd/user/ai-usage-tray.service"

  install -Dm0644 ai_usage_tray/assets/ai-usage-tray.png \
    "$pkgdir/usr/share/icons/hicolor/64x64/apps/ai-usage-tray.png"

  install -Dm0644 /dev/stdin \
    "$pkgdir/usr/share/applications/ai-usage-tray.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=AIUsageTray
Comment=System tray monitor for AI usage limits
Exec=ai-usage-tray
Icon=ai-usage-tray
Terminal=false
Categories=Utility;
StartupNotify=false
EOF
}
