#!/usr/bin/env bash
# Fixture tests for the inline classifier of .github/workflows/pr-route.yml. The allowlists and cases reproduce
# the routers it replaces (api-kit and genre-kit scripts/pytest_route.py, pipelines scripts/ci_route.py).
set -euo pipefail

workflow="$(cd "$(dirname "$0")/.." && pwd)/workflows/pr-route.yml"
work="$(mktemp -d "${TMPDIR:-/tmp}/pr-route-test.XXXXXX")"
trap 'rm -rf "$work"' EXIT

# The classifier is the heredoc body of the "Classify changed paths" step, indented by 10 spaces.
awk "/python3 -I - <<'PY'/{on=1;next} on&&/^ *PY\$/{exit} on{sub(/^ {10}/,\"\");print}" "$workflow" > "$work/route.py"
[ -s "$work/route.py" ] || { echo 'could not extract the classifier' >&2; exit 1; }

python3 -I - "$work" <<'PY'
import json
import os
import subprocess
import sys

work = sys.argv[1]
RULES = ".github/pr-route.json"
CALLER = ".github/workflows/ci.yml"
SHARED_WORKFLOWS = [f".github/workflows/{n}.yml" for n in ("org-conformance", "release")]


def rules(files=(), prefixes=(), suffixes=(), build_inputs=()):
    return json.dumps(
        {"skip_files": list(files), "skip_prefixes": list(prefixes), "skip_suffixes": list(suffixes),
         "build_inputs": list(build_inputs)}
    )


API_KIT = rules(
    ["LICENSE", ".release-please-manifest.json", "release-please-config.json", ".github/release-policy.json",
     ".github/workflows/pr-title.yml", *SHARED_WORKFLOWS],
    [".github/skills/", ".pr-descriptions/"],
    [".md"],
)
GENRE_KIT = rules(
    ["LICENSE", "packages/genre-graph/LICENSE", ".release-please-manifest.json", "release-please-config.json",
     ".github/release-policy.json", ".github/genre-graph-release-policy.json", ".github/workflows/pr-title.yml",
     *SHARED_WORKFLOWS],
    [".agents/", ".claude/", ".github/skills/"],
    [".md"],
    ["README.md", "packages/genre-graph/README.md", "LICENSE", "packages/genre-graph/LICENSE"],
)
PIPELINES = rules(
    ["LICENSE", "VERSION", ".gitignore", ".agent-tmp/.gitignore", ".pre-commit-config.yaml", "renovate.json",
     ".github/actionlint.yaml", ".github/release-policy.json", ".github/workflows/live-contract.yml",
     ".github/workflows/release-tag.yml", *SHARED_WORKFLOWS],
    ["docs/", ".agents/", ".claude/", ".github/skills/"],
    [".md"],
    ["pipelines/*/README.md"],
)

env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com", "GIT_COMMITTER_NAME": "t",
       "GIT_COMMITTER_EMAIL": "t@example.com", "GIT_CONFIG_GLOBAL": "/dev/null"}
counter = 0
failures = []


class Link(str):
    """Content committed as a symlink to this target."""


def git(repo, *args, stdin=None):
    return subprocess.run(["git", "-C", repo, *args], check=True, capture_output=True, input=stdin, env=env).stdout


def commit(repo, files, parent=None, gitlinks=None):
    """Commit exactly `files` (path -> content) through the index, so any byte sequence can be a path."""
    git(repo, "read-tree", "--empty")
    for path, content in files.items():
        blob = git(repo, "hash-object", "-w", "--stdin", stdin=content.encode()).strip().decode()
        mode = "120000" if isinstance(content, Link) else "100644"
        git(repo, "update-index", "--add", "--cacheinfo", mode, blob, path)
    for path, sha in (gitlinks or {}).items():
        git(repo, "update-index", "--add", "--cacheinfo", "160000", sha, path)
    tree = git(repo, "write-tree").strip().decode()
    parents = ["-p", parent] if parent else []
    return git(repo, "commit-tree", tree, "-m", "c", *parents).strip().decode()


