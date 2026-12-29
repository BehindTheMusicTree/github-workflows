# GitHub Workflows

Reusable GitHub Actions workflows for the BehindTheMusicTree organization.

See [CHANGELOG.md](CHANGELOG.md) for a detailed history of changes.

Contributions are welcome! See [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines.

## Table of Contents

- [Available Workflows](#available-workflows)
  - [Org conformance](#org-conformance)
  - [Coverage](#coverage)
  - [PR route](#pr-route)
  - [Python check](#python-check)
  - [Actionlint](#actionlint)
  - [Python publication](#python-publication)
  - [npm publication](#npm-publication)
  - [Call Redeployment Webhook](#call-redeployment-webhook)
  - [Set Image Tags On Server](#set-image-tags-on-server)
  - [Sync env to server](#sync-env-to-server)
  - [Trigger Coolify Deploy](#trigger-coolify-deploy)
  - [Run Coolify One-off Command](#run-coolify-one-off-command)
  - [Deploy App Env File](#deploy-app-env-file)
  - [Deploy Nginx Env Fragment](#deploy-nginx-env-fragment)
  - [Deploy Partial Docker Compose](#deploy-partial-docker-compose)
- [Usage](#usage)
  - [Call Redeployment Webhook](#call-redeployment-webhook-usage)
  - [Deploy workflows (caller examples)](#deploy-workflows-caller-examples)
- [Required Configuration](#required-configuration)
  - [Webhook (call-redeployment-webhook)](#webhook-call-redeployment-webhook)
  - [Deploy workflows](#deploy-workflows)
- [Setup Instructions](#setup-instructions)
- [Workflow Behavior](#workflow-behavior)
  - [Expected Webhook Response](#expected-webhook-response)
  - [Error Handling](#error-handling)
- [Webhook Endpoint](#webhook-endpoint)
- [Troubleshooting](#troubleshooting)
- [Contributing](#contributing)
- [Changelog](#changelog)
- [License](#license)

## Available Workflows

Runner jobs in the reusable workflows have a five-minute limit per job. Each
caller uses the limits defined by the workflow revision it references.

### Python publication

[`publish-python.yml`](.github/workflows/publish-python.yml) builds exactly one wheel and
one `.tar.gz` sdist from the caller's selected package directory (the repository root by
default), checks their metadata, and uploads them with a SHA-256 manifest. It runs inside
the release run of a **push to `main`** (or of the dispatch that
[recovers one](#recovering-a-release-push-that-produced-no-run)), after a `release-tag.yml`
job of the same run has created the package's tag: pass that job's `tag` output as
`release-tag`. The workflow checks out the release commit (the dispatched `release-commit`,
otherwise the run's own commit), and fails unless the tag points at it. That commit must descend from `origin/main`, the
selected release policy (default `.github/release-policy.json`) must be valid with matching
canonical version/mirrors and populated release notes. Put the exact `package-name` in the
policy's `outputs.packages` array. Only stable `X.Y.Z` versions are supported.
The sdist must use pax tar headers: GNU-format ones, which old build backends write (e.g.
`uv_build` before 0.13.0), fail the build.

| Input | Required | Default | Purpose |
| --- | --- | --- | --- |
| `release-tag` | Yes | — | Tag output of a `release-tag.yml` job in the same run; an empty value fails |
| `registry` | No | `pypi` | `pypi` or `testpypi`; any other value fails before the build |
| `package-name` | Yes | — | Intended PyPI project name; must match distribution metadata and filenames |
| `package-directory` | No | `.` | Existing repository-relative build directory; symlinks and traversal are rejected |
| `release-policy-path` | No | `.github/release-policy.json` | Repository-relative policy file; paths inside the policy are also relative to the repository root |
| `python-version` | No | `3.12` | Build interpreter, Python 3.11+ required |
| `artifact-name` | No | `python-distributions` | Artifact name, unique per package in a run |

Outputs are `version`, `artifact-name`, `registry` and `foundation-sha` (the exact helper
commit). No API token or release App key is used. The build job has only `contents: read`.
The tag is fetched with a bounded retry, since a tag just created through the API can take
a moment to be served by git.

PyPI Trusted Publishing must run in the caller's top-level workflow, outside the reusable
workflow ([PyPA limitation](https://github.com/pypa/gh-action-pypi-publish#trusted-publishing)).
Configure the caller repository, the filename of the caller workflow that contains the
publication job, and the `pypi` environment as the
[PyPI Trusted Publisher](https://docs.pypi.org/trusted-publishers/adding-a-publisher/).
Restrict the `pypi` environment's deployment policy to the `main` branch: publication now
happens on a push to `main`, not on a tag push, so a tag-pattern policy no longer matches.
Grant `id-token: write` only to the publication job.

**Migrating from tag-triggered publication (v6.0.0, breaking).** The caller workflow no
longer triggers on tags and has no `select` job. Move build and publication into the
release workflow (below), add a Trusted Publisher for its filename and the `pypi`
environment while keeping the old one, switch the environment policy to `main`, merge,
then remove the old Trusted Publisher.

The complete caller is [`examples/release-please-python.yml`](examples/release-please-python.yml):

```
tag-graph ─► build-graph ─► publish-graph ─► verify-public-dependency ─► tag-root ─► release-please
```

`publish-graph` is the top-level job holding `id-token: write`; it runs the helper's
`prepare` step, the `pypa/gh-action-pypi-publish` action for missing files only, and the
final `verify` step, each with `--registry "$REGISTRY"` taken from `build-graph`'s
`registry` output. The example is the reference; this README does not copy it.

The retry helper reads the project's [Simple index](https://docs.pypi.org/api/json/) page
(PEP 691 JSON, the page pip and uv resolve from) of the selected registry (`https://pypi.org` or `https://test.pypi.org`; the helper accepts
only these two names, never a URL). It compares every remote filename and SHA-256 digest
against the intended wheel/sdist. Identical complete releases skip uploading; partial
releases stage only missing files. Unexpected files, changed hashes, yanked files,
malformed responses and network/API errors fail; only HTTP 404 means absence in `prepare`. All existing
files are checked before any file is staged. `pending` must not already exist. The manifest
check separately verifies downloaded artifacts before querying the registry. The final
check requires the complete matching release and waits for it (`verify --wait-seconds`,
default 660, `0` reads once): it retries only a strict subset of the files, a 404 on the
project, HTTP 429/5xx and network errors; a diverging digest, a foreign or yanked file, a
malformed page or any other 4xx fails at once. `prepare` never retries. The helper reads
the Simple page, not the per-version JSON URL, because `prepare` reads a version that does
not exist yet and the CDN caches that 404 past the upload, whereas the project page exists
from the first release. Two caches are involved: the per-version 404 (minutes) and the
Simple index (`max-age=600`, which an upload purges only on a best-effort basis), hence the
660 s budget and a worst case of about 11 minutes without any rerun. For TestPyPI, publish with
`repository-url: https://test.pypi.org/legacy/` in the publish action and register the
Trusted Publisher on test.pypi.org.

#### Conditions between jobs

A job whose `needs` contains a skipped job is skipped too, so the caller states its
conditions explicitly:

- `build-graph` and `publish-graph`: `if: needs.tag-graph.outputs.tag != ''` (successful
  `needs` stay implicit). A push without a graph release skips both.
- `verify-public-dependency`: `!cancelled() && needs.tag-graph.result == 'success' &&
  (needs.tag-graph.outputs.tag == '' || needs.publish-graph.result == 'success')`. A
  root-only release skips `publish-graph` by design, but a failed `build-graph` also
  leaves `publish-graph` skipped, so the tag output, not `skipped`, tells the cases apart.
- `tag-root`: `!cancelled() && needs.verify-public-dependency.result == 'success'`. It runs
  after the verification because `release-tag.yml` publishes the GitHub Release as soon as
  it creates the tag; a root tag therefore never exists before its public dependencies
  are installable.
- `release-please`: `needs: [tag-graph, tag-root]` and
  `!cancelled() && needs.tag-graph.result == 'success' && needs.tag-root.result == 'success'`.
  The default `success()` also looks at transitive ancestors, so a `publish-graph` skipped by
  design would skip it. A real failure upstream still blocks the release PR reconciliation
  until it is rerun; a slow `verify-public-dependency` delays it too.
- The `verify-public-dependency` install step pins `example-graph==<version in
  graph/pyproject.toml>` and retries until 660 s (30 s sleeps). Without the exact pin, pip
  succeeds by installing an older graph that the root range allows while the Simple index
  page is stale, and the root tag would be created on an unpublished dependency. A root-only
  release publishes nothing in the run (`needs.tag-graph.outputs.tag == ''`), so the step
  makes a single attempt: the pinned version is already public and a failure is real. If the
  graph release push produced no run, a later push fails here: [dispatch the
  recovery](#recovering-a-release-push-that-produced-no-run) for the graph release commit,
  and once the dispatched run's `verify-public-dependency` has succeeded, **Re-run failed jobs**
  on the later push's run, which tags the root and reconciles its release PR (until then, the
  dispatched run's `release-please` job can fail on that PR).

Use only the per-commit group `<stem>-${{ inputs.release-commit || github.sha }}` with `cancel-in-progress: false`, as the
example does: a ref-level group replaces a pending run and drops its release bump. A registry visibility delay no longer needs a rerun (see the waits above);
**Re-run failed jobs** is only for a real failure. It reruns `publish-graph` and its
dependents with the same `job.workflow_sha`, and `prepare` uploads the files it does not
see. PyPI rejects a re-upload of an existing filename, so rerun only after the Simple page has
had time to refresh (about 10 minutes after the upload); an earlier rerun can stage a file
that is already published and fail the upload step. A rerun
reuses the old workflow SHA: close and reopen a release PR to run `validate.yml` with the
current workflow. Rebuilding must reproduce the original bytes, so rerun the failed job
rather than the whole run; a digest mismatch requires investigation. Do not enable blind
`skip-existing` or move the tag. Concurrent upload collisions fail safely; retry after
checking the winning upload.

The helper is standard-library-only. Its tests also build fixture packages: install
`build twine setuptools wheel`, then run
`python3 -m unittest discover -s release -p 'test_python_artifact.py'`. The existing release
foundation CI job includes them automatically. Adoption still needs a live caller test
against its configured PyPI Trusted Publisher; local tests never perform uploads.

#### Development prereleases

[`build-python-prerelease.yml`](.github/workflows/build-python-prerelease.yml) accepts only
non-deletion pushes to the caller's default branch (for example `develop`). It takes a
`package-name` and an exact `version` (`X.Y.Z.devN`), plus optional `package-directory`
(default `.`), `python-version` (default `3.12`) and `artifact-name` (default
`python-prerelease-distributions`). The selected `pyproject.toml` must declare a static
`project.name` matching the package and a static `project.version` matching `X.Y.Z`.
The workflow changes only `project.version` in its disposable checkout before it builds.
It checks the resulting files and metadata, rejects GNU-format sdist headers, and returns
`version`, `artifact-name` and `foundation-sha`. This path does not use a tag or modify a
lockfile. The stable workflow and its `prepare` and `verify` commands remain stable-only.

Keep the version calculation in the caller, including any project-specific release rules.
For example, if the caller's `version` job exposes `0.8.0.dev38` as `version`, add the jobs
below and replace `<foundation-sha>` with the same full commit SHA in each `uses` line.
Register the caller workflow and its `pypi-next` environment with PyPI, not the reusable
workflow. Remove the manifest before uploading: only the distributions go to PyPI.

```yaml
  build:
    needs: version
    uses: BehindTheMusicTree/github-workflows/.github/workflows/build-python-prerelease.yml@<foundation-sha>
    with:
      package-name: example-pkg
      version: ${{ needs.version.outputs.version }}

  publish:
    needs: build
    runs-on: ubuntu-latest
    environment: pypi-next
    permissions:
      id-token: write
    steps:
      - uses: actions/download-artifact@v4
        with:
          name: ${{ needs.build.outputs.artifact-name }}
          path: dist
      - run: rm dist/manifest.json
      - uses: pypa/gh-action-pypi-publish@release/v1
        with:
          packages-dir: dist/

  verify-installable:
    needs: [build, publish]
    runs-on: ubuntu-latest
    timeout-minutes: 15
    permissions: {}
    steps:
      - uses: actions/setup-python@v6
        with:
          python-version: '3.12'
      - uses: BehindTheMusicTree/github-workflows/.github/actions/verify-python-install@<foundation-sha>
        with:
          package-name: example-pkg
          version: ${{ needs.build.outputs.version }}
```

The [installability action](.github/actions/verify-python-install/action.yml) also accepts
stable `X.Y.Z` pins. It needs Python with pip on a Linux runner and does not require checking
out the caller. It tries a fresh install (including dependencies) from public PyPI every
30 seconds after failure, with a 660-second deadline to cover the Simple index's 600-second
cache. It does not check publication hashes or authenticate to another index. Failed
installs are discarded. The successful installation remains in a job-local directory;
for a follow-up smoke test in that job, give the action step an `id` (for example `install`)
and set `PYTHONPATH: ${{ steps.install.outputs.install-path }}` on the smoke-test step only.

#### Two independently versioned packages

The example above already is the two-component case: the root (`v*`) and `graph/` (`graph-v*`)
each have their own release policy, version source, changelog and tag prefix, and each
`release-tag.yml` job takes its own `release-policy-path`. Repeat the pair
`tag-<pkg>` / `build-<pkg>` / `publish-<pkg>` for every additional published package:

- give each package its own policy listing its `package-name` in `outputs.packages`, and a
  distinct `artifact-name`;
- condition each `build-<pkg>` and `publish-<pkg>` on its own `needs.tag-<pkg>.outputs.tag`;
- add every `publish-<pkg>` to the verification condition and to the `needs` of the job
  that tags the dependent component;
- register **every** PyPI project with the caller workflow filename and the `pypi`
  environment.

A bump of one package publishes only that package; a failed publication of one package
can be rerun without changing another package's version or tag. Each changelog must have
nonempty notes for its own version, and all policy paths stay relative to the repository
root, including when the policy file lives inside a package. Distribution filenames and
embedded metadata must match the selected policy version and `package-name`; building the
wrong package fails before any upload.

GitHub Release creation has one owner per tag. For a package with `github_release: true`,
`release-tag.yml` publishes it after tagging, so put that tagging job after every
verification it depends on, as `tag-root` is above. This workflow never creates a tag or
GitHub Release itself. The standalone `release-github.yml` is for GitHub-only root
policies and refuses package outputs.

Practical notes for a workspace whose root depends on a published member:

- `uv lock --check` does not compare a workspace member's version with the specifier its
  dependents declare, so a member bump can leave the root range silently. Add a check to
  the PR validation, for example `uv run --no-project --with packaging python -` comparing
  `Requirement(...).specifier.contains(member_version)` for the member's entry in the root
  `dependencies`.
- The root range must therefore be widened in the same PR as every minor bump of the
  member (a `fix:` change touching the root manifest and `uv.lock`).
- Release Please's default sections hide `docs:` commits, so a `docs:` change does not open
  a release PR (verified against the pinned action and real docs commits); types shown
  in its default sections (`feat:`, `fix:`, `perf:`, `revert:`) and breaking changes do.
  Use `chore:` for any other change.

### npm publication

Three steps gate the GitHub Release of an npm publisher on the registry, not on job order
or on `npm publish`'s exit code (npm can accept a version and show it minutes later). The
complete caller is [`examples/release-please-npm.yml`](examples/release-please-npm.yml):

```
tag ─► prepare ─► publish ─► finalize ─► release-please
```

- `prepare`: [`publish-npm.yml`](.github/workflows/publish-npm.yml) validates the tag and
  release notes, installs with `pnpm install --frozen-lockfile` (the caller's
  `packageManager`), builds every package of the policy's `outputs.packages`, packs them in
  policy order and uploads the archives with `npm-manifest.json` (name, file, SHA-512
  integrity). Inputs: `release-tag`, `release-policy-path`, `artifact-name`, exactly one of
  `node-version` and `node-version-file`, and `build-env`. Its job limit is 10 minutes.
- `publish`: a top-level job of the caller, because npm Trusted Publishing is registered
  against the caller's workflow file. It is the only job with `id-token: write` and runs
  `release/npm-publication.cjs publish <artifact directory>` from the foundation commit in
  `prepare`'s `foundation-sha` output. Archives already on npm with the same integrity are
  skipped. Only `TLOG_CREATE_ENTRY_ERROR` (Sigstore, raised before any registry write) is
  retried, at most four attempts; any other error fails the job. If npm answers that the
  version was already published, the helper waits for it and requires the same integrity.
- `finalize`: [`finalize-npm.yml`](.github/workflows/finalize-npm.yml) (`contents: write`,
  15-minute limit) requires the manifest to list exactly the policy's packages, then reads
  each `name@version` from npmjs.org every 15 s for at most 600 s in total. 404, 429, 5xx
  and network errors are waited out; a different integrity, another 4xx or a malformed
  answer fails at once. Only when every package matches does it create the GitHub Release.

`build-env` takes one `KEY=value` line per value embedded in a package at build time, for
example `ORG_NAME=${{ vars.ORG_NAME }}`. Values are exported to the builds and end up in
published files: never pass secrets. Keys are upper case; `PATH`, `NODE_OPTIONS`,
`GITHUB_*`, `RUNNER_*`, `ACTIONS_*` and repeated keys fail.

`prepare`, `publish` and `finalize` run with `if: needs.tag.outputs.tag != ''`, and
`release-please` with `!cancelled() && needs.tag.result == 'success' &&
(needs.tag.outputs.tag == '' || needs.finalize.result == 'success')`.

On npmjs.com, each package needs a Trusted Publisher naming the caller repository and
workflow filename, with **Allow npm publish** enabled (otherwise `npm publish` fails with
`ENEEDAUTH`). To recover, use **Re-run failed jobs**: it reuses `prepare`'s artifact, so
the bytes do not change. If `finalize` timed out, rerun it once npm shows the version.
Pin `release-tag.yml`, `publish-npm.yml`, `finalize-npm.yml` and `release-please.yml` to the
same commit.

### Org conformance

Required organization check for every repository, run on push and pull request. One job, `org-conformance`, reports two findings (both run even when one fails):

- **Workflow concurrency**: [`conformance/check-concurrency.sh`](conformance/check-concurrency.sh) on the caller's checkout. Every workflow triggered by `push` or `pull_request` declares workflow-level `concurrency` in one of three forms, where `<stem>` is the workflow file name without `.yml`/`.yaml`:

  | Form | `group` | `cancel-in-progress` | Applies to |
  | --- | --- | --- | --- |
  | CI | `<stem>-${{ github.event_name == 'pull_request' && format('pr-{0}', github.event.pull_request.number) \|\| github.ref }}` | `${{ github.event_name == 'pull_request' }}` | default |
  | Event | `<stem>-${{ github.sha }}` | `false` | workflows in which any job calls a `release_workflows` entry of `rules.json` (the other jobs share its per-commit group); `event` exemptions |
  | Queue | `<stem>-${{ github.ref }}` | `false` | `queue` exemptions (deploys, publications) |

  An event-form workflow that declares the `release-commit` `workflow_dispatch` input also accepts `<stem>-${{ inputs.release-commit || github.sha }}` (see [recovery](#recovering-a-release-push-that-produced-no-run)). Update the checker pin before adopting it.

  The CI group uses the PR number for every pull request event, including `closed`, and the full ref for pushes. Org conformance also accepts `<stem>-${{ github.head_ref || github.ref }}` during the rollout. Update the checker pin before switching existing caller workflows to the new group.

  A workflow triggered only by `workflow_call` must not declare workflow-level concurrency: its callers do.
- **Shared issue forms**: [`conformance/check-issue-forms.sh`](conformance/check-issue-forms.sh) on the caller's checkout. GitHub replaces the whole organization default folder when a repository has a valid local template or `config.yml` in `.github/ISSUE_TEMPLATE`, so any repository other than `.github` fails on a file there, in `ISSUE_TEMPLATE/` or `docs/ISSUE_TEMPLATE/`, or on `ISSUE_TEMPLATE.md` (root, `docs/` or `.github/`). The `.github` repository must instead keep `bug-report.yml` (type `Bug`, label `needs-triage`), `feature-request.yml` (`Feature`, `needs-triage`), `tracking-issue.yml` (`Task`, `tracking`), `follow-up-action.yml` (`Task`, `follow-up`) as valid single-document YAML forms, and a `config.yml` with `blank_issues_enabled: true`.

Rules and scripts are read at the reusable workflow's own commit (`job.workflow_sha`): the caller's pin selects them. Add `.github/workflows/org-conformance.yml` to the caller, pinned to a github-workflows commit. It may differ from the release pins: [`release/check-workflow-pins.py`](release/check-workflow-pins.py) requires one commit only across the `release-tag`, `release-github`, `release-please`, `publish-python`, `publish-npm` and `finalize-npm` calls:

```yaml
name: Org conformance
on: [push, pull_request]
permissions:
  contents: read

concurrency:
  group: org-conformance-${{ github.event_name == 'pull_request' && format('pr-{0}', github.event.pull_request.number) || github.ref }}
  cancel-in-progress: ${{ github.event_name == 'pull_request' }}

jobs:
  org-conformance:
    uses: BehindTheMusicTree/github-workflows/.github/workflows/org-conformance.yml@<release-commit> # <release-tag>
    permissions:
      contents: read
```

The check context is `org-conformance / org-conformance`.

Responsibilities are split: org-conformance checks the **shape** of a repository's content (concurrency groups, workflow structure) and reports it in the PR that introduces the defect; `github-config` enforces **presence** (which checks a repository must have and which ones block a merge, through `required-checks.json` and rulesets), where exemptions are central and a repository cannot exempt itself.

Exemptions from the CI form are declared by the repository itself in `.github/org-conformance.json`, reviewed in the same pull request as the workflow they concern. A missing file means no exemption. Unknown keys, a missing `reason` or `form`, duplicates and stale entries (missing workflow, no `push`/`pull_request` trigger, already a release caller) are violations:

```json
{
  "concurrency": {
    "exemptions": [
      {"workflow": "deploy.yml", "form": "queue", "reason": "Serializes deployments of a ref."}
    ]
  }
}
```

`check-concurrency.sh --org` runs the same rules on the default branch of every non-archived repository (organization Enforce); `--config-only [<file>]` validates `rules.json` and an `org-conformance.json` without GitHub.

### Coverage

Enforces the organization coverage standard in one place: global lines ≥ 80 %, global branches ≥ 70 %, and ≥ 90 % of the lines a pull request changes. The test jobs of the caller upload their Cobertura XML (coverage.py `--cov-report=xml` with `branch = true`) or lcov (`vitest`/`jest` with the v8 provider) reports as artifacts named `coverage-*` and run with their own threshold disabled; this workflow merges them and applies the standard.

**Workflow file:** `.github/workflows/coverage.yml`

| Input              | Default       | Description                                                                                  |
| ------------------ | ------------- | -------------------------------------------------------------------------------------------- |
| `line`             | `80`          | Minimum global line coverage (%). A value below 80 fails the job: thresholds can only be raised. |
| `branch`           | `70`          | Minimum global branch coverage (%); at least 70.                                             |
| `patch`            | `90`          | Minimum coverage of changed lines (%); at least 90. Skipped outside pull requests.           |
| `report-artifacts` | `coverage-*`  | Artifact name pattern of the uploaded reports.                                               |
| `base-ref`         | PR base       | Branch the patch is compared with.                                                           |

The job fails when no report is found or when the reports hold no branch data. Cobertura reports only carry per-line branch counts, so reports of sharded test runs for the same code (unit and e2e, a matrix) must be combined into one report before upload (`coverage combine`, lcov merge); otherwise the branch figure is the per-line maximum and under-reports.

Report paths are resolved against the files tracked by the repository (exact path, the Cobertura `<source>` roots, or a unique suffix match), so the same file reported under several prefixes counts once. A report path that is a suffix of several tracked files, or a `.xml` file in a `coverage-*` artifact that is not a Cobertura report (invalid XML, or a root other than `<coverage>`), fails the job: emit repository-relative paths (`relative_files = true` in coverage.py) and upload only coverage reports.

On a pull request, a new non-empty file with the extension of the reported files, in a directory holding reported files, and absent from the reports fails the job, so an untested new module cannot hide from the patch figure. Test files are exempt, since coverage tools never report them: names containing `.test.` or `.spec.`, paths under `__tests__/`, `test_*.py`, `*_test.py`, `*_test.go` and `conftest.py`.

A job that `needs` a test job is skipped when that job fails, and a skipped required check counts as passed. So `coverage` is not a required check itself: the caller's single required tests check (`Tests success`) is an `if: always()` gate that `needs` the test jobs **and** `coverage`, and fails when any of them is not successful. Call `coverage` without an `if`.

```yaml
jobs:
  tests:
    # ... uploads coverage-* artifacts
  coverage:
    needs: [tests]
    uses: BehindTheMusicTree/github-workflows/.github/workflows/coverage.yml@<release-tag-or-commit>
  tests-success:
    name: Tests success
    if: always()
    needs: [tests, coverage]
    runs-on: ubuntu-latest
    steps:
      - env:
          NEEDS: ${{ toJSON(needs) }}
        run: jq -e 'all(.[]; .result == "success")' <<<"$NEEDS"
```

Require `Tests success` only; the test jobs and `coverage` are declared optional in `BehindTheMusicTree/github-config`, which fails the repository when the gate does not need a job calling this workflow. A caller with a docs-only skip uses the scoped gate (`classify` job exposing `outputs.applicable`) described in that repository's README.

### PR route

Skips the test jobs of a pull request only when every changed path is explicitly known to have no effect on them (`BehindTheMusicTree/github-config#85`). It outputs `applicable` (`true`/`false`), the scope output of the scoped `Tests success` gate.

**Workflow file:** `.github/workflows/pr-route.yml`

| Input             | Default                 | Description                                       |
| ----------------- | ----------------------- | ------------------------------------------------- |
| `rules-file`      | `.github/pr-route.json` | Rules of the caller; a second scope uses another file. |
| `runs-on`         | `ubuntu-latest`         | Runner label.                                     |

The rules file holds exactly these four arrays of non-empty strings:

```json
{
  "skip_files": ["LICENSE", ".github/workflows/release.yml"],
  "skip_prefixes": ["docs/", ".agents/"],
  "skip_suffixes": [".md"],
  "build_inputs": ["LICENSE", "packages/*/README.md"]
}
```

`build_inputs` lists files the build reads: deleting (or renaming away) one runs everything, and `*` matches within one path segment. Add a path to the rules only after checking that the routed jobs do not read it.

Rules are read from the PR base commit, so a PR that changes them is judged by the previous ones. `applicable` is `true` outside `pull_request` events, on an empty or unreadable diff, on a missing or invalid rules file (with a warning annotation), on any unlisted path and on any symlink or submodule change. It is also `true` when a changed path is the target of a tracked symlink, or inside a symlinked directory, so a file that a job reads through an unchanged link is not skipped. Chains count by their final target, a link inside a directory read through another link counts too, and links leaving the repository are ignored. A link whose own path is skippable counts only when it is a build input or a build input can lie beneath it. The rules file and the calling workflow are never skippable; another workflow file is skippable only when named in `skip_files`.

```yaml
jobs:
  route:
    uses: BehindTheMusicTree/github-workflows/.github/workflows/pr-route.yml@<release-tag-or-commit>
  tests:
    needs: [route]
    if: needs.route.outputs.applicable == 'true'
    # ...
```

### Python check

Runs `bash scripts/check.sh <target>` (`lint` or `test`) of the caller after `uv sync --locked`.

**Workflow file:** `.github/workflows/python-check.yml`

A check that pulls Docker Hub images (testcontainers, for example) sets `dockerhub-login: true` and passes the org secrets `DOCKERHUB_USERNAME` and `DOCKERHUB_TOKEN` (a read-only access token): anonymous pulls from shared runners hit Docker Hub's rate limit. The job fails before any work when the input is set and a secret is empty.

```yaml
jobs:
  pytest:
    uses: BehindTheMusicTree/github-workflows/.github/workflows/python-check.yml@<release-tag-or-commit>
    with:
      target: test
      dockerhub-login: true
    secrets:
      DOCKERHUB_USERNAME: ${{ secrets.DOCKERHUB_USERNAME }}
      DOCKERHUB_TOKEN: ${{ secrets.DOCKERHUB_TOKEN }}
```

### Actionlint

Runs [actionlint](https://github.com/rhysd/actionlint) on the caller repo. Uses `.github/actionlint.yaml` from the caller if present, so repo-specific ignore rules (e.g. for reusable workflow calls) apply.

**Workflow file:** `.github/workflows/actionlint.yml`

No inputs. Call from your repo on `push` or `pull_request`:

```yaml
jobs:
  actionlint:
    uses: BehindTheMusicTree/github-workflows/.github/workflows/actionlint.yml@main
```

### Call Redeployment Webhook

Triggers a server redeployment webhook. Validates configuration, ensures `env` is `prod` or `staging`, and POSTs to the webhook (optional JSON image overrides in body). The response body must start with **`Redeployment accepted`** (matches **`hooks.json`** from **BehindTheMusicTree/infrastructure** `generate-hooks-json.sh` for every stack).

**Workflow file:** `.github/workflows/call-redeployment-webhook.yml`

| Input          | Required | Description                                                                                                                                                                                                                                                                                                                                                                                                                                                                                               |
| -------------- | -------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `env`          | Yes      | `prod` or `staging` (lowercase)                                                                                                                                                                                                                                                                                                                                                                                                                                                                           |
| `images`       | No       | Optional JSON object of image overrides (e.g. `{"gateway_image": "user/repo:tag"}`). Default `{}`.                                                                                                                                                                                                                                                                                                                                                                                                        |
| `hook_id_base` | Yes      | Hook id for **`/hooks/<hook_id_base>-<env>`** (trimmed). **`X-Secret`** is chosen by exact match (trimmed): **`vars.BTMT_REDEPLOYMENT_HOOK_ID_BASE`** → **`BTMT_REDEPLOYMENT_WEBHOOK_SECRET_<env>`**; **`vars.TMD_ADMIN_API_REDEPLOYMENT_HOOK_ID_BASE`** → **`TMD_ADMIN_API_WEBHOOK_SECRET_<env>`**; **`vars.TMD_ADMIN_WEB_REDEPLOYMENT_HOOK_ID_BASE`** → **`TMD_ADMIN_WEB_WEBHOOK_SECRET_<env>`**; otherwise the workflow fails (no fallback). Use distinct hook id bases for each app on the same repo. |

### Set Image Tags On Server

Writes one pooled stack/env image-tags manifest on the server (atomic `*.new` then `mv -f`). Use this instead of per-service `set-image-tag-on-server` calls so API/DB/AFP tags are updated in one operation.

**Workflow file:** `.github/workflows/set-image-tags-on-server.yml`

| Input         | Required | Description                                               |
| ------------- | -------- | --------------------------------------------------------- |
| `env`         | Yes      | `prod` or `staging`                                       |
| `stack`       | Yes      | Stack key in filename (e.g. `btmt`, `tmd-admin`)          |
| `tags`        | Yes      | Multiline `KEY=VALUE` lines (e.g. `HTMT_API_TAG=staging`) |
| `release_id`  | No       | Optional release id metadata (`RELEASE_ID=`)              |
| `release_sha` | No       | Optional git SHA metadata (`RELEASE_SHA=`)                |

Required caller config: `vars.DEPLOY_SSH_HOST`, `vars.IMAGE_TAGS_POOL_DIR` (e.g. `/srv/btmt/image-tags`), `secrets.SERVER_DEPLOY_USERNAME`, `secrets.SERVER_DEPLOY_SSH_PRIVATE_KEY`.

### Trigger Coolify Deploy

App-agnostic composite action: trigger a Coolify application deploy via API, poll it to a terminal status (`finished`/`failed`/`cancelled-by-user`), and optionally HTTP health-check it before returning. Use this to enforce cross-application deploy ordering (e.g. deploy an API before its dependent web app) instead of relying on Coolify's native, unordered git-push auto-deploy — most useful on single-build-slot Coolify instances where two order-dependent builds triggered independently can otherwise deadlock or race.

**Action path:** `.github/actions/trigger-coolify-deploy`

| Input                             | Required | Description                                                                                                          |
| ---------------------------------- | -------- | ---------------------------------------------------------------------------------------------------------------------- |
| `app_name`                         | Yes      | Coolify application name (e.g. `tmd-admin-api`)                                                                      |
| `coolify_environment`              | Yes      | Coolify environment name (`production` or `staging`)                                                                |
| `coolify_subdomain`                | Yes      | Coolify subdomain (e.g. `coolify`)                                                                                   |
| `domain`                           | Yes      | Base domain (e.g. `example.com`)                                                                                     |
| `coolify_api_token`                | Yes      | Coolify API token (composite actions have no `secrets:` block — pass via `with:`)                                     |
| `pr_number`                        | No       | PR number to target a PR-preview deployment instead of the regular one                                              |
| `force`                            | No       | Force a fresh deploy even if the commit is already deployed. Default `false`                                        |
| `poll_timeout_seconds`             | No       | Max seconds to wait for the deployment (and health check, if any) to finish. Default `1800` |
| `poll_interval_seconds`            | No       | Seconds between deployment/health-check polls. Default `15`                                                         |
| `preview_not_found_timeout_seconds`| No       | Max seconds to retry a PR-preview deploy trigger while Coolify hasn't created the preview yet. Default `180`         |
| `health_check_path`                | No       | Path (e.g. `/health`) to poll for HTTP 200 after the deployment finishes                                            |
| `health_check_base_url_override`   | No       | Base URL to health-check instead of the app's own fqdn. Required when both `pr_number` and `health_check_path` are set (Coolify's API doesn't expose a preview's fqdn) |
| `health_check_origin_ip`           | No       | Origin server IP to `curl --resolve` the health check directly to, bypassing any reverse proxy in front of the hostname. Needed for Cloudflare-proxied hostnames: Bot Fight Mode 403s GitHub Actions runner IPs on any proxied hostname and runs outside the Ruleset Engine, so no Custom Rule can exempt it |
| `stale_deployment_after_seconds`  | No       | Before triggering, cancel this app's (or PR preview's) deployments queued/in-progress longer than this, and force-stop the stale build over SSH when `server_host` is set. Must exceed every caller's `poll_timeout_seconds` for the app. Default `3600` |
| `discord_webhook_url`              | No       | Discord webhook to alert when the action fails or its job is cancelled (trigger error, deploy failure, poll timeout, job `timeout-minutes`) |

```yaml
- name: Trigger tmd-admin-api deploy
  uses: BehindTheMusicTree/github-workflows/.github/actions/trigger-coolify-deploy@v4.2.0
  with:
    app_name: tmd-admin-api
    coolify_environment: staging
    coolify_subdomain: ${{ vars.COOLIFY_API_SUBDOMAIN }}
    domain: ${{ vars.DOMAIN_NAME }}
    coolify_api_token: ${{ secrets.COOLIFY_API_TOKEN }}
    health_check_path: /health
    health_check_origin_ip: ${{ vars.APP_ORIGIN_IP }} # bypass Cloudflare proxy (Bot Fight Mode 403s CI runners)
```

### Run Coolify One-off Command

App-agnostic composite action: run a one-off command (typically database migrations) in a throwaway container on the Coolify host, from a given image, with the app's current Coolify runtime env (read from the Coolify API, so a release that adds an env var migrates with it) and the network of its running container. Use it as a release phase _before_ `trigger-coolify-deploy`, so a slow migration is not bound by Coolify's healthcheck window and can't roll the deploy back. The container's output streams into the job log and its exit code becomes the step's result.

**Action path:** `.github/actions/run-coolify-oneshot`

| Input                           | Required | Description                                                                                          |
| -------------------------------- | -------- | ------------------------------------------------------------------------------------------------------ |
| `app_name`                       | Yes      | Coolify application supplying the env (Coolify API) and network (its single running container) (e.g. `gtmt-api`) |
| `coolify_environment`            | Yes      | Coolify environment name (`production` or `staging`)                                                 |
| `coolify_subdomain`              | Yes      | Coolify API subdomain (e.g. `coolify`)                                                               |
| `domain`                         | Yes      | Base domain (e.g. `example.com`)                                                                     |
| `coolify_api_token`              | Yes      | Coolify API token allowed to read env values                                                         |
| `image`                          | Yes      | Image to run, ideally pinned by digest (`ghcr.io/org/app@sha256:...`)                                |
| `command`                        | Yes      | Command to run, split on whitespace (no quoting support)                                             |
| `server_host`                    | Yes      | VPS host to SSH into                                                                                 |
| `server_deploy_username`         | Yes      | SSH username (must be able to run `docker`)                                                          |
| `server_deploy_ssh_private_key`  | Yes      | SSH private key for `server_host`                                                                    |
| `timeout_minutes`                | No       | Max minutes before the command is stopped and the action fails. Default `60`                         |
| `discord_webhook_url`            | No       | Discord webhook to alert when the command fails, times out or the job is cancelled                   |
| `pipeline_lock`                  | No       | `true` to bind-mount the host deploy pipeline lock read-only at `/run/deploy-pipeline.lock`. Default `false` |
| `migration_state`                | No       | `true` to bind-mount the host Grow migration state read-write at `/run/deploy-migration.state`. Requires `pipeline_lock: 'true'`. Default `false` |

With `pipeline_lock: true`, the host must provide `~/.deploy-locks/pipeline` for the SSH user: a symlink to the shared lock file, provisioned by the host infrastructure. The action mounts the resolved file and fails before running anything if the symlink is missing, is not a symlink or does not resolve to a regular file.

With `migration_state: true`, the host must provide `~/.deploy-locks/grow-migration.state` for the SSH user: a deploy-owned regular file, mode `0600`, one link, not a symlink. The action never creates or replaces it (the command decides idle or active under the lock). A missing or non-conforming file fails before anything runs.

Output `deferred`: with `pipeline_lock: true`, exit code `75` means the lock was held: the command did not run, the step succeeds and `deferred` is `'true'`, so the caller retries later. Any other failure, including `75` with `pipeline_lock: false`, fails the step. The container must exit `75` only for lock contention.

Fails fast if any runtime env var is multiline (not expressible in `--env-file`), or unless exactly one non-preview container matches `app_name`/`coolify_environment`. With `pipeline_lock: false`, any earlier one-off container for the same app/environment is removed first, so rely on the caller's concurrency group to serialize runs. With `pipeline_lock: true`, that removal is skipped: an earlier one-off still holding the lock keeps it, and the lock arbitrates.

```yaml
- name: Run migrations
  uses: BehindTheMusicTree/github-workflows/.github/actions/run-coolify-oneshot@v4.6.0
  with:
    app_name: gtmt-api
    coolify_environment: production
    coolify_subdomain: ${{ vars.COOLIFY_API_SUBDOMAIN }}
    domain: ${{ vars.DOMAIN_NAME }}
    coolify_api_token: ${{ secrets.COOLIFY_API_TOKEN }}
    image: ghcr.io/behindthemusictree/gtmt-api@${{ needs.build.outputs.digest }}
    command: python3 manage.py migrate --no-input
    server_host: ${{ vars.DEPLOY_SSH_HOST }}
    server_deploy_username: ${{ secrets.SERVER_DEPLOY_USERNAME }}
    server_deploy_ssh_private_key: ${{ secrets.SERVER_DEPLOY_SSH_PRIVATE_KEY }}
```

### Check API Version

App-agnostic composite action: fail unless an API's health endpoint reports a version at or above a required minimum. Use it to stop a frontend release from shipping ahead of the API release it depends on. It fails on an unreachable endpoint, a missing or malformed `version`, or a version below the minimum.

**Action path:** `.github/actions/check-api-version`

| Input         | Required | Description                                                                 |
| ------------- | -------- | --------------------------------------------------------------------------- |
| `health_url`  | Yes      | Health endpoint returning JSON with a top-level semver `version`            |
| `min_version` | Yes      | Minimum acceptable API version, `X.Y.Z`                                     |
| `origin_ip`   | No       | Connect to this origin IP using the HTTPS URL's hostname and TLS verification |

When set, `origin_ip` selects the destination explicitly; the action never retries through another route after a failure.

```yaml
- uses: BehindTheMusicTree/github-workflows/.github/actions/check-api-version@v4.7.0
  with:
    health_url: https://grow-api.${{ vars.DOMAIN_NAME }}/health/
    min_version: 14.5.0
```

### Check API Contract

App-agnostic composite action: fail unless the API at `health_url` reports the client's grow API source commit, or a commit that contains it and has no breaking OpenAPI change against it. The health endpoint must return a 40-character `commit`; a `null` or missing commit fails. The OpenAPI documents are read from the API repository at both commits and compared with `oasdiff breaking --fail-on ERR` (pinned to oasdiff 1.46.0, checksum verified).

**Action path:** `.github/actions/check-api-contract`

**Platform:** Linux x86_64 runners only (oasdiff is pinned for that platform).

| Input            | Required | Description                                                                                  |
| ---------------- | -------- | -------------------------------------------------------------------------------------------- |
| `health_url`     | Yes      | Health endpoint returning JSON with a top-level 40-character `commit`                        |
| `source_commit`  | Yes      | API commit the client was generated from (40-character lowercase SHA)                        |
| `github_token`   | Yes      | Token that reads the API repository (the workflow `github.token` works for a public repository) |
| `repository`     | No       | API repository, `owner/name` (default `BehindTheMusicTree/grow-the-music-tree-api`)          |
| `openapi_path`   | No       | OpenAPI document path in the repository (default `openapi.yaml`)                             |
| `origin_ip`      | No       | Connect to this origin IP using the HTTPS URL's hostname and TLS verification                |
| `github_api_url` | No       | GitHub REST API base URL (default `https://api.github.com`)                                  |
| `raw_base_url`   | No       | Base URL serving raw repository files (default `https://raw.githubusercontent.com`)          |

The action installs oasdiff itself; the calling job needs no extra setup.

```yaml
- uses: BehindTheMusicTree/github-workflows/.github/actions/check-api-contract@vX.Y.Z
  with:
    health_url: https://grow-api-staging.${{ vars.DOMAIN_NAME }}/health/
    source_commit: ${{ steps.client.outputs.grow_api_source }}
    github_token: ${{ github.token }}
```

### Deploy App Env File

Uploads compose env files to `pool/compose/<app_name>/` on the server. Caller must upload an artifact (e.g. `app-env-files`) containing env files. Use **non-dotfile names** in the artifact (e.g. `env_api`, `env_gtmt_front`) so `upload-artifact` includes them; this workflow renames them to dotfiles (e.g. `.env_api`) before uploading.

**Workflow file:** `.github/workflows/deploy-app-env-file.yml`

| Input           | Required | Description                                               |
| --------------- | -------- | --------------------------------------------------------- |
| `env`           | Yes      | `prod` or `staging` (lowercase)                           |
| `app_name`      | Yes      | Subdir under pool/compose (e.g. `htmt-api`, `gtmt-front`) |
| `artifact_name` | No       | Artifact name; default `app-env-files`                    |

### Deploy Nginx Env Fragment

Uploads a single nginx env fragment to `pool/nginx/<app_name>.env`. Caller must upload an artifact (e.g. `nginx-env-fragment`) containing exactly one file.

**Workflow file:** `.github/workflows/deploy-nginx-env-fragment.yml`

| Input           | Required | Description                                         |
| --------------- | -------- | --------------------------------------------------- |
| `env`           | Yes      | `prod` or `staging` (lowercase)                     |
| `app_name`      | Yes      | Fragment is uploaded as `pool/nginx/<app_name>.env` |
| `artifact_name` | No       | Artifact name; default `nginx-env-fragment`         |

### Deploy Partial Docker Compose

Uploads partial docker-compose files to the server compose dir. Before upload, adds suffix `-<env>` to every `container_name` in the compose files (e.g. `gtmt-front` → `gtmt-front-staging`). Caller must upload an artifact (e.g. `compose-parts`) containing the partial YAML file(s).

**Workflow file:** `.github/workflows/deploy-docker-compose-part.yml`

| Input           | Required | Description                            |
| --------------- | -------- | -------------------------------------- |
| `env`           | Yes      | `prod` or `staging` (lowercase)        |
| `app_version`   | No       | For logging only                       |
| `artifact_name` | No       | Artifact name; default `compose-parts` |

## Usage

### Call Redeployment Webhook

```yaml
jobs:
  call-redeployment-webhook:
    name: Call Redeployment Webhook
    uses: BehindTheMusicTree/github-workflows/.github/workflows/call-redeployment-webhook.yml@main
    with:
      env: "staging" # or "prod"
      hook_id_base: ${{ vars.BTMT_REDEPLOYMENT_HOOK_ID_BASE }}
      images: "{}" # optional: {"gateway_image": "user/repo:tag"}
    secrets: inherit
```

**BTMT main stack** (e.g. hear-the-music-tree-api): pass **`hook_id_base: ${{ vars.BTMT_REDEPLOYMENT_HOOK_ID_BASE }}`** — same base string as in **`hooks.json`** on the server (from **BehindTheMusicTree/infrastructure** Server setup / Ansible).

**the-music-deck-admin**: pass **`hook_id_base: ${{ vars.TMD_ADMIN_API_REDEPLOYMENT_HOOK_ID_BASE }}`** for the admin **API** hook or **`hook_id_base: ${{ vars.TMD_ADMIN_WEB_REDEPLOYMENT_HOOK_ID_BASE }}`** for the admin **web** hook (must match infra); **`call-redeployment-webhook`** selects **`X-Secret`** by exact 3-way match (BTMT / TMD admin API / TMD admin web) and fails on unknown bases (no fallback).

**Infrastructure (two stacks):** **BehindTheMusicTree/infrastructure** `server-setup` runs two jobs with **`secrets: inherit`**: BTMT uses **`hook_id_base: ${{ vars.BTMT_REDEPLOYMENT_HOOK_ID_BASE }}`**; **The Music Deck admin** uses **`hook_id_base: ${{ vars.TMD_ADMIN_API_REDEPLOYMENT_HOOK_ID_BASE }}`** when that variable is set.

With dependencies (e.g. after build):

```yaml
jobs:
  build-and-push:
    name: Build and Push
    runs-on: ubuntu-latest
    steps:
      - name: Build
        run: echo "Building..."

  call-redeployment-webhook:
    name: Call Redeployment Webhook
    needs: [build-and-push]
    uses: BehindTheMusicTree/github-workflows/.github/workflows/call-redeployment-webhook.yml@main
    with:
      env: "staging"
      hook_id_base: ${{ vars.BTMT_REDEPLOYMENT_HOOK_ID_BASE }}
    secrets: inherit
```

### Deploy workflows (caller examples)

Deploy callers are not shipped as example files. Caller pattern: one **prepare** job uploads artifacts (use non-dotfile names for app env files); separate jobs with `needs: [prepare]` call each reusable with `secrets: inherit`. Deploy workflows run in the **caller’s** context and need the vars/secrets listed below.

## Required Configuration

This repo only contains workflow definitions. Each repository that **calls** these workflows must configure the required secrets and variables in GitHub (repository or organization) under the environment used (`staging` or `prod`).

### Webhook (call-redeployment-webhook)

| Type     | Name                                       | Description                                                                                       |
| -------- | ------------------------------------------ | ------------------------------------------------------------------------------------------------- |
| Variable | `REDEPLOYMENT_WEBHOOK_HOST`                | VPS IP or hostname for webhook URL (use when main domain points elsewhere, e.g. Vercel)           |
| Variable | `BTMT_REDEPLOYMENT_HOOK_ID_BASE`           | Base hook id; URL path is `/hooks/<BTMT_REDEPLOYMENT_HOOK_ID_BASE>-<env>` (e.g. `myhook-staging`) |
| Secret   | `REDEPLOYMENT_WEBHOOK_PORT`                | Port the webhook service listens on                                                               |
| Secret   | `BTMT_REDEPLOYMENT_WEBHOOK_SECRET_STAGING` | Webhook secret for BTMT env `staging` (X-Secret header)                                           |
| Secret   | `BTMT_REDEPLOYMENT_WEBHOOK_SECRET_PROD`    | Webhook secret for BTMT env `prod`                                                                |

When **`hook_id_base`** equals **`TMD_ADMIN_API_REDEPLOYMENT_HOOK_ID_BASE`** (repository variable, trimmed), **`X-Secret`** uses **`TMD_ADMIN_API_WEBHOOK_SECRET_PROD`** / **`TMD_ADMIN_API_WEBHOOK_SECRET_STAGING`**. When **`hook_id_base`** equals **`TMD_ADMIN_WEB_REDEPLOYMENT_HOOK_ID_BASE`**, **`X-Secret`** uses **`TMD_ADMIN_WEB_WEBHOOK_SECRET_PROD`** / **`TMD_ADMIN_WEB_WEBHOOK_SECRET_STAGING`**. Any other `hook_id_base` fails fast (no fallback). **`REDEPLOYMENT_WEBHOOK_PORT`** is always required.

## Setup Instructions

1. **Configure secrets and variables** in the repo (or org) that calls the workflows: **Settings** → **Environments** → create or select `staging` / `prod` and add the required entries from [Required Configuration](#required-configuration).
2. **Add workflow calls** to your workflow file (see [Usage](#usage)). For deploy flows, copy and adapt a caller from `examples/`.
3. **Verify access**: Public repos can use these reusables as-is; private repos require the org to allow reusable workflows from private repos.

## Workflow Behavior

### Call Redeployment Webhook

1. **Validate env**: Ensures `env` is `prod` or `staging`.
2. **Check required config**: Validates webhook-related secrets and variables for that env.
3. **Call webhook**: POSTs to the webhook URL (optional JSON body for image overrides).
4. **Validate response**: Fails if the response body does not start with **`expected_response_prefix`** (default `Redeploying BTMT ecosystem`).

### Expected Webhook Response

- **Status code**: `200 OK`
- **Response body**: Must start with the configured prefix:
  - **BTMT** (default): `Redeploying BTMT ecosystem` (e.g. `Redeploying BTMT ecosystem (staging)`).
  - **The Music Deck admin**: pass `expected_response_prefix: "Redeploying The Music Deck admin"` (matches e.g. `Redeploying The Music Deck admin (prod)`).

### Error Handling

The webhook workflow fails with clear errors if:

- `env` is not `prod` or `staging`
- Required secrets/variables are missing
- Webhook is unreachable (e.g. connection refused)
- Response does not start with **`Redeployment accepted`** (regenerate **`hooks.json`** on the server after infra upgrades) or hook not found (404)

## Webhook Endpoint

The workflow builds the URL using **REDEPLOYMENT_WEBHOOK_HOST** (the webhook runs on the VPS; use VPS IP when the main domain points elsewhere, e.g. Vercel):

```
http://<REDEPLOYMENT_WEBHOOK_HOST>:<REDEPLOYMENT_WEBHOOK_PORT>/hooks/<BTMT_REDEPLOYMENT_HOOK_ID_BASE>-<env>
```

Example: `REDEPLOYMENT_WEBHOOK_HOST=203.0.113.10`, `REDEPLOYMENT_WEBHOOK_PORT=9000`, `BTMT_REDEPLOYMENT_HOOK_ID_BASE=btmt-redeploy`, `env=staging`

→ `http://203.0.113.10:9000/hooks/btmt-redeploy-staging`

Manual check (use the secret for the env you target):

```bash
curl -v -X POST -H "Content-Type: application/json" -H "X-Secret: YOUR_SECRET" -d '{}' --max-time 15 \
  http://<REDEPLOYMENT_WEBHOOK_HOST>:9000/hooks/btmt-redeploy-staging
```

## Troubleshooting

### "Workflow was not found" Error

- Ensure the repository is public (or your organization allows private repo access)
- Verify the workflow file exists on the `main` branch
- Check that the repository path is correct

### "Missing required config" / invalid `env` Error

- Set all required secrets and variables for the environment you use (`staging` or `prod`)
- Use `BTMT_REDEPLOYMENT_WEBHOOK_SECRET_STAGING` and `BTMT_REDEPLOYMENT_WEBHOOK_SECRET_PROD` (not a single combined secret name)
- Ensure `BTMT_REDEPLOYMENT_HOOK_ID_BASE` is set; the hook path is `<BTMT_REDEPLOYMENT_HOOK_ID_BASE>-<env>`

### "Webhook call failed" / "Connection refused" Error

- Ensure the webhook service is running on the server: `systemctl status webhook`
- Check port and firewall; `REDEPLOYMENT_WEBHOOK_PORT` must match the server
- In `hooks.json`, the hook id must be `<BTMT_REDEPLOYMENT_HOOK_ID_BASE>-<env>` (e.g. `btmt-redeploy-staging`)
- Verify the X-Secret header matches the secret for that env (`BTMT_REDEPLOYMENT_WEBHOOK_SECRET_STAGING` or `_PROD`)

### "Artifact not found" when calling deploy workflows from another repo

- Artifacts are created in the caller’s run; reusables in another repo may not see them. Use a **single combined artifact** (e.g. one `app-env-files` with all env files) and consider inlining the deploy job in the caller if the reusable still can’t download it.
- Use **non-dotfile names** in app-env artifacts (e.g. `env_api` not `.env_api`) so `upload-artifact` includes the files; the deploy-app-env-file workflow renames them to dotfiles on the server.

## Contributing

This repository contains reusable workflows for the BehindTheMusicTree organization.

For detailed contribution guidelines, including development workflow, branching strategy, and pull request process, see [CONTRIBUTING.md](CONTRIBUTING.md).

Quick start:

1. Create a feature branch
2. Make your changes
3. Test the workflow in a calling repository
4. Submit a pull request

## Changelog

See [CHANGELOG.md](CHANGELOG.md) for a detailed history of changes, including version history, new features, bug fixes, and improvements.

## License

[Specify your license here]

## Release validation and tagging

The reusable [release-tag workflow](.github/workflows/release-tag.yml) validates a push to `main` and creates an annotated tag on that event's exact commit. It does not build packages, create GitHub Releases, or deploy. Publishers keep their own permissions; `publish-python.yml` runs in the same main-push run, after this workflow (see [Python publication](#python-publication)).

An adopter commits `.github/release-policy.json` using the [schema](release/release-policy.schema.json) and [example policy](examples/release-policy.json). The contract declares one canonical version, all mirrors, a tag prefix, a changelog and expected publication outputs. JSON and TOML sources use dot-separated keys; text files contain a version. Versions must be stable SemVer without leading zeroes. The validator enforces repository-relative paths and rejects duplicate sources. The changelog must contain exactly one `## [VERSION]` section with content beyond headings and HTML comments. The heading may carry a compare link directly after the bracket (`## [1.2.0](https://…) (2026-11-19)`, the release-please format) or a free-text suffix. For a first release without a previous tag, release-please writes the bare form `## 1.2.0 (2026-11-19)`, which is accepted too.

A repository releasing several independent components (for example `v*` and `graph-v*`) commits one policy file per component and passes `release-policy-path` to one `release-tag.yml` job per policy; GitHub-only publishers take the same input. The path defaults to `.github/release-policy.json`, and `release/github-release.py` reads it from `RELEASE_POLICY_PATH` with the same default.

Use the [caller example](examples/release-tag.yml), replacing its placeholder with a full **merged and reviewed commit SHA**. Every `uses:` of `release-tag.yml`, `release-github.yml`, `release-please.yml`, `publish-python.yml`, `publish-npm.yml` or `finalize-npm.yml` from this repository in the adopter's `.github/workflows/` must carry that same SHA: the validation job fails, before any tag exists, when one differs. Align pins in a single PR; a bump of the pin is a release-workflow change like any other. Configure `RELEASE_APP_ID` and the explicitly named `RELEASE_APP_PRIVATE_KEY` secret. Install the App on the adopting repository with Contents write permission; select only adopting repositories for organization secrets. Do not pass registry credentials or `secrets: inherit`.

Before enabling a caller, configure separate tag rulesets: creation permits the release App; update/deletion protection has no App bypass. The App must have no bypass of `main` protection. PR checks must cover the version and publisher changes before merge. If a repository also requires checks after merge, add those jobs in the caller's push workflow and make the reusable-workflow job depend on their successful completion with `needs`. Those checks must operate on `inputs.release-commit || github.sha` (they must check out that ref, so that a [recovery dispatch](#recovering-a-release-push-that-produced-no-run) checks the release commit; `python-check.yml` takes it as its `ref` input), including reruns after a later push; a check of the latest branch tip is insufficient.

Activation and changes to the contract must land in a separate push from a version bump. Activation validates the current version, mirrors and changelog but never tags it, including an existing version with no tag. A subsequent push with no bump also produces no tag. For an established contract, a bump must increase the version and leave the policy unchanged; all mirrors and its changelog section must match. The version comparison uses the push's before/after commits, never the current branch tip. Force pushes and newly created branch events fail closed.

This repository uses [Release Please](#release-preparation-with-release-please) to prepare changes to its `VERSION` and changelog. Its pinned release workflow tags and publishes GitHub Releases. For consumers that still prepare releases with the legacy script, `.github/scripts/release.sh major|minor|patch` prepares a commit on a feature branch. The script refuses once `release-please-config.json` exists. Its legacy `publish` command is available only to repositories without `.github/release-policy.json`.

Validation runs without App secrets and checks ancestry against fetched `origin/main`. A separate runner checks out only this repository's shared implementation at an immutable SHA, checks configuration, then requests an App token scoped to the caller repository and Contents write. The App-token action revokes it in its post step. No caller script or build runs in that job. The helper checkouts use `job.workflow_sha`, the commit of this reusable workflow that the caller pinned, after a guard step requires a 40-hex SHA and `job.workflow_repository` equal to `BehindTheMusicTree/github-workflows`. Scripts therefore always match the reviewed workflow and a Python change needs no second self-pin; each caller still pins the outer workflow independently.

Each run creates an annotated tag object, then atomically creates its ref, checking both write responses. Verification then re-reads the tag with backoff (about 23 seconds) because GitHub reads can briefly return 404 after a write; a mismatch fails immediately, and a tag still unreadable afterwards fails with a hint to rerun the job, which then reports an existing tag. An existing lightweight or annotated tag that dereferences to the same commit is a successful retry; a tag on another commit fails. Concurrent creation is accepted only after resolving the winner to the same SHA. API failures propagate. There is no global concurrency group that can discard a pending bump. A failed API response after ref creation can be retried with the same push event; never move a tag or bump again to recover.

`outputs` records the publisher contract; this tagger does not assert that those artifacts are published. For a partial publication, rerun the existing tag publisher after checking each required artifact. In a multi-package project the publisher must skip an already published identical version and distinguish registry errors from an absent package. GitHub Release creation must have one owner and wait for every required package. Do not replace a missing publisher run with an arbitrary workflow dispatch; the tagger's [validated recovery dispatch](#recovering-a-release-push-that-produced-no-run) is the one supported way to replay a missing release run.

Run `python3 -m unittest discover -s release -p 'test_*.py'`, `bash .github/scripts/tests/release.sh`, `shellcheck .github/scripts/release.sh .github/scripts/tests/release.sh`, and `actionlint`. Tests simulate tagging and API errors without credentials or remote writes. Python 3.11+ is required. Repository-specific publisher recovery and a live App run are adoption checks, beyond the local foundation tests.

### GitHub-only publisher and package recovery

**GitHub-only policies are published by `release-tag.yml` itself.** After the tag job, a `publish` job (same pinned commit) validates the tag and creates the GitHub Release when the policy declares `github_release: true` and no `packages`. A separate tag-triggered `publish.yml` is then unnecessary and should be deleted: it re-validated the changelog with its own pin, so a pin older than the tagging one could reject a tag that was already immutable (`exactly one versioned changelog section required`) with no way to recover. The caller job needs `permissions: contents: write` (GitHub checks it statically, even for policies that skip publication). When the push run exists, recovery is "Re-run failed jobs" on it, which keeps the same pin and treats an existing tag or release as success; when GitHub created no run, use the [recovery dispatch](#recovering-a-release-push-that-produced-no-run). Package policies keep their own publisher.

### Recovering a release push that produced no run

A release tag only exists if a push run saw the release commit. If GitHub created no run for that push (for example during an Actions outage), there is nothing to re-run, the tag rulesets forbid a manual tag, and release-please fails reconciliation on the merged release PR, printing the command to run. Dispatch the caller workflow on `main` with the full SHA of the release commit:

```sh
gh workflow run <caller>.yml --ref main -f release-commit=<sha>
```

The run replays the lost push: it validates the range `parent..commit` with the same release policies, using the workflow pins of `main`'s head, then tags and publishes that commit. It is idempotent: an existing tag or GitHub Release on the same commit counts as success, and a commit without a version bump releases nothing. The commit must have exactly one parent and be on the first-parent history of `main`, as every squash merge is. The caller needs the `workflow_dispatch` trigger and the concurrency group shown in the [examples](examples/release-please.yml).

GitHub can refuse the tag or the GitHub Release (HTTP 403, `Resource not accessible by integration`) when the release commit's `.github/workflows/` matches no branch tip, because `GITHUB_TOKEN` never holds the `workflows` permission and the release App is not granted it ([reported behaviour](https://github.com/mihazs/lazysh/pull/1196) for `GITHUB_TOKEN`, expected for the App too; not in GitHub's documentation). This happens when a workflow changed on `main` after the release commit. Push a temporary branch at that commit with your own credentials (`git push origin <sha>:refs/heads/recover-release`), dispatch again, then delete the branch.

The dispatch runs the reusable workflows pinned on `main`'s head, so a caller that had not adopted the trigger before the lost push must adopt it first: merge the pin bump with the trigger and the group (a `chore:` PR, whose own push run still fails reconciliation), then dispatch. Adopt it ahead of any outage. Once the recovered tag exists, re-run the failed jobs of the latest push run so release-please reconciles and opens the next release PR.

PyPI publish attestations of a recovered package name the dispatched run's commit (`main`'s head) as their source digest, not the tagged commit: the digest comes from the run's OIDC `sha` claim ([Fulcio](https://github.com/sigstore/fulcio/blob/main/docs/oid-info.md)). The files themselves are built from the tagged commit.

**Deprecated:** `release-github.yml`, and the pattern of a tag-push workflow that calls it, remain only for callers not yet migrated (currently `the-music-tree-pipelines`, `hear-the-music-tree-api` and `python-project-standards`); its pin must equal the tagging pin. New adopters use the [release-please callers](examples/release-please.yml). Removal is planned for a future major version, once those callers have migrated.

Repositories whose policy declares `github_release: true` and an empty `packages` list can
call `.github/workflows/release-github.yml` from their tag workflow. Pin the caller to a full
merged SHA, grant `contents: write`, and keep repository-specific validation jobs before it
with `needs`. The publisher checks the exact dereferenced tag, main ancestry, canonical
version, mirrors and populated changelog, then uses the ordinary workflow token to create
one stable GitHub Release. It never creates the release tag. API errors fail; only a 404
means absent. A concurrent 422 is accepted only after reading a published stable release.

A package publisher keeps its current workflow file and OIDC identity. After checking out
this foundation at an immutable SHA, it can run `release/github-release.py notes OUTPUT`
from its own checkout to validate provenance and extract notes before publishing packages.
A repository with a non-default policy must set `RELEASE_POLICY_PATH` for that command; otherwise it reads `.github/release-policy.json` and fails on the tag mismatch.
Its existing GitHub Release owner publishes those notes after every required artifact
succeeds. `release/github-release.py publish` refuses a policy listing packages unless
`--npm-manifest` makes it verify the npm registry first, so it cannot bypass that ordering. Neither entry point receives the release App key.

npm publishers use the [npm publication](#npm-publication) workflows. A publisher not yet
migrated can invoke `node PATH/TO/foundation/release/npm-artifact.cjs PACKAGE VERSION
ARCHIVE` in a step with an `id`, then publish only when `steps.ID.outputs.exists != 'true'`.
The helper uses npmjs.org, requires stable SemVer, and accepts an existing artifact only
when its name, version and SHA-512 archive integrity match. Every HTTP error except 404,
invalid JSON and network failures stop the job. It reads once, before publication, so it
does not prove that a published version is visible. A changed build environment or
non-reproducible archive may require investigation; an existing version alone is never
treated as success.

## Release preparation with release-please

[`release-please.yml`](.github/workflows/release-please.yml) only *prepares* releases: it opens and updates a release PR (version, `CHANGELOG.md`, manifest) from the conventional commits merged to `main`. It never tags and never publishes. Merging the release PR is an ordinary release push, validated by the release policies and tagged by `release-tag.yml`; publication of a GitHub-only policy happens in the same run, and a package publisher (`publish-python.yml`) runs in that same push run, after the tagging job, with `needs` on its tag output.

Two Apps keep the duties apart: the tag App (`RELEASE_APP_ID`, Contents write, sole bypass of the tag-creation ruleset) and a preparation App (`RELEASE_PR_APP_ID` and the `RELEASE_PR_APP_PRIVATE_KEY` secret: Contents, Pull requests and Issues write, **no** ruleset bypass). Both are declared in `github-config`; an org admin creates and installs the preparation App. The tag rulesets must cover the prefix of every policy (for example `graph-v*`).

Each run first reconciles merged release PRs. `skip-github-release` leaves them labelled `autorelease: pending`, and release-please aborts every later run while one exists. [`release/reconcile-release-prs.py`](release/reconcile-release-prs.py) verifies, for each such merged PR, that it was squash merged into a single parent commit, that the release policies see a release on it, and that each expected tag exists on that exact commit, and that any GitHub Release declared by policy has been published. It then adds `autorelease: tagged` and removes `autorelease: pending`. Reconciliation fails if these checks fail. If a tag or GitHub Release is missing, let the release run finish or retry its failed jobs first; if the release push produced no run at all, [dispatch the recovery](#recovering-a-release-push-that-produced-no-run). A later push to `main` may reach reconciliation while the preceding release is still publishing. The pending label prevents it from advancing the next release. Before adopting, relabel any stale merged release PR still carrying `autorelease: pending` (for example one merged before adoption or without a squash): reconciliation fails closed on it until it is handled by hand.

Adopting:

1. Commit `release-please-config.json` and `.release-please-manifest.json` ([config](examples/release-please-config.json), [manifest](examples/.release-please-manifest.json)) with the manifest at the current versions, and one release policy per component ([root](examples/release-policy.json), [graph](examples/graph-release-policy.json)). The `.` package uses `simple` with `version-file`, `include-component-in-tag: false` and `exclude-paths` for the other components.
2. Remove the `## [Unreleased]` section from each changelog: release-please inserts its section above it, which would leave the entries stranded below.
3. Replace the `release-tag.yml` caller by the [combined caller](examples/release-please.yml): one tagging job per policy, then `release-please` with `needs` on all of them, so tags exist before reconciliation. Keep its `workflow_dispatch` trigger with the `release-commit` input and its concurrency group `<stem>-${{ inputs.release-commit || github.sha }}`. Pin every `uses` (including any remaining publisher) to the same merged commit SHA; `release-tag.yml` enforces it. When one component is a published Python package that another component installs from PyPI, use the [published-package variant](examples/release-please-python.yml) instead.
4. Install the preparation App on the repository and set `RELEASE_PR_APP_ID` and `RELEASE_PR_APP_PRIVATE_KEY`.
5. Use squash merges with the PR title as the commit title, and conventional PR titles (`feat:`, `fix:`, `feat!:`): release-please ignores a non-conventional squash title. Merge the release PR with its title unchanged.

Release-please is the only way to prepare releases in an adopting repository: `.github/scripts/release.sh` refuses to run once `release-please-config.json` exists. The changelog is generated; edit the release PR's changelog when its wording needs a change, and do not edit `CHANGELOG.md` in feature PRs. Run `python3 -m unittest discover -s release -p 'test_*.py'` for the tests.

### Conventional PR titles

[`pr-title.yml`](.github/workflows/pr-title.yml) fails a pull request whose title is not a conventional commit subject (`feat:`, `fix:`, `feat!:`, optional scope; types from the `types` input, subject not starting uppercase). It is the check that makes squash merges safe for release-please: the PR title becomes the commit on `main`, hence the version bump. Use the [caller example](examples/pr-title.yml) as a workflow of its own (the `edited` trigger must not rerun the tests) and require the check `<caller job> / check` (`pr-title / check` in the example) in the branch ruleset. The caller must grant `pull-requests: read`.

### Auto-merging release PRs

With `auto-merge: true`, `release-please.yml` arms squash auto-merge on every open release PR (label `autorelease: pending`) through [`release/arm-release-pr-auto-merge.py`](release/arm-release-pr-auto-merge.py): the commit title is the PR title and the head commit is pinned, so a later push disarms it until the next run re-arms it. The release PR then merges as soon as the required checks pass, and the release is tagged and published **without human review**. Prerequisites in the adopting repository: `allow_auto_merge`, no required review, squash merges with `PR_TITLE` as the commit title, and the `pr-title` check required (all enforced by `github-config` for repositories with `release_pr: true`). Activate `auto-merge` only after those are in place. The PRs reported by `release-please-action` are armed as well, because the label listing can lag behind a PR opened seconds earlier. Only PRs from a `release-please--*` branch of the repository itself are armed, whatever their labels. A PR that GitHub refuses to arm and whose REST merge state (`mergeable_state`, re-read up to five times while it is `unknown`) is `clean` is squash merged directly with the same title and the pinned head: the branch rules still apply, and no later run would arm it. `release-please-action` is run a second time after a 20 s pause when its first run fails (it recomputes from the `main` HEAD and updates the open release PR, so it is safe to repeat): a transient GitHub API error no longer strands the release PR, which nothing else would re-trigger. Arming happens only after a successful run; when both runs fail the job fails and nothing is armed, because a partial update could leave the PR title (the squash commit and tag) out of step with its branch.

## Release preparation from PR titles (Gitflow)

[`prepare-release.yml`](.github/workflows/prepare-release.yml) prepares releases for Gitflow repositories that keep a manually triggered release without release-please. Feature PRs no longer edit `CHANGELOG.md`: at release time, [`release/prepare-release.py`](release/prepare-release.py) generates the section from the titles of the PRs merged since the latest release tag, so parallel PRs no longer conflict on `## [Unreleased]`. Like release-please, it never tags: merging the release PR is an ordinary release push, tagged by `release-tag.yml`.

The generator walks the first-parent history from the latest `<tag_prefix>X.Y.Z` tag (which must be an ancestor of `HEAD`, with the policy version equal to it) and maps each commit to its PR, whichever way it was merged: a squash commit ends in `(#N)`, a merge commit reads `Merge pull request #N`, so the internal commits of a merge-committed PR never leak. It skips back-merges of tagged commits, release and back-merge PRs (`chore(release): ...`) and PRs already linked in the changelog. A commit without a PR (on a hotfix branch) contributes its own subject. Every title must be a conventional commit subject; otherwise the run fails and lists them all, and the fix is to rename the PRs and rerun.

- Bump: any `!` gives a major (a minor before 1.0.0), otherwise any `feat` gives a minor, otherwise a patch.
- Sections: `Breaking changes` (any `!`), `Added` (`feat`), `Fixed` (`fix`), `Changed` (`perf`, `refactor`, `docs`, `revert`). `ci`, `test`, `chore`, `build` and `style` are left out, unless nothing else remains: they then form a single `Maintenance` section.
- Entries: `- **scope:** subject ([#N](https://github.com/<owner>/<repo>/pull/N))`.
- The section `## [X.Y.Z] - YYYY-MM-DD` is inserted above the first versioned heading (other headings such as a table of contents stay first). The version is written to the policy's source and mirrors (`json` and `toml` keys are replaced in place, preserving the file format), then committed as `chore(release): <tag>` and validated like a release push.

Dispatched on `develop`, the workflow pushes `release/X.Y.Z` (it fails if that branch exists) and opens `chore(release): <tag>` to `main` with the generated notes. Dispatched on a `hotfix/*` branch, it pushes the release commit onto that branch and opens the PR to `main` if none is open. Merge release PRs into `main` with a merge commit, so the next run sees the released PRs as ancestors of the tag; then back-merge `main` into `develop`.

Adopting:

1. Remove the `## [Unreleased]` section from the changelog (the generator refuses to run while it exists), after checking that each unreleased entry belongs to a PR whose title says the same.
2. Add the [`pr-title.yml` caller](examples/pr-title.yml) with `branches: [develop, main]`, and the [`prepare-release.yml` caller](examples/prepare-release.yml) pinned to the same commit as `release-tag.yml`.
3. Install the preparation App on the repository and set `RELEASE_PR_APP_ID` and `RELEASE_PR_APP_PRIVATE_KEY`. The App opens the PR so that its checks run.
4. Squash feature PRs with the PR title as the commit title, require `pr-title / check` on `develop`, and update the contributor docs: no changelog edits in feature PRs.
