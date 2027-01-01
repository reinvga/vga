#!/bin/bash
# run-local-ci.sh - the CI checks (CI.md) on this machine: the jobs of .github/workflows/build.yml
# and, unless --no-coverage, the one of coverage.yml.
#
#     ./run-local-ci.sh [--no-coverage] [REF]
#
# REF is the commit to test, by default HEAD. As in CI it is tested from a fresh clone, in a new
# folder under ${TMPDIR:-/tmp}, so changes not committed are not tested and the checkout is not
# touched. The build comes first, then the four emu-suite jobs and coverage side by side (coverage
# in a clone of its own), sharing the cores.
#
# Differences from CI: the ROMs and tools are used where make builds them, not packed as artifacts,
# and the ROM version check compares REF with its merge base with origin/main (fetch first).
#
# Inputs: the NASM 3.02 tarball and cache/ (the fonts, WRENCH's toolchain) are copied from the main
# checkout when they are there, else downloaded (the tarball with gh from the ci_files release);
# make checks their SHA-256. The Python packages come from PyPI, in the versions of pyproject.toml.
#
# Environment: PYTHON, the interpreter (default python3.15, CI's version, else python3); MEM, the
# memory limit of the whole run (default 10G, set through systemd-run where that works); KEEP=1
# keeps the clones and the Python environment. The logs are always kept.
#
# Exit code: 0 when every step passed, 1 when one failed, 2 when the run could not be set up.
set -u
die() { echo "run-local-ci.sh: $*" >&2; exit 2; }

if [ -z "${LOCAL_CI_SCOPE:-}" ]; then
	export LOCAL_CI_SCOPE=1
	limit=(systemd-run --user --scope -q -p "MemoryMax=${MEM:-10G}" -p MemorySwapMax=0)
	if "${limit[@]}" true 2>/dev/null; then exec "${limit[@]}" "$0" "$@"; fi
	echo "systemd-run does not work here: no memory limit"
fi

coverage=1 ref=HEAD
for arg; do
	case $arg in
		--no-coverage) coverage= ;;
		-h|--help) sed -n '2,/^set -u/{/^#/s/^# \{0,1\}//p}' "$0"; exit 0 ;;
		-*) die "unknown option $arg" ;;
		*) ref=$arg ;;
	esac
done

cd "$(dirname "$0")" || exit 2
sha=$(git rev-parse --verify -q "$ref^{commit}") || die "no such commit: $ref"
gitdir=$(git rev-parse --path-format=absolute --git-common-dir)
main=$(dirname "$gitdir")          # the main checkout, also when this one is a worktree
[ -z "$(git status --porcelain --untracked-files=no)" ] || echo "Note: changes not committed are not tested"
py=${PYTHON:-$(command -v python3.15 || command -v python3)} || die "no Python"

W=$(mktemp -d "${TMPDIR:-/tmp}/local-ci.XXXXXX") || exit 2
O=$W/out
mkdir "$O"
cleanup() { [ -n "${KEEP:-}" ] || rm -rf "$W/vga" "$W/cov" "$W/venv"; }
trap cleanup EXIT
# Ctrl-C or kill: end every step (the process group), then clean up. No wait here: in a trap that
# interrupted the script's own wait it can fail over and over.
stop() {
	trap '' INT TERM
	[ "$BASHPID" = $$ ] || exit 130
	echo "Interrupted"
	kill 0
	sleep 1
	exit 130
}
trap stop INT TERM

echo "Testing $(git log -1 --format='%h %s' "$sha")"
echo "with $("$py" --version), logs in $O"

# step NAME COMMAND...: runs it with its output in $O/NAME.txt, notes the result in $O/STATUS
step() {
	local name=$1 t=$SECONDS r
	shift
	"$@" >"$O/$name.txt" 2>&1
	r=$?
	printf '%-12s %s %4ds\n' "$name" "$([ $r = 0 ] && echo pass || echo "FAIL (exit code $r)")" $((SECONDS - t)) | tee -a "$O/STATUS"
	return $r
}

