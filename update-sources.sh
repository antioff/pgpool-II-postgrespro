#!/bin/sh -eu
# Обновить исходники pgpool-II из выпуска на pgpool.net.
#
#  1) берёт версию: указанную (-v ВЕРСИЯ) или самую новую из тегов
#     V4_x_y git-репозитория апстрима (git.postgresql.org/git/pgpool2.git);
#     если тег v<версия> уже есть здесь: ничего не меняет;
#  2) скачивает https://www.pgpool.net/source/pgpool-II-<версия>.tar.gz,
#     в ветке upstream заменяет им каталог pgpool-II/ (gear-update) и ставит
#     тег v<версия> (на него ссылается .gear/rules), в main вливает
#     upstream и сохраняет теги (gear-store-tags);
#  3) ставит в spec Version, Release: alt1 и запись в changelog;
#  4) с ключом -c: gear-commit и сборка всех вариантов из .gear/variants с
#     выкладкой (~/claude-desktop/git/RPM/build-gear.sh pgpool-II-postgrespro).
#
# pgpool.net иногда отдаёт архив со скоростью ~0 (обрыв на 12 КБ); тогда
# берётся тот же архив из Debian (pgpool2_<версия>.orig.tar.gz, совпадает
# байт в байт) или файл, указанный ключом -f.
#
# Запуск: ./update-sources.sh [-c] [-v ВЕРСИЯ] [-f АРХИВ]
NAME=pgpool-II
TAGS_URL=https://git.postgresql.org/git/pgpool2.git
DIR=pgpool-II

COMMIT=0
VER=""
FILE=""
while getopts cv:f: o; do
	case "$o" in
		c) COMMIT=1 ;;
		v) VER="$OPTARG" ;;
		f) FILE="$(readlink -f "$OPTARG")" ;;
		*) echo "usage: $0 [-c] [-v VERSION] [-f ARCHIVE]" >&2; exit 2 ;;
	esac
done

G="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
SPEC="$G/$NAME.spec"
cd "$G"
[ -z "$(git status --porcelain)" ] || { echo "uncommitted changes in $G, commit them first" >&2; exit 1; }
[ "$(git branch --show-current)" = main ] || { echo "switch to branch main first" >&2; exit 1; }

if [ -z "$VER" ]; then
	VER="$(git ls-remote --tags --refs "$TAGS_URL" 'V4_*' | sed -n 's|.*refs/tags/V\([0-9_]*\)$|\1|p' | tr _ . | sort -V | tail -1)"
	[ -n "$VER" ] || { echo "no V4_* tags in $TAGS_URL" >&2; exit 1; }
fi
OLD="$(sed -n 's/^Version:[[:space:]]*//p' "$SPEC")"
echo "upstream: $VER, spec: $OLD"
if git rev-parse -q --verify "refs/tags/v$VER" >/dev/null; then
	echo "already up to date (tag v$VER exists)"
	exit 0
fi

T="$(mktemp -d "${TMPDIR:-/tmp}/$NAME-src.XXXXXX")"
trap 'rm -rf "$T"' EXIT
A="$T/$NAME-$VER.tar.gz"
if [ -n "$FILE" ]; then
	cp "$FILE" "$A"
else
	curl -fsSL --retry 2 --connect-timeout 30 --speed-limit 1000 --speed-time 60 -o "$A" \
		"https://www.pgpool.net/source/$NAME-$VER.tar.gz" ||
	curl -fsSL --retry 3 --connect-timeout 30 -o "$A" \
		"https://deb.debian.org/debian/pool/main/p/pgpool2/pgpool2_$VER.orig.tar.gz"
fi
tar tzf "$A" | grep -q "^$NAME-$VER/configure$" || { echo "$A: not a $NAME-$VER release tarball" >&2; exit 1; }

# ветка upstream: содержимое архива
git switch -q upstream
gear-update -f -t tar "$A" "$DIR"
git add -A "$DIR"
git commit -qm "$DIR $VER (upstream)"
git tag "v$VER"

# main: влить апстрим, сохранить теги для gear
git switch -q main
git merge -q --no-edit -m "Merge upstream $VER" upstream

sed -i "s/^\(Version:[[:space:]]*\).*/\1$VER/; s/^\(Release:[[:space:]]*\).*/\1alt1/" "$SPEC"
# changelog и теги апстрима вручную: add_changelog и gear-store-tags не
# разбирают spec с @pgver@ (specsubst)
PACKAGER="$(sed -n 's/^Packager:[[:space:]]*//p' "$SPEC")"
sed -i "/^%changelog/a * $(LC_ALL=C date '+%a %b %d %Y') $PACKAGER $VER-alt1\\n- $VER\\n" "$SPEC"
echo "$(git rev-parse "v$VER") v$VER" >> .gear/tags/list
git add -A
echo "updated to $VER"

if [ "$COMMIT" = 1 ]; then
	gear-commit --no-edit
	"$G/../build-gear.sh" "$(basename "$G")"
else
	echo "next: check the spec, then gear-commit && ../build-gear.sh $(basename "$G")"
fi
