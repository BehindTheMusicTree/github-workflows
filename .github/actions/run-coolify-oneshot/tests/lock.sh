#!/usr/bin/env bash
# Runs the steps of run-coolify-oneshot that the pipeline lock touches against a real flock (Linux only). Each step's
# run block, remote heredoc included, is extracted from action.yml and executed as written; ssh, scp and docker are
# simulated on PATH. The simulated `docker run` executes the command under `flock -E 75 -n <lock alias>`, the way
# the migrate wrapper in the container takes the pipeline lock.
set -euo pipefail

action="$(cd "$(dirname "$0")/.." && pwd)/action.yml"
tmp="$(mktemp -d "${TMPDIR:-/tmp}/lock-test.XXXXXX")"
trap 'pkill -KILL -f "^sleep (4000|4321)$" 2>/dev/null || true; rm -rf "$tmp"' EXIT

fail() { echo "FAIL: $1"; exit 1; }
ok() { echo "ok: $1"; }

for tool in flock pgrep pkill timeout; do
  command -v "$tool" >/dev/null || fail "$tool required (run on Linux, e.g. a util-linux and procps image)"
done

# extract <step name> <next step name>: the step's run block, dedented
extract() {
  awk -v name="$1" -v next_name="$2" '
    $0 == "    - name: " name { in_step = 1; next }
    in_step && $0 == "    - name: " next_name { exit }
    in_step && /^      run: \|$/ { in_run = 1; next }
    in_run && /^        / { sub(/^        /, ""); print; next }
    in_run && /^$/ { print ""; next }
    in_run { exit }
  ' "$action"
}
step="$tmp/step.sh"
check_step="$tmp/check.sh"
extract "Run command on server" "Alert Discord on failure" >"$step"
extract "Check required inputs" "Fetch app env from Coolify" >"$check_step"
grep -qx 'REMOTE' "$step" || fail "extracted step lacks the remote heredoc"
bash -n "$step" || fail "extracted step is not valid bash"
bash -n "$check_step" || fail "extracted input check is not valid bash"

bin="$tmp/bin"
mkdir "$bin"
cat >"$bin/ssh" <<'EOF'
#!/usr/bin/env bash
# Drops the options and the target, then runs the rest in a shell, as the remote side re-splits it.
echo "ssh $*" >>"$LOG"
while [ "${1:-}" = -o ]; do shift 2; done
shift
if [ "${FAKE_SSH_DROP:-0}" = 1 ] && [[ "$*" == "bash -s"* ]]; then
  exit 255
fi
exec bash -c "$*"
EOF
cat >"$bin/scp" <<'EOF'
#!/usr/bin/env bash
echo "scp $*" >>"$LOG"
src="${@: -2:1}"
dst="${!#}"
cp "$src" "${dst#*:}"
EOF
cat >"$bin/docker" <<'EOF'
#!/usr/bin/env bash
echo "docker $*" >>"$LOG"
case "$1" in
  ps) [[ " $* " == *" -aq "* ]] || echo gtmt-api-container ;;
  pull) # FAKE_PULL_SWAP: replaces that file by a symlink during the pull, as a slow pull could let happen
    if [ -n "${FAKE_PULL_SWAP:-}" ]; then rm -f "$FAKE_PULL_SWAP"; ln -s "$LOG" "$FAKE_PULL_SWAP"; fi ;;
  inspect) echo coolify ;;
  run)
    shift
    mounts=()
    while [ "$#" -gt 0 ]; do
      case "$1" in
        --rm) shift ;;
        --mount) mounts+=("$2"); shift 2 ;;
        --name|--network|--env-file) shift 2 ;;
        *) break ;;
      esac
    done
    shift # image
    if [ -n "${FAKE_RUN_EXIT:-}" ]; then exit "$FAKE_RUN_EXIT"; fi
    lock_mount=""
    for mount in ${mounts[@]+"${mounts[@]}"}; do
      case "$mount" in
        *",dst=/run/deploy-pipeline.lock,readonly") lock_mount="$mount" ;;
        "type=bind,src="*",dst=/run/deploy-migration.state") ;;
        *) echo "bad mount: $mount" >&2; exit 99 ;;
      esac
    done
    if [ -n "$lock_mount" ]; then
      src="${lock_mount#*src=}"
      src="${src%%,dst=*}"
      exec flock -E 75 -n "$src" "$@"
    fi
    exec "$@"
    ;;
esac
EOF
cat >"$bin/id" <<'EOF'
#!/usr/bin/env bash
# Reports another owner when FAKE_UID is set, so the owner check can be refused without root.
if [ "${1:-}" = -u ] && [ -n "${FAKE_UID:-}" ]; then echo "$FAKE_UID"; else exec /usr/bin/id "$@"; fi
EOF
chmod +x "$bin/ssh" "$bin/scp" "$bin/docker" "$bin/id"

