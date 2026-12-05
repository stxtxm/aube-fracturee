#!/usr/bin/env bash
# Construit le paquet RPM d'Aube Fracturée.
# À lancer dans un conteneur Fedora (voir docs/FEDORA.md), depuis n'importe où :
#   docker run --rm -v "$PWD:/work" -w /work fedora:44 bash packaging/rpm/build-rpm.sh
set -euo pipefail
cd "$(dirname "$0")/../.."
ROOT="$(pwd -P)"

if [ "$(id -u)" -ne 0 ]; then
  echo "Ce script doit tourner en root dans un conteneur Fedora (rpmbuild + dnf)." >&2
  exit 1
fi

if ! command -v rpmbuild >/dev/null 2>&1; then
  echo "Installation des outils RPM…"
  dnf install -y --setopt=install_weak_deps=False \
    rpm-build redhat-rpm-config rpmlint desktop-file-utils appstream \
    python3 tar gzip >/tmp/aube-rpm-deps.log 2>&1 || {
      tail -50 /tmp/aube-rpm-deps.log >&2
      exit 1
    }
fi

EXPORT="build/linux/aube-fracturee.x86_64"
if [ ! -s "$EXPORT" ]; then
  echo "Export Linux introuvable : $EXPORT (lance d'abord l'export Godot)." >&2
  exit 1
fi
if [ ! -s "build_info.json" ]; then
  echo "build_info.json introuvable." >&2
  exit 1
fi

read -r INFO_VERSION INFO_BUILD BUILT_AT < <(python3 -c 'import json;d=json.load(open("build_info.json"));print(d.get("version",""),int(d.get("build",0)),d.get("built_at",""))')
VERSION="${GAME_VERSION:-$INFO_VERSION}"
BUILD="${GAME_BUILD:-$INFO_BUILD}"
if [ -z "$VERSION" ] || [ "$BUILD" -le 0 ]; then
  echo "build_info.json invalide (version='$VERSION', build='$BUILD') ; définis GAME_VERSION/GAME_BUILD." >&2
  exit 1
fi
DATE="${BUILT_AT%%T*}"
if [ -z "$DATE" ]; then
  DATE="$(date -u +%Y-%m-%d)"
fi
CHANGELOG_DATE="$(LC_ALL=C date -u -d "$DATE" '+%a %b %d %Y')"

TOP="$ROOT/build/rpm-work"
rm -rf "$TOP" "$ROOT/build/rpm"
mkdir -p "$TOP"/{BUILD,RPMS,SOURCES,SPECS,SRPMS} "$ROOT/build/rpm"
STAGE_ROOT="$TOP/stage"
STAGE="$STAGE_ROOT/aube-fracturee-$VERSION"
mkdir -p "$STAGE"

install -m 0755 "$EXPORT" "$STAGE/aube-fracturee.x86_64"
install -m 0644 packaging/rpm/com.stxtxm.aubefracturee.desktop "$STAGE/"
install -m 0644 icon.svg "$STAGE/aube-fracturee.svg"
# L'icône 256 px est versionnée (générée par tools/gen_icon.py) ; on la recrée
# seulement si rsvg-convert est disponible et qu'elle manque.
if [ ! -s packaging/rpm/aube-fracturee.png ]; then
  command -v rsvg-convert >/dev/null 2>&1 || {
    echo "packaging/rpm/aube-fracturee.png absent et rsvg-convert introuvable." >&2
    exit 1
  }
  rsvg-convert -w 256 -h 256 icon.svg -o packaging/rpm/aube-fracturee.png
fi
install -m 0644 packaging/rpm/aube-fracturee.png "$STAGE/aube-fracturee-256.png"
sed -e "s/@VERSION@/$VERSION/g" -e "s/@DATE@/$DATE/g" \
  packaging/rpm/com.stxtxm.aubefracturee.metainfo.xml > "$STAGE/com.stxtxm.aubefracturee.metainfo.xml"

tar -C "$STAGE_ROOT" -czf "$TOP/SOURCES/aube-fracturee-$VERSION.tar.gz" "aube-fracturee-$VERSION"

cp packaging/rpm/aube-fracturee.spec "$TOP/SPECS/aube-fracturee.spec"
printf '\n%%changelog\n* %s Aube Fracturée <stxtxm@users.noreply.github.com> - %s-%s\n- Publication automatique du build %s.\n' \
  "$CHANGELOG_DATE" "$VERSION" "$BUILD" "$BUILD" >> "$TOP/SPECS/aube-fracturee.spec"

rpmbuild -bb \
  --define "_topdir $TOP" \
  --define "game_version $VERSION" \
  --define "game_release $BUILD" \
  "$TOP/SPECS/aube-fracturee.spec"

RPM_PATH="$(find "$TOP/RPMS" -type f -name '*.rpm' -print -quit)"
if [ -z "$RPM_PATH" ]; then
  echo "rpmbuild n'a produit aucun paquet." >&2
  exit 1
fi
install -m 0644 "$RPM_PATH" "$ROOT/build/rpm/"
RPM="$ROOT/build/rpm/$(basename "$RPM_PATH")"

echo "--- paquet ---"
rpm -qip "$RPM"
echo "--- dépendances ---"
rpm -qpR "$RPM"
echo "--- contenu ---"
rpm -qpl "$RPM"

echo "--- validation desktop/AppStream ---"
desktop-file-validate "$STAGE/com.stxtxm.aubefracturee.desktop"
appstreamcli validate --no-net "$STAGE/com.stxtxm.aubefracturee.metainfo.xml"

echo "--- rpmlint ---"
if ! rpmlint -r "$ROOT/packaging/rpm/rpmlintrc" "$RPM" | tee /tmp/aube-rpmlint.log; then
  if grep -q ': E: ' /tmp/aube-rpmlint.log; then
    echo "rpmlint a signalé des erreurs." >&2
    exit 1
  fi
fi

echo "RPM=$RPM"