def check(name, expected, ruleset, changes, head_rules=None, rules_path=RULES, base_only=None, submodule=False,
          tracked=None, **overrides):
    """changes: (status, path[, content]) tuples, status among A, M, D, T (regular file replaced by content). base_only: files the base branch gained after
    the PR forked."""
    global counter
    counter += 1
    repo = os.path.join(work, f"repo{counter}")
    subprocess.run(["git", "init", "-q", repo], check=True, env=env)
    fork = {"keep": "k", **(tracked or {})}
    if ruleset is not None:
        fork[rules_path] = ruleset
    for status, path, *content in changes:
        # The base ruleset stays valid, otherwise a rules file change would fail closed and prove nothing.
        if status != "A" and path != rules_path:
            fork[path] = content[0] if content and status != "T" else "old"
    head = dict(fork)
    for status, path, *content in changes:
        if status == "D":
            del head[path]
        else:
            # Distinct default content per path keeps the fixture independent of rename detection.
            head[path] = content[0] if content else f"new {path!r}"
    if head_rules is not None:
        head[rules_path] = head_rules
    links = [None, None]
    if submodule:
        modules = '[submodule "sub"]\n\tpath = sub\n\turl = ./sub\n\tignore = all\n'
        fork[".gitmodules"] = head[".gitmodules"] = modules
        with open(os.path.join(repo, ".gitmodules"), "w") as handle:
            handle.write(modules)
        links = [{"sub": "1" * 40}, {"sub": "2" * 40}]
    base_sha = commit(repo, fork, gitlinks=links[0])
    head_sha = commit(repo, head, base_sha, gitlinks=links[1])
    if base_only is not None:
        base_sha = commit(repo, {**fork, **base_only}, base_sha, gitlinks=links[0])
    if tracked:
        git(repo, "checkout", "-q", "--force", "--detach", head_sha)
    output = os.path.join(repo, "output")
    run_env = {**env, "EVENT_NAME": "pull_request", "BASE_SHA": base_sha, "HEAD_SHA": head_sha, "RULES_FILE": rules_path,
               "REPOSITORY": "org/repo", "CALLER_WORKFLOW_REF": f"org/repo/{CALLER}@refs/pull/1/merge",
               "GITHUB_OUTPUT": output, **overrides}
    proc = subprocess.run([sys.executable, "-I", os.path.join(work, "route.py")], cwd=repo, env=run_env,
                          capture_output=True)
    got = open(output).read() if os.path.exists(output) else ""
    if proc.returncode or got != f"applicable={expected}\n":
        failures.append(f"{name}: expected {expected}, exit {proc.returncode}, got {got!r}\n"
                        f"{proc.stdout.decode(errors='replace')}{proc.stderr.decode(errors='replace')}")


def m(*paths):
    return [("M", p) for p in paths]


# api-kit
for paths in (["README.md"], ["CHANGELOG.md", "LICENSE"],
              [".github/skills/code-review/SKILL.md", ".pr-descriptions/x.md"]):
    check(f"api-kit skip {paths}", "false", API_KIT, m(*paths))
for paths in ([], ["src/the_music_tree_api_kit/filters.py"], ["tests/test_smoke.py"], ["pyproject.toml"], ["uv.lock"],
              [".github/workflows/validate.yml"], ["baselines/ruff.toml"], ["README.md", "pyproject.toml"]):
    check(f"api-kit full {paths}", "true", API_KIT, m(*paths))

# genre-kit
for changes in (m("README.md"), m("CHANGELOG.md", "LICENSE"),
                [("A", "docs/genre-graph-v2.md"), ("M", ".agents/rules/model-migrations.md")],
                m(".github/skills/code-review/SKILL.md", ".github/release-policy.json"),
                [("D", "docs/old.md"), ("A", "docs/new.md")]):
    check(f"genre-kit skip {changes}", "false", GENRE_KIT, changes)
for changes in ([], m("src/the_music_tree_genre_kit/checks.py"), m("tests/test_pytest_route.py"), m("pyproject.toml"),
                m("uv.lock"), m(".github/workflows/validate.yml"), m("scripts/pytest_route.py"),
                m("README.md", "pyproject.toml"), [("D", "README.md")], [("D", "packages/genre-graph/README.md")],
                [("D", "LICENSE")], [("D", "src/x.py"), ("A", "docs/x.md")]):
    check(f"genre-kit full {changes}", "true", GENRE_KIT, changes)

# pipelines
for changes in (m("README.md", "pipelines/gold/DESIGN.md", "docs/validation/p706_topology.py"),
                m(".agents/skills/x/SKILL.md", ".claude/settings.json", ".github/skills/code-review/SKILL.md"),
                m(".github/workflows/release.yml", "VERSION", "CHANGELOG.md"),
                [("D", "docs/a.md"), ("A", "docs/b.md")],
                [("D", "pipelines/gold/src/gold/schemas/README.md")],
                m("docs/a b.md", "LICENSE")):
    check(f"pipelines skip {changes}", "false", PIPELINES, changes)