lock="$tmp/real.lock"
alias="$tmp/.deploy-locks/pipeline"
: >"$lock"
mkdir "$tmp/.deploy-locks"
ln -s "$lock" "$alias"

# invoke <label> <pipeline_lock true|false> <command> [VAR=value ...]: one run of the step, results in $tmp/{rc,out,calls}.<label>
invoke() {
  local label="$1" pipeline_lock="$2" command="$3"
  shift 3
  local envf="$tmp/env.$label" out="$tmp/out.$label" rc=0
  printf 'secret=1\n' >"$envf"
  : >"$out"
  env -i PATH="$bin:/usr/bin:/bin" HOME="$tmp" TMPDIR="$tmp" LOG="$tmp/calls.$label" \
    APP_NAME=gtmt-api COOLIFY_ENVIRONMENT=staging IMAGE=example/app@sha256:0 COMMAND="$command" \
    SSH_TARGET_HOST=vps.test SERVER_DEPLOY_USERNAME=deploy TIMEOUT_MINUTES=5 RUN_ID=42-1 \
    LOCAL_ENV_FILE="$envf" PIPELINE_LOCK="$pipeline_lock" GITHUB_OUTPUT="$out" MIGRATION_STATE=false "$@" \
    bash --noprofile --norc -eo pipefail "$step" >"$tmp/log.$label" 2>&1 || rc=$?
  echo "$rc" >"$tmp/rc.$label"
}
rc_of() { cat "$tmp/rc.$1"; }
deferred_of() { sed -n 's/^deferred=//p' "$tmp/out.$1"; }
ran() { [ -e "$tmp/$1" ]; }
calls() { grep -F -- "$2" "$tmp/calls.$1" >/dev/null 2>&1; }

wait_for() { # wait_for <what> <command...>: polls for up to 5s
  local what="$1"
  shift
  for _ in $(seq 50); do "$@" && return 0; sleep 0.1; done
  fail "timed out waiting for ${what}"
}
held() { ! flock -n "$alias" true; }
free() { flock -n "$alias" true; }
migrating() { pgrep -f "^sleep $1\$" >/dev/null; }

# Inactive lock: 75 stays an error.
invoke plain false "touch $tmp/ran-plain"
[ "$(rc_of plain)" = 0 ] && ran ran-plain && [ "$(deferred_of plain)" = false ] || fail "inactive lock, success"
ok "inactive lock: success runs the command, deferred=false"

invoke plain75 false "true" FAKE_RUN_EXIT=75
[ "$(rc_of plain75)" = 75 ] && [ "$(deferred_of plain75)" = false ] || fail "inactive lock, 75 must fail"
ok "inactive lock: 75 is an error"

# Active lock: success, mount and cleanup.
invoke go true "touch $tmp/ran-go"
[ "$(rc_of go)" = 0 ] && ran ran-go && [ "$(deferred_of go)" = false ] || fail "active lock, success"
calls go "--mount type=bind,src=$lock,dst=/run/deploy-pipeline.lock,readonly" || fail "lock not mounted read-only"
! calls go "ps -aq" || fail "sweep must be skipped with the lock"
calls go "docker rm -f" || fail "container not removed on exit"
[ ! -e "$tmp/env.go" ] || fail "local env file kept"
ok "active lock: read-only mount, no sweep, cleanup, deferred=false"

# Exit codes other than 75 fail, even with the lock active.
for code in 124 255; do
  invoke "exit$code" true "touch $tmp/ran-exit$code" FAKE_RUN_EXIT="$code"
  [ "$(rc_of "exit$code")" = "$code" ] && [ "$(deferred_of "exit$code")" = false ] || fail "exit $code must fail, not defer"
  ! ran "ran-exit$code" || fail "exit $code: command ran"
done
ok "active lock: 124 and 255 fail without deferring"

invoke drop true "touch $tmp/ran-drop" FAKE_SSH_DROP=1
{ [ "$(rc_of drop)" = 255 ] && [ "$(deferred_of drop)" = false ] && ! ran ran-drop; } || fail "dropped ssh must fail, not defer"
ok "active lock: ssh dropped during the run fails"

# Invalid lock source on the host: missing alias, regular file in its place, dangling symlink. Each fails before
# docker run, since a lock taken on the wrong file would exclude nothing.
for home in missing parasite dangling; do
  mkdir -p "$tmp/$home/.deploy-locks"