# rom job: a change to src/rom, its Markdown apart, raises the ROM version (make rom-bump)
rom_version() {
	local base old new
	base=$(git merge-base origin/main "$sha") || return 1
	git diff --quiet "$base" "$sha" -- src/rom ':(exclude)src/rom/*.md' && { echo "src/rom is as on the base"; return 0; }
	old=$(git show "$base:src/rom/build.py" | sed -n 's/^VERSION = "\(.*\)".*/\1/p')
	new=$(git show "$sha:src/rom/build.py" | sed -n 's/^VERSION = "\(.*\)".*/\1/p')
	echo "ROM version: $old on the base, $new here"
	[ "$old" != "$new" ]
}

fetch_nasm() {
	local tgz=nasm-3.02-linux-x86_64.tgz
	if [ -f "$main/$tgz" ]; then cp "$main/$tgz" "$W/vga/"; else gh release download ci_files -p "$tgz" -D "$W/vga"; fi
}

# (joined with &&: set -e has no effect in a function called before ||)
setup() {
	git clone -q --no-checkout "$gitdir" "$W/vga" &&
	git -C "$W/vga" checkout -q --detach "$sha" &&
	{ [ ! -d "$main/cache" ] || cp -a "$main/cache" "$W/vga/cache"; } &&
	fetch_nasm &&
	"$py" -m venv "$W/venv" &&
	cd "$W/vga" &&
	"$W/venv/bin/pip" install -q --disable-pip-version-check '.[typecheck]' &&
	env -u NASM make nasm-check    # unpacks NASM
}
(step setup setup) || { tail -n 20 "$O/setup.txt"; exit 2; }

step rom-version rom_version
export PATH=$W/venv/bin:$PATH
unset NASM                         # the clone's own
cd "$W/vga" || exit 2
cores=$(nproc)

step typecheck make typecheck &
step layers make layers &
step tools make -j"$cores" build/TOOLS.ZIP && step rom make vbios && step fonts make fonts
built=$?
wait

suite() {
	local tag=$1
	shift
	step "emu-$tag" python3 src/emu/suite.py --out "$O/logs-$tag" --at-once "$each" "$@" \
		--rom765 build/video/rein/86c765_m55_64kb.vbi -- --nasm nasm/nasm-3.02/nasm \
		--rom build/video/rein/86c764_m55_64kb.vbi --chip 764p --build build
}

if [ $built = 0 ]; then
	# emulator processes for each suite job: with coverage they get half the cores, else all
	each=$((cores / (coverage ? 8 : 4)))
	[ $each -ge 1 ] || each=1
	if [ -n "$coverage" ]; then
		mkdir "$W/cov" && tar cf - --exclude=./cache . | tar xf - -C "$W/cov"
		(cd "$W/cov" && step coverage make coverage JOBS=$((cores > 1 ? cores / 2 : 1))
		 cp -r build/coverage "$O/coverage") &
	fi
	suite vga --domain vga &
	suite vbe --domain vbe &
	suite tools-1 --domain tools --part 1/2 &
	suite tools-2 --domain tools --part 2/2 &
	wait
fi

echo
for f in "$O"/emu-*.txt; do
	[ -f "$f" ] && printf '%-12s %s\n' "$(basename "$f" .txt)" "$(grep -E '^[0-9]+ passed, ' "$f" | tail -n 1)"
done
if [ -n "$coverage" ] && [ $built = 0 ]; then tail -n 6 "$O/coverage.txt"; fi
grep -sHE '^(  )?\S+ +(FAIL|XPASS) ' "$O"/emu-*.txt | sed "s|^$O/||" | cut -c1-200
echo
echo "Logs: $O"
if grep -q FAIL "$O/STATUS"; then echo "FAILED:"; grep FAIL "$O/STATUS"; exit 1; fi
echo "All steps passed"