for changes in (m("README.md", "pipelines/gold/src/gold/__main__.py"), m(".github/workflows/ci.yml"), m("uv.lock"),
                m("scripts/ci_route.py"), [], [("D", "pipelines/common/src/common/x.py"), ("A", "docs/x.md")],
                [("D", "pipelines/gold/README.md")], [("D", "docs/a.md"), ("A", "moved.py"), ("D", "keep.py")]):
    check(f"pipelines full {changes}", "true", PIPELINES, changes)
# Intended difference with ci_route.py: only losing a package readme breaks the build.
check("pipelines modified package readme", "false", PIPELINES, m("pipelines/gold/README.md"))
check("non-UTF-8 path", "true", PIPELINES, m(b"\xff.md".decode("utf-8", "surrogateescape")))

# fail closed
DOC = m("README.md")
for event in ("push", "merge_group", "workflow_dispatch", "pull_request_target"):
    check(f"event {event}", "true", API_KIT, DOC, EVENT_NAME=event)
check("missing rules file", "true", None, DOC)
check("rules added by the PR only", "true", None, DOC, head_rules=API_KIT)
check("head cannot loosen the rules", "true", API_KIT, m("src/x.py"), head_rules=rules(suffixes=[".py", ".json"]))
for name, bad in (("not JSON", "{"), ("not an object", "[]"), ("missing key", '{"skip_files": []}'),
                  ("unknown key", json.dumps({**json.loads(API_KIT), "skip": []})),
                  ("not a list", json.dumps({**json.loads(API_KIT), "skip_files": "LICENSE"})),
                  ("empty prefix", rules(prefixes=[""], suffixes=[".md"]))):
    check(f"invalid rules: {name}", "true", bad, DOC)
check("unknown base commit", "true", API_KIT, DOC, BASE_SHA="0" * 40)
check("empty base commit", "true", API_KIT, DOC, BASE_SHA="")
check("foreign caller ref", "true", API_KIT, DOC, CALLER_WORKFLOW_REF="other/repo/.github/workflows/ci.yml@main")

# CI definitions
check("rules file is never skippable", "true", rules([RULES], [".github/"], [".json"]), m(RULES))
check("caller workflow is never skippable", "true", rules([CALLER]), m(CALLER))
check("suffix and prefix never cover workflows", "true", rules(prefixes=[".github/"], suffixes=[".yml"]),
      m(".github/workflows/other.yml"))
check("prefix covers other .github files", "false", rules(prefixes=[".github/"]), m(".github/dependabot.yml"))
PERF = ".github/pr-route-perf.json"
check("alternate rules file", "false", rules(suffixes=[".md"]), DOC, rules_path=PERF)
check("alternate rules file is never skippable", "true", rules(suffixes=[".json"]), m(PERF), rules_path=PERF)
check("non-canonical rules path stays protected", "true", rules(suffixes=[".json"]), m(RULES), RULES_FILE=f"./{RULES}")

# only regular files are skippable: a symlink or a submodule can break a build whatever its path
ALL_MD = rules(["AGENTS.md"], suffixes=[".md"])
for changes in ([("T", "AGENTS.md", Link("/dev/null"))], [("A", "AGENTS.md", Link("/dev/null"))],
                [("D", "AGENTS.md", Link("/dev/null"))],
                [("T", "docs/a.md", Link("../src/x.py"))]):
    check(f"non-regular {changes}", "true", ALL_MD, changes)

# the target of an unchanged symlink is read through the link
DOCS = rules(prefixes=["docs/"], build_inputs=["pkg/README.md"])
FILE_LINK = {"pkg/README.md": Link("../docs/readme.md")}
DIR_LINK = {"pkg/docs": Link("../docs")}
for status in "MDA":
    check(f"file link target {status}", "true", DOCS, [(status, "docs/readme.md")], tracked=FILE_LINK)
    check(f"directory link target {status}", "true", DOCS, [(status, "docs/a/b.md")], tracked=DIR_LINK)
check("other file", "false", DOCS, m("docs/other.md"), tracked=FILE_LINK)
check("sibling prefix", "false", DOCS, m("docs/ab.md"), tracked={"pkg/a": Link("../docs/a")})
check("skippable link", "false", rules(prefixes=["docs/", ".agents/"]), m("docs/x.md"),
      tracked={".agents/x.md": Link("../docs/x.md")})