done
: >"$tmp/parasite/.deploy-locks/pipeline"
ln -s "$tmp/nowhere.lock" "$tmp/dangling/.deploy-locks/pipeline"
for home in missing parasite dangling; do
  invoke "src-$home" true "touch $tmp/ran-src-$home" HOME="$tmp/$home"
  { [ "$(rc_of "src-$home")" != 0 ] && grep -q "pipeline lock alias" "$tmp/log.src-$home" && ! calls "src-$home" "docker run" && ! ran "ran-src-$home"; } ||
    fail "$home alias must fail before docker run"
done
ok "invalid source: missing, parasite or dangling alias fails before docker run"

# check_inputs <pipeline_lock> <migration_state>: runs the input check alone, sets $check_rc and $tmp/check.log.
check_inputs() {
  check_rc=0
  env -i PATH="/usr/bin:/bin" APP_NAME=gtmt-api COOLIFY_ENVIRONMENT=staging COOLIFY_SUBDOMAIN=coolify \
    DOMAIN=example.test COOLIFY_API_TOKEN=t IMAGE=example/app@sha256:0 COMMAND=true SSH_TARGET_HOST=vps.test \
    SERVER_DEPLOY_USERNAME=deploy SERVER_DEPLOY_SSH_PRIVATE_KEY=k TIMEOUT_MINUTES=5 \
    PIPELINE_LOCK="$1" MIGRATION_STATE="$2" \
    bash --noprofile --norc -eo pipefail "$check_step" >"$tmp/check.log" 2>&1 || check_rc=$?
}

# Invalid pipeline_lock value: rejected by the input check, before any ssh.
for bad in "" "yes" "True" "$lock"; do
  check_inputs "$bad" false
  { [ "$check_rc" = 1 ] && grep -q "pipeline_lock must be 'true' or 'false'" "$tmp/check.log"; } ||
    fail "invalid pipeline_lock '$bad' must be rejected by the input check"
done
ok "invalid value: anything but 'true' or 'false' rejected by the input check, paths included"

# Invalid migration_state value, and migration_state without pipeline_lock: both rejected by the input check.
for bad in "" "yes" "True"; do
  check_inputs true "$bad"
  { [ "$check_rc" = 1 ] && grep -q "migration_state must be 'true' or 'false'" "$tmp/check.log"; } ||
    fail "invalid migration_state '$bad' must be rejected by the input check"
done
check_inputs false true
{ [ "$check_rc" = 1 ] && grep -q "migration_state requires pipeline_lock: 'true'" "$tmp/check.log"; } ||
  fail "migration_state without pipeline_lock must be rejected by the input check"
check_inputs true true
[ "$check_rc" = 0 ] || fail "the valid pair true/true must pass the input check"
ok "inputs: migration_state values checked, and it requires pipeline_lock"

# Contention, host holder first: an invocation defers while another process holds the alias.
flock -n "$alias" sleep 4000 &
wait_for "host holder" migrating 4000
held || fail "host holder does not hold the alias"
invoke contended true "touch $tmp/ran-contended"
{ [ "$(rc_of contended)" = 0 ] && [ "$(deferred_of contended)" = true ] && ! ran ran-contended; } || fail "held lock must defer"
! calls contended "ps -aq" || fail "a held lock must not sweep the holder"
held || fail "the holder lost the alias"
pkill -KILL -f "^sleep 4000\$" || true
wait_for "release after holder death" free
ok "contention, host holder: deferred=true, no command, holder kept, released on death"

# Contention, invocation holder first: a concurrent invocation defers, then recovers once the holder dies.
invoke lead true "sleep 4321" &
lead=$!
wait_for "migration holding the lock" migrating 4321
invoke second true "touch $tmp/ran-second"
{ [ "$(rc_of second)" = 0 ] && [ "$(deferred_of second)" = true ] && ! ran ran-second; } || fail "concurrent invocation must defer"
pkill -KILL -f "^sleep 4321\$" || true
wait "$lead" || true
wait_for "release after migration death" free
invoke after true "touch $tmp/ran-after"
{ [ "$(rc_of after)" = 0 ] && [ "$(deferred_of after)" = false ] && ran ran-after; } || fail "lock not usable after holder death"
ok "contention, invocation holder: concurrent deferred, lock reusable after holder death"

# Migration fence: the state file is mounted read-write only when migration_state is true, under the lock, and only
# when it is the deploy-owned 0600 regular file with one link. The action never creates, resets or replaces it.
mkhome() { # mkhome <name>: a home with a valid pipeline alias, and no state file yet
  mkdir -p "$tmp/$1/.deploy-locks"
  ln -sfn "$lock" "$tmp/$1/.deploy-locks/pipeline"
}
mkhome fence-missing
mkhome fence-symlink
mkhome fence-mode
mkhome fence-link
mkhome fence-nolock
mkhome fence-owner

state="$tmp/.deploy-locks/grow-migration.state"
printf 'idle\n' >"$state"
chmod 600 "$state"
inode_before=$(stat -c %i "$state")
for home in fence-nolock fence-owner; do
  printf 'idle\n' >"$tmp/$home/.deploy-locks/grow-migration.state"
  chmod 600 "$tmp/$home/.deploy-locks/grow-migration.state"
done

invoke fence true "touch $tmp/ran-fence" MIGRATION_STATE=true
[ "$(rc_of fence)" = 0 ] && ran ran-fence && [ "$(deferred_of fence)" = false ] || fail "fence, valid state: must run"
calls fence "dst=/run/deploy-migration.state example/app@sha256:0" || fail "state file not mounted"
! calls fence "deploy-migration.state,readonly" || fail "state file must be mounted read-write"
calls fence "--mount type=bind,src=$lock,dst=/run/deploy-pipeline.lock,readonly" || fail "lock not mounted with the state"
[ "$(stat -c %i "$state")" = "$inode_before" ] && [ "$(cat "$state")" = idle ] || fail "state file replaced or changed"
ok "fence, valid state: read-write mount of the same file, next to the read-only lock"

# Not requested: no state mount, and a missing state file is not an error.
invoke fence-off true "touch $tmp/ran-fence-off" HOME="$tmp/fence-missing"
[ "$(rc_of fence-off)" = 0 ] && ran ran-fence-off || fail "migration_state false must run without a state file"
! calls fence-off "deploy-migration.state" || fail "state mounted without migration_state"
[ ! -e "$tmp/fence-missing/.deploy-locks/grow-migration.state" ] || fail "state file created by the action"
ok "migration_state false: no state mount, the action creates no state file"

# Refused before docker run, as an error (not a deferral): missing, symlink, mode 644, several links.
refused() { # refused <label> <home> <message> [VAR=value ...]
  local label="$1" home="$2" message="$3"
  shift 3
  invoke "$label" true "touch $tmp/ran-$label" MIGRATION_STATE=true HOME="$home" "$@"
  [ "$(rc_of "$label")" != 0 ] && [ "$(deferred_of "$label")" != true ] && grep -q "$message" "$tmp/log.$label" &&
    ! calls "$label" "docker run" && ! ran "ran-$label" || fail "$label: must be refused before docker run"
}
refused fence-missing "$tmp/fence-missing" "must be a deploy-owned 0600 regular file with one link"

ln -s "$state" "$tmp/fence-symlink/.deploy-locks/grow-migration.state"
refused fence-symlink "$tmp/fence-symlink" "is a symlink"

printf 'idle\n' >"$tmp/fence-mode/.deploy-locks/grow-migration.state"
chmod 644 "$tmp/fence-mode/.deploy-locks/grow-migration.state"
refused fence-mode "$tmp/fence-mode" "must be a deploy-owned 0600 regular file with one link"

printf 'idle\n' >"$tmp/fence-link/other"
chmod 600 "$tmp/fence-link/other"
ln "$tmp/fence-link/other" "$tmp/fence-link/.deploy-locks/grow-migration.state"
refused fence-link "$tmp/fence-link" "must be a deploy-owned 0600 regular file with one link"
# The owner check is reached: the file is 0600 with one link, only the owner differs.
refused fence-owner "$tmp/fence-owner" "must be a deploy-owned 0600 regular file with one link" FAKE_UID=4242
# The check runs after the pull: a file swapped during the pull is refused, not mounted.
mkhome fence-swap
printf 'idle\n' >"$tmp/fence-swap/.deploy-locks/grow-migration.state"
chmod 600 "$tmp/fence-swap/.deploy-locks/grow-migration.state"
refused fence-swap "$tmp/fence-swap" "is a symlink" FAKE_PULL_SWAP="$tmp/fence-swap/.deploy-locks/grow-migration.state"
[ ! -e "$tmp/fence-missing/.deploy-locks/grow-migration.state" ] || fail "refused run created the state file"
ok "fence refused before docker run: missing, symlink, mode 644, several links, foreign owner"

# The remote step itself refuses migration_state without the lock, even if the input check is skipped.
invoke fence-nolock false "touch $tmp/ran-fence-nolock" MIGRATION_STATE=true HOME="$tmp/fence-nolock"
{ [ "$(rc_of fence-nolock)" != 0 ] && grep -q "migration_state requires pipeline_lock" "$tmp/log.fence-nolock" &&
  ! calls fence-nolock "docker run" && ! ran ran-fence-nolock; } || fail "migration_state without the lock must be refused by the remote step"
ok "fence: migration_state without pipeline_lock refused before docker run, with a valid state file"