check("skippable build input link", "true", rules(suffixes=[".md"], build_inputs=["pkg/README.md"]), m("docs/readme.md"),
      tracked=FILE_LINK)
check("chain through a skippable link", "true", DOCS, m("docs/c.md"),
      tracked={"pkg/a": Link("../docs/b.md"), "docs/b.md": Link("c.md")})
check("skippable link in a linked directory", "true", rules(prefixes=["docs/", "notes/"]), m("notes/f.md"),
      tracked={"pkg/docs": Link("../docs"), "docs/m.md": Link("../notes/f.md")})
check("parent of a linked directory", "true", DOCS, m("docs/f.md"),
      tracked={"d": Link("docs/sub"), "docs/sub/k": "k", "pkg/x": Link("../d/../f.md")})
check("outside the repository", "false", DOCS, m("docs/x.md"),
      tracked={"pkg/out": Link("/etc/hosts"), "pkg/up": Link("../../../nowhere")})
check("link to the repository root", "true", DOCS, m("docs/x.md"), tracked={"pkg/root": Link("..")})
check("link loop", "false", DOCS, m("docs/x.md"), tracked={"pkg/a": Link("b"), "pkg/b": Link("a")})

# a build input beneath a skippable link proves that the link is read
TOOLS = rules(prefixes=["docs/", "tools/"], build_inputs=["tools/assets/logo.txt"])
ASSETS = {"tools/assets": Link("../docs/assets")}
LOGO = "docs/assets/logo.txt"
for status in "DM":
    check(f"build input beneath a skippable link {status}", "true", TOOLS, [(status, LOGO)], tracked=ASSETS)
check("wildcard build input beneath a skippable link", "true",
      rules(prefixes=["docs/", "tools/"], build_inputs=["tools/*/logo.txt"]), [("D", LOGO)], tracked=ASSETS)
check("skippable link several levels above a build input", "true",
      rules(prefixes=["docs/", "tools/"], build_inputs=["tools/a/b/logo.txt"]), [("D", "docs/b/logo.txt")],
      tracked={"tools/a": Link("../docs")})
check("build input beneath nested links", "true",
      rules(prefixes=["docs/", "tools/", "notes/"], build_inputs=["tools/assets/img/logo.txt"]),
      [("D", "notes/logo.txt")], tracked={**ASSETS, "docs/assets/img": Link("../../notes")})
check("build input beneath a link named in skip_files", "true",
      rules(files=["tools"], prefixes=["docs/"], build_inputs=["tools/logo.txt"]), [("D", "docs/logo.txt")],
      tracked={"tools": Link("docs")})
check("outside the linked directory", "false", TOOLS, [("D", "docs/other.txt")], tracked=ASSETS)
check("sibling link of a build input", "false", TOOLS, [("D", "docs/other/logo.txt")],
      tracked={"tools/asset": Link("../docs/other")})
check("build input without a link", "false", TOOLS, [("D", LOGO)])
# a file link has nothing beneath it, so a wildcard build input does not reach it
check("file link under a wildcard build input", "false",
      rules(prefixes=["docs/", "pkg/"], build_inputs=["pkg/*/README.md"]), m("docs/AGENTS.md"),
      tracked={"pkg/CLAUDE.md": Link("../docs/AGENTS.md")})
check("file link whose target directory became a file", "true", TOOLS, [("D", LOGO), ("A", "docs/assets", "x")],
      tracked=ASSETS)

# diff and base commit
check("identical doc rename", "false", rules(suffixes=[".md"]), [("D", "a.md", "same"), ("A", "b.md", "same")])
check("identical rename from source to doc", "true", rules(suffixes=[".md"]),
      [("D", "a.py", "same"), ("A", "a.md", "same")])
check("base branch advances are not part of the PR", "false", rules(suffixes=[".md"]), DOC,
      base_only={"src/x.py": "base"})
check("rules come from the base commit, not the head", "false", rules(suffixes=[".md"]), m("src/x.py"),
      base_only={RULES: rules(suffixes=[".py"])})
check("rules tightened on base apply", "true", rules(suffixes=[".md"]), DOC, base_only={RULES: rules()})
check("ignored submodule change is seen", "true", rules([".gitmodules"], suffixes=[".md"]), DOC, submodule=True)
check("allowlisted submodule change", "true", rules(["sub"], suffixes=[".md"]), DOC, submodule=True)

if failures:
    print("\n".join(failures), file=sys.stderr)
    sys.exit(f"{len(failures)} of {counter} pr-route cases failed")
print(f"ok: {counter} pr-route cases")
PY
