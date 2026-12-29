# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [7.3.0](https://github.com/BehindTheMusicTree/github-workflows/compare/v7.2.0...v7.3.0) (2026-12-29)


### Features

* **release:** share npm publication with a registry-gated GitHub Release ([#167](https://github.com/BehindTheMusicTree/github-workflows/issues/167)) ([9f03f25](https://github.com/BehindTheMusicTree/github-workflows/commit/9f03f25534753f5d9ee105b5cec1fafcb74f5a5f))

## [7.2.0](https://github.com/BehindTheMusicTree/github-workflows/compare/v7.1.0...v7.2.0) (2026-12-28)


### Features

* **python:** share prerelease builds and PyPI install checks ([#164](https://github.com/BehindTheMusicTree/github-workflows/issues/164)) ([0f5b413](https://github.com/BehindTheMusicTree/github-workflows/commit/0f5b41325f09fdf65a2f4f08efc349ac4e1d5bf0))

## [7.1.0](https://github.com/BehindTheMusicTree/github-workflows/compare/v7.0.4...v7.1.0) (2026-12-28)


### Features

* **release:** reject GNU sdists (migration: uv_build 0.13+) ([#162](https://github.com/BehindTheMusicTree/github-workflows/issues/162)) ([c6fb77c](https://github.com/BehindTheMusicTree/github-workflows/commit/c6fb77c1be1e1416092f773481538bf5bf354f79))

## [7.0.4](https://github.com/BehindTheMusicTree/github-workflows/compare/v7.0.3...v7.0.4) (2026-12-25)


### Bug Fixes

* **python-check:** raise the job timeout to 20 minutes ([#158](https://github.com/BehindTheMusicTree/github-workflows/issues/158)) ([568800f](https://github.com/BehindTheMusicTree/github-workflows/commit/568800fd6942b9b09843fd0d9553d62f9621cdb6))

## [7.0.3](https://github.com/BehindTheMusicTree/github-workflows/compare/v7.0.2...v7.0.3) (2026-12-24)


### Bug Fixes

* **pr-route:** honor build inputs beneath a skippable symlink ([#156](https://github.com/BehindTheMusicTree/github-workflows/issues/156)) ([f620732](https://github.com/BehindTheMusicTree/github-workflows/commit/f620732b1550ec1075a4fecf53895f52be9a8b4e))

## [7.0.2](https://github.com/BehindTheMusicTree/github-workflows/compare/v7.0.1...v7.0.2) (2026-12-24)


### Bug Fixes

* **pr-route:** run everything when a symlink target changes ([#153](https://github.com/BehindTheMusicTree/github-workflows/issues/153)) ([674c311](https://github.com/BehindTheMusicTree/github-workflows/commit/674c311de76e51ed3551163033f8daf338bc5a6f))

## [7.0.1](https://github.com/BehindTheMusicTree/github-workflows/compare/v7.0.0...v7.0.1) (2026-12-24)


### Bug Fixes

* **pr-route:** run everything on a symlink or submodule change ([#149](https://github.com/BehindTheMusicTree/github-workflows/issues/149)) ([5a12688](https://github.com/BehindTheMusicTree/github-workflows/commit/5a1268800e4a69f83c5cdac609b4297f7c02b71f))

## [7.0.0](https://github.com/BehindTheMusicTree/github-workflows/compare/v6.15.0...v7.0.0) (2026-12-22)


### ⚠ BREAKING CHANGES

* remove the agent-drift workflow and the agent instruction check ([#144](https://github.com/BehindTheMusicTree/github-workflows/issues/144))

### Features

* remove the agent-drift workflow and the agent instruction check ([#144](https://github.com/BehindTheMusicTree/github-workflows/issues/144)) ([2f1c76c](https://github.com/BehindTheMusicTree/github-workflows/commit/2f1c76c1c9ef9e564fa89c317dcf642a342d2b38))

## [6.15.0](https://github.com/BehindTheMusicTree/github-workflows/compare/v6.14.0...v6.15.0) (2026-12-22)


### Features

* **run-coolify-oneshot:** add migration_state fence input ([#141](https://github.com/BehindTheMusicTree/github-workflows/issues/141)) ([d7a16cb](https://github.com/BehindTheMusicTree/github-workflows/commit/d7a16cb7db9e920dc28f59c11f36a406055696aa))

## [6.14.0](https://github.com/BehindTheMusicTree/github-workflows/compare/v6.13.0...v6.14.0) (2026-12-21)


### Features

* **check-api-contract:** verify grow API contract against client source ([#139](https://github.com/BehindTheMusicTree/github-workflows/issues/139)) ([7e6441f](https://github.com/BehindTheMusicTree/github-workflows/commit/7e6441fbd355a0312a3eb83e1d0fb80b21f2e72d))

## [6.13.0](https://github.com/BehindTheMusicTree/github-workflows/compare/v6.12.0...v6.13.0) (2026-12-21)


### Features

* **check-api-version:** compare versions by SemVer precedence ([#137](https://github.com/BehindTheMusicTree/github-workflows/issues/137)) ([2f567bd](https://github.com/BehindTheMusicTree/github-workflows/commit/2f567bd966873e9135913095e125412b7f47d9fe))

## [6.12.0](https://github.com/BehindTheMusicTree/github-workflows/compare/v6.11.0...v6.12.0) (2026-12-20)


### Features

* **run-coolify-oneshot:** optional pipeline lock and deferred output ([#133](https://github.com/BehindTheMusicTree/github-workflows/issues/133)) ([f072612](https://github.com/BehindTheMusicTree/github-workflows/commit/f0726122d4c4dfbfbae75938a46138227096e6c4))

## [6.11.0](https://github.com/BehindTheMusicTree/github-workflows/compare/v6.10.1...v6.11.0) (2026-12-16)


### Features

* **python-check:** log in to Docker Hub for checks that pull images ([#130](https://github.com/BehindTheMusicTree/github-workflows/issues/130)) ([b0c6f35](https://github.com/BehindTheMusicTree/github-workflows/commit/b0c6f35c8c0f218401b9271be0aaca287a61accf))

## [6.10.1](https://github.com/BehindTheMusicTree/github-workflows/compare/v6.10.0...v6.10.1) (2026-12-16)


### Bug Fixes

* **workflows:** use literal job timeouts in pr-route and python-check ([#128](https://github.com/BehindTheMusicTree/github-workflows/issues/128)) ([93cb5d0](https://github.com/BehindTheMusicTree/github-workflows/commit/93cb5d0fc838880e6edfe53c1addb0e761757ca4))

## [6.10.0](https://github.com/BehindTheMusicTree/github-workflows/compare/v6.9.1...v6.10.0) (2026-12-10)


### Features

* **release:** generate Gitflow release changelogs from PR titles ([#123](https://github.com/BehindTheMusicTree/github-workflows/issues/123)) ([2954319](https://github.com/BehindTheMusicTree/github-workflows/commit/29543195db270b892c1dbed927ae065a535cf047))

## [6.9.1](https://github.com/BehindTheMusicTree/github-workflows/compare/v6.9.0...v6.9.1) (2026-12-05)


### Bug Fixes

* **coverage:** skip new test files in the unreported-source check ([#117](https://github.com/BehindTheMusicTree/github-workflows/issues/117)) ([28a2fad](https://github.com/BehindTheMusicTree/github-workflows/commit/28a2fadc9b2567b51ea0b1791fa4f34d24365d01))

## [6.9.0](https://github.com/BehindTheMusicTree/github-workflows/compare/v6.8.0...v6.9.0) (2026-12-02)


### Features

* **pr-route:** add reusable pr-route workflow ([#110](https://github.com/BehindTheMusicTree/github-workflows/issues/110)) ([0009272](https://github.com/BehindTheMusicTree/github-workflows/commit/00092729e18625c0a305c96ec35d0247fdc78868))
* **release-tag:** recover a release whose main push produced no run ([#111](https://github.com/BehindTheMusicTree/github-workflows/issues/111)) ([19ffb00](https://github.com/BehindTheMusicTree/github-workflows/commit/19ffb004a0aba2e96e106c8c956e11b8c5cc0df3))

## [6.8.0](https://github.com/BehindTheMusicTree/github-workflows/compare/v6.7.2...v6.8.0) (2026-12-02)


### Features

* **python-check:** add reusable python-check workflow ([#108](https://github.com/BehindTheMusicTree/github-workflows/issues/108)) ([b25398b](https://github.com/BehindTheMusicTree/github-workflows/commit/b25398b5c96b9638db80f508f7a182d2bb52a05a))

## [6.7.2](https://github.com/BehindTheMusicTree/github-workflows/compare/v6.7.1...v6.7.2) (2026-12-01)


### Bug Fixes

* **release-please:** retry a transient failure before arming auto-merge ([#103](https://github.com/BehindTheMusicTree/github-workflows/issues/103)) ([27f489c](https://github.com/BehindTheMusicTree/github-workflows/commit/27f489c88232430d6d80da3d2b521cc516ae2b55))

## [6.7.1](https://github.com/BehindTheMusicTree/github-workflows/compare/v6.7.0...v6.7.1) (2026-11-28)


### Bug Fixes

* bound GitHub Actions job execution time ([#99](https://github.com/BehindTheMusicTree/github-workflows/issues/99)) ([892a2ad](https://github.com/BehindTheMusicTree/github-workflows/commit/892a2add1888b1f6f28e26115d24b5b0bc11fcb6))

## [6.7.0](https://github.com/BehindTheMusicTree/github-workflows/compare/v6.6.0...v6.7.0) (2026-11-27)


### Features

* **conformance:** check shared issue forms in org-conformance ([#93](https://github.com/BehindTheMusicTree/github-workflows/issues/93)) ([2cd1413](https://github.com/BehindTheMusicTree/github-workflows/commit/2cd14139e0fa47c61b19cf123060af018c21f9e3))


### Bug Fixes

* **release:** regenerate the Claude scoped release rule ([#92](https://github.com/BehindTheMusicTree/github-workflows/issues/92)) ([579297b](https://github.com/BehindTheMusicTree/github-workflows/commit/579297b0941c05c3059259a6ba259d54890ac9df))

## [Post-release documentation for v6.6.0](https://github.com/BehindTheMusicTree/github-workflows/compare/v6.6.0...c3ac3ea8b6c05094c8d14e47b884a150711bc768)

### Documentation

- Coverage: document the required `Tests success` gate that `needs` the tests and the `coverage` call, so a skipped coverage job fails the gate instead of passing. Refs BehindTheMusicTree/github-config#97.
- Contributing: describe that CI merges the release PR of release-please callers once the required checks pass (`auto-merge: true`), instead of asking for a manual review and merge. Closes #86.

## [6.6.0] - 2026-11-25


### Fixed

- `release/arm-release-pr-auto-merge.py` decides whether to merge a release PR directly from its REST `mergeable_state` (`clean`, re-read while `unknown`) instead of matching the English text of GitHub's refusal; any other state, or a moved head, fails the run.
- `coverage.yml` resolves report paths against the repository's tracked files (exact, `<source>` roots, or a unique suffix) instead of matching only the changed files, so an ambiguous suffix outside the diff is no longer missed and one file reported under several prefixes counts once. A `.xml` file in a coverage artifact that is not valid Cobertura XML now fails the job.
- The concurrency conformance check treats a workflow in which any job calls a release workflow as a release caller and expects the event form, so `examples/release-please-python.yml` (release jobs mixed with build and publish jobs) passes instead of being steered to a form that can lose a version bump.
- `examples/pr-title.yml` declares the CI concurrency form and a `# Place at` header; a new CI step checks that every example passes the shipped conformance checks.

### Changed

- Migration: remove `form: "event"` exemptions for workflows that call a release workflow (now stale violations) when bumping the pin: grow-the-music-tree-api, agent-config-public, the-music-tree-genre-kit, release-automation-sandbox-20261106, ui, genre-tree-view, app-kit.

## [6.5.0] - 2026-11-24


### Changed

- The concurrency conformance check no longer accepts the legacy CI group `<stem>-${{ github.head_ref || github.ref }}`; only the pull-request-number form passes.

### Fixed

- Group the repository's CI runs by pull request number so pull requests with the same head branch name run independently.

## [6.4.1] - 2026-11-23


### Fixed

- Org conformance accepts PR-number concurrency groups so workflows can prevent pull requests with the same source branch name from cancelling each other. The previous CI group remains supported during the rollout.

## [6.4.0] - 2026-11-23


### Added

- **Org conformance** (`org-conformance.yml`): reusable required check that runs, on the caller's checkout, the agent-config engine pinned in `conformance/rules.json` (v3.6.0) and `conformance/check-concurrency.sh`, which enforces the CI, event and queue workflow-level `concurrency` forms. Exemptions move from a central list to each repository's `.github/org-conformance.json`. `check-concurrency.sh --org` runs the same rules on every repository of the organization for the weekly Enforce.

### Deprecated

- `agent-drift.yml`: replaced by `org-conformance.yml`; it will be removed in the next major release.

### Fixed

- Keep merged release PRs pending until their declared GitHub Releases are published, so overlapping pushes cannot advance to the next release during package publication.

### CI

- Declare the canonical workflow-level `concurrency`: `test-actions.yml` cancels superseded PR runs; `release.yml` and the release caller examples use a per-commit group (`<stem>-${{ github.sha }}`, no cancel) so a pending run is never replaced and no release bump goes untagged (refs BehindTheMusicTree/github-config#69).

## [6.3.1] - 2026-11-21


### Changed

- **Published-package example**: `verify-public-dependency` makes a single install attempt when the run publishes no graph (`tag-graph.outputs.tag == ''`) instead of retrying for 660 s on a real failure.

### Fixed

- `coverage.yml` patch check: a new non-empty source file (same extension as, and in a directory of, the files in the reports) absent from the coverage reports now fails the job instead of being ignored; a changed path matching several report paths by suffix resolves to the longest match and fails when the match is ambiguous; changed paths containing spaces or non-ASCII characters are matched correctly.

## [6.3.0] - 2026-11-21


### Added

- `coverage.yml` reusable workflow enforcing the organization coverage standard (global lines ≥ 80 %, branches ≥ 70 %, changed lines ≥ 90 %) over the Cobertura/lcov reports uploaded by the caller's test jobs; thresholds can only be raised, and missing reports or branch data fail the job.

### Fixed

- `release-please.yml` arms auto-merge on the release PRs that `release-please-action` reports (`prs` output) in addition to the label listing, which can lag behind a PR opened seconds earlier and left a new release PR unarmed until the next push to `main`. A reported PR that is not an open, pending release PR from a `release-please--*` branch of the repository fails the step.

### Documentation

- The release rule states that the release PR of a `release_pr` repository is auto-merged by CI when its `release-please` job sets `auto-merge: true`: agents do not merge it themselves, and never merge it directly if auto-merge is refused without the user's agreement.

## [6.2.0] - 2026-11-20


### Added

- **`pr-title.yml`**: reusable check that a PR title is a conventional commit subject, so that squash merges give release-please valid commits (`examples/pr-title.yml`).
- **`release-please.yml` input `auto-merge`** (default `false`): arms squash auto-merge on release PRs with the PR title as commit title and a pinned head (`release/arm-release-pr-auto-merge.py`).

### Documentation

- README: mark the tag-push mode with `release-github.yml` and local `release.sh` as deprecated, listing the callers that still use them; fix the statement that package publishers stay tag-triggered.
- `examples/graph-release-policy.json` lists its package in `outputs.packages`, as the published-package example requires.

## [6.1.0] - 2026-11-20


### Changed

- **`python-artifact.py verify` waits for the registry**: it reads the project's PyPI Simple index (PEP 691) instead of the per-version JSON URL, whose 404 cached by `prepare` outlived the upload, and retries for up to 660 s (`--wait-seconds`, `0` reads once) while files are missing or the registry answers 429/5xx. Digest mismatches, foreign or yanked files and other 4xx still fail at once; `prepare` never retries.
- **Published-package example**: `verify-public-dependency` pins `example-graph==<version>` and retries for up to 660 s, because pip otherwise installs an older graph while the cached Simple index is stale; `release-please` uses an explicit `!cancelled()` condition.

### Documentation

- README: the two PyPI caches, the worst case of about 11 minutes without a rerun, the root-range check, `docs:` commits opening release PRs, and reruns reusing the old workflow SHA.

## [6.0.0] - 2026-11-20


### Added

- **Published-package example**: `examples/release-please-python.yml` runs tag, build, publish, public-dependency verification and release-please in one `main` push workflow.

### Changed (breaking)

- **`publish-python.yml` runs on the `main` push**: it no longer waits for a tag push. It takes `release-tag` and `registry` inputs, exposes a `registry` output, and refuses an empty tag. Callers must move the Trusted Publisher to the new workflow and update their release workflow.

## [5.4.0] - 2026-11-19


### Added

- **Multiple release policies**: `release-tag.yml` and `release-github.yml` accept `release-policy-path`, and `github-release.py` derives the version from the policy's `tag_prefix`, so components such as `graph-v*` can be tagged and released by CI.
- **Release preparation with release-please**: new reusable `release-please.yml` that only opens and updates the release PR with a dedicated preparation App; tagging and publishing stay with `release-tag.yml`. `release/reconcile-release-prs.py` verifies each merged release PR's tags and swaps `autorelease: pending` for `autorelease: tagged`, which release-please needs to keep running with `skip-github-release`. Caller, config, manifest and graph-policy examples are included.
- **Script guard**: `release.sh` refuses to run when `release-please-config.json` exists, and the agent release rule points to the release PR.

### Changed

- **One pin for tag and publication**: `release-tag.yml` publishes the GitHub Release of a GitHub-only policy in a `publish` job after tagging (callers grant `contents: write`; a separate `publish.yml` is no longer needed), so the changelog is accepted by the same workflow commit that tagged it. Package policies keep their publisher.
- **Pin consistency guard**: the validation job fails before tagging when a caller workflow references `release-tag`, `release-github`, `release-please` or `publish-python` at a commit other than its own (`release/check-workflow-pins.py`).

### Fixed

- **Release validation**: Accept the bare first-release heading `## x.y.z (date)` that release-please writes when a component has no previous tag.
- **Release validation**: Accept a compare link after the version in the changelog heading (release-please format).

### Removed

- Drop the tracked `.agent-plans/.gitignore`: plans now live in the common git directory.

### Fixed

- **Agent directories**: Keep plans and scratch data out of Git while tracking the directory ignore rules.

## [5.3.0] - 2026-11-15


### Added

- Publish independently versioned Python packages from selected repository directories and release policies, with root compatibility, path validation, and build/retry coverage.

## [5.2.0] - 2026-11-15


### Added

- Prepare wheel/sdist publication with a reusable Python workflow, caller-owned PyPI Trusted Publishing, and filename/SHA-256 verified retries including partial uploads.

### Documentation

- Removed the contributor guidelines and example entry from `CHANGELOG.md`: the example duplicated the `[Unreleased]` heading and led agents to write entries in the wrong place, and the conventions now live in the shared `create-pr` skill.

## [5.1.0] - 2026-11-11

### CI

- Pin this repository's own release and publish callers to the merged lag-tolerant workflow commit.

### Fixed

- Tag creation tolerates GitHub read-after-write lag: it validates the write responses and re-reads the tag with backoff instead of failing a correct tag; the tests simulate the lag.
- Release workflows load their helper scripts from the caller-pinned workflow commit (`job.workflow_sha`) instead of a hard-coded pre-squash SHA, removing the two-step self-pin.

- Preserve complete release notes when Markdown examples contain version headings.

- Release validation and publication preserve complete changelog notes containing fenced Markdown headings and ignore fenced version examples.

### Changed

- Adopt CI-owned tags and changelog-based GitHub publication for this repository, preserving script-based release preparation.

### Added

- Verify existing npm artifacts by name, version and archive integrity when resuming partial multi-package publications.
- Share GitHub-only release publication with tag provenance, changelog notes and fail-closed retries; package publishers can extract validated notes without moving their OIDC jobs.

### Added

- Add a reusable release validator and atomic App-based annotated tagging workflow, with explicit version contracts, migration safeguards and retry tests.

## [5.0.1] - 2026-11-02


### Changed

- Clarify SSH target naming in deployment actions and remove obsolete workflow documentation.


## [5.0.0] - 2026-11-01


### Changed

- Use a dedicated webhook host variable for the reusable redeployment workflow.
- Use the deployment SSH host variable for the image-tag synchronization workflow.

## [4.9.0] - 2026-11-01


### Added

- Allow `check-api-version` to connect to an explicit HTTPS origin IP while preserving hostname and TLS verification; report HTTP failures separately from connection failures.

## [4.8.0] - 2026-10-31


### Added

- Validate portable agent instructions and skill adapters in caller repositories with a pinned public engine.

### Changed

- Prepare release versions in a PR and publish the tag only after the release commit is merged.

- Agent rules: migrated `.cursor/rules/*.mdc` to `.claude/rules/*.md` (`globs` → `paths`) and removed the remaining Cursor-specific files and references.

## [4.7.0] - 2026-10-29


### Added

- **`check-api-version` action**: fails unless an API's health endpoint reports a version at or above `min_version`, so a frontend release can't ship ahead of the API release it needs. Fails on an unreachable endpoint, a missing or malformed version, or a version below the minimum; covered by shell tests in the `Test actions` workflow

## [4.6.0] - 2026-10-27


### Changed

- **`run-coolify-oneshot` requires `coolify_subdomain`, `domain` and `coolify_api_token`**: the one-off container's env now comes from the app's current Coolify config instead of the running container

### Fixed

- **`run-coolify-oneshot` missed env vars added since the last deploy**: it copied the running container's env, so a release introducing a new variable failed its migrations (e.g. `KeyError: 'CURATION_API_KEY'`)

## [4.5.1] - 2026-10-27


### Fixed

- **`run-coolify-oneshot` dropped the command's arguments**: the remote shell re-split the command, so `python3 manage.py migrate --no-input` ran as bare `python3` and exited 0 without migrating; every argument is now shell-quoted before it crosses ssh

## [4.5.0] - 2026-10-27


### Added

- **Run Coolify One-off Command**: new `run-coolify-oneshot` composite action
  - Runs a command (e.g. `manage.py migrate`) from a given image on the Coolify host, reusing the running app container's env and network, so migrations can run as a release phase outside Coolify's healthcheck window
  - Fails fast on missing inputs or when the app doesn't have exactly one running container, enforces `timeout_minutes`, cleans up its container on exit, and can alert Discord on failure

## [4.4.0] - 2026-10-08


### Added

- **trigger-coolify-deploy**: before triggering, cancels the app's deployments that have been queued/in-progress longer than the new `stale_deployment_after_seconds` input (default `3600`), so a hung Coolify job no longer silently blocks every later deploy; stale in-progress builds are also force-stopped over SSH when `server_host` is set
- **trigger-coolify-deploy**: optional `discord_webhook_url` input posts a Discord alert when the action fails or its job is cancelled

### Changed

- **trigger-coolify-deploy**: the SSH inputs (`server_host`, `server_deploy_username`, `server_deploy_ssh_private_key`) can now be passed for non-PR deploys too; setting any of them requires all three

### CI

- **test-actions**: added a regression test for the stale-deployment jq filter

## [4.3.4] - 2026-09-15

### Fixed

- **trigger-coolify-deploy**: the PR-preview deploy trigger's retry loop now also retries when Coolify returns HTTP 200 with a "not found" error embedded in the JSON body (no `deployment_uuid`) instead of a non-2xx status. Previously this broke out of the retry loop on the first attempt and hard-failed instead of retrying for up to `PREVIEW_NOT_FOUND_TIMEOUT_SECONDS` while the preview resource was still being provisioned.

## [4.3.3] - 2026-09-15

### Fixed

- **trigger-coolify-deploy**: the deployment status polling loop's `status=$(curl -sf ... | jq ...)` call is now guarded the same way as the v4.3.2 fix. It previously could exit non-zero (e.g. exit 22 on a transient non-2xx response) under `set -euo pipefail` and hard-fail the whole action on the very first poll iteration; it now logs a warning and retries on the next poll interval instead.

## [4.3.2] - 2026-09-15

### Fixed

- **trigger-coolify-deploy**: the post-cancel check for a collaterally-cancelled own deployment (`mine_status=$(curl -sf ...)`) is now guarded with `set +e`/exit-status handling, matching the pattern already used by `cancel_phantom_builds()`'s own query. Previously, an unprotected `curl -sf` there could exit non-zero (e.g. exit 22 on a non-2xx response) under the script's top-level `set -euo pipefail` and hard-fail the whole deploy step instead of gracefully treating the query failure as "not collaterally cancelled".

## [4.3.1] - 2026-09-02


### Fixed

- **trigger-coolify-deploy**: `cancel_phantom_builds()` now recognizes Coolify's newer nanoid-style `deployment_uuid` values (e.g. `j9rlp1cg3qdsuqi8sqsvykpo`), not just legacy UUIDs. The old UUID-only format check rejected the new IDs as malformed and skipped cancellation, leaving native builds uncancelled and stuck occupying the VPS's single build slot.

## [4.3.0] - 2026-09-02


### Added

- **trigger-coolify-deploy**: new `cancel_native_only` input. When set, the action skips triggering its own deploy entirely and only looks up and force-stops any native (webhook-triggered) build already queued/in-progress for `pr_number`, then exits — for draft PRs, where consumers don't want an authoritative deploy but still want to stop Coolify's unmanaged native build from consuming the host's single build slot. Requires `pr_number`, `server_host`, `server_deploy_username`, and `server_deploy_ssh_private_key`.

## [4.2.5] - 2026-08-23

### Fixed

- **trigger-coolify-deploy**: fixed the phantom-native-build detection query crashing with `jq: error ... Cannot index number with string "pull_request_id"`. `GET /api/v1/deployments/applications/{uuid}` returns `{"deployments": [...], "count": N}`, not a bare array — the filter was iterating `.[]?` over the top-level object's *values* (hitting the numeric `count`) instead of `.deployments[]?`. Because the crash was swallowed by `set +e`, the force-stop added in 4.2.4 silently never ran, leaving phantom native builds free to race the authoritative deploy exactly as before.

## [4.2.4] - 2026-08-20

### Added

- **trigger-coolify-deploy**: for PR-preview deploys, force-stop a phantom native build via SSH (`docker stop` on its build container, named after its `deployment_uuid`) when it's already `in_progress`, in addition to the existing soft-cancel API call — Coolify's cancel endpoint only marks an in-progress deployment cancelled in the DB without actually killing the build process (coollabsio/coolify#5850), so previously an `in_progress` phantom was left running unattended and could exhaust the host's single concurrent-build slot. New `server_host`/`server_deploy_username`/`server_deploy_ssh_private_key` inputs are required whenever `pr_number` is set; missing any of them fails the action immediately rather than silently skipping the force-stop.

## [4.2.3] - 2026-08-19


### Added

- **trigger-coolify-deploy**: for PR-preview deploys, cancel any other still-`queued` deployment for the same app+PR before polling. Coolify's native git-push auto-deploy fires a second, unordered build on PR open/reopen alongside this action's own authoritative deploy; the two used to just race harmlessly, but on a host with a single concurrent build slot the phantom build can occupy it and delay/block the real one. Only cancels while `status == "queued"` — a deployment already `in_progress` is left alone, since Coolify's cancel endpoint marks a running deployment cancelled without actually killing the build process (unresolved upstream bug).

## [4.2.1] - 2026-08-08


### Fixed

- **trigger-coolify-deploy**: added `health_check_origin_ip` input so the health check can `curl --resolve` the app's origin IP directly instead of going through Cloudflare. Cloudflare's Bot Fight Mode issues an instant JS challenge (HTTP 403) to GitHub Actions runner IPs on any Cloudflare-proxied hostname, and it runs outside the Ruleset Engine so no Custom Rule can exempt it — without this, health checks against proxied staging/prod hostnames always fail even though the deployment itself succeeded.

## [4.2.0] - 2026-08-08


### Added

- **trigger-coolify-deploy**: new composite action to trigger a Coolify application deploy via API, poll it to a terminal status, and optionally HTTP health-check it before returning. Lets callers enforce cross-application deploy ordering (e.g. deploy `tmd-admin-api` before `tmd-admin-web`) from GitHub Actions instead of relying on Coolify's native, unordered git-push auto-deploy — needed because the VPS has a single concurrent build slot, so two independently-triggered, order-dependent builds can otherwise deadlock or race. Supports PR-preview deploys (`pr_number`) with retry-on-not-found to tolerate the race against Coolify's own webhook-driven preview creation.

## [4.1.0] - 2026-07-29


### Added

- **sync-env-to-coolify**: new `is_preview` input (default `false`) to sync a fragment into Coolify's PR-preview-deployment env var collection instead of the regular one. Coolify allows one row per key per `is_preview` value (`unique(key, application_id, is_build_time, is_preview)`), so callers can now sync both a regular and a preview copy of the same key without them clobbering each other — previously the action's dedup lookup matched by `key` alone and always wrote `is_preview:false`, so any caller adding a preview-scoped sync would have deleted the existing regular entry (and vice versa). Found while adding PR preview deployments for `the-music-deck-admin`'s `tmd-admin-web`/`tmd-admin-showcase`: preview builds need their own copy of build-time secrets like `GH_PACKAGES_TOKEN_READ`, which this action had no way to push.

## [4.0.11] - 2026-06-18


### Fixed

- **sync-env-to-coolify**: Delete all matching UUIDs for a key instead of only the first (`head -1`). Coolify can hold both an `is_preview=true` and an `is_preview=false` record for the same key; previously the leftover preview record survived every sync run and could carry stale template values (e.g. `${{service.VAR}}`) that broke deployments.

## [4.0.10] - 2026-06-17


### Fixed

- **sync-env-to-coolify**: Reverted stale-var cleanup introduced in v4.0.9. Deleting vars not in the fragment broke apps whose Coolify env is managed by multiple fragment workflows (e.g. build secrets + runtime vars). Keys absent from the fragment are now left untouched.

## [4.0.9] - 2026-06-17


### Fixed

- **sync-env-to-coolify**: Added cleanup of stale env vars — after syncing the fragment, any var present in Coolify but absent from the fragment is deleted. Added per-var type annotation: append `# type=buildtime|runtime|both` to a fragment line to override the action-level `is_buildtime`/`is_runtime` defaults for that variable. Moved `curl_request` helper outside the loop.

## [4.0.8] - 2026-06-17


### Fixed

- **sync-env-to-coolify**: Replaced PATCH with DELETE + POST for existing env vars. `PATCH /api/v1/applications/{uuid}/envs` cannot locate variables by `key` ("Environment variable not found"), and Coolify rejects any UUID identifier in the body ("This field is not allowed"). Deleting by env var UUID then re-POSTing is idempotent and avoids the broken PATCH endpoint entirely.

## [4.0.7] - 2026-06-17


### Fixed

- **sync-env-to-coolify**: PATCH body now sends only `key` and `value`. The `PATCH /api/v1/applications/{uuid}/envs` endpoint identifies the var by `key` and rejects all other fields (`uuid`, `is_preview`, `is_buildtime`, `is_runtime`) with 422 — those fields are only valid on POST.

## [4.0.6] - 2026-06-17


### Fixed

- **sync-env-to-coolify**: PATCH for existing env vars now targets the top-level resource endpoint `PATCH /api/v1/envs/{env_uuid}` instead of the application collection endpoint. `PATCH /api/v1/applications/{uuid}/envs` rejects the `uuid` body field (422 "This field is not allowed") and has no path-param variant — the correct route is the standalone `/api/v1/envs/{uuid}` endpoint where `{uuid}` is the env var's own UUID.

## [4.0.5] - 2026-06-17


### Fixed

- **sync-env-to-coolify**: PATCH requests for existing env vars now include the env var `uuid` in the request body, which Coolify requires to identify which variable to update. The v4.0.2 removal of `uuid` from the body left PATCH with no way to target the correct var; the v4.0.3 URL-path approach (`/envs/{uuid}`) returned 404 (route does not exist); v4.0.4 reverted the URL but left the body incomplete. Also replaced the silent `-f` curl flag with explicit HTTP status checking so API errors are printed instead of swallowed.

## [4.0.4] - 2026-06-17

### Fixed

- **sync-env-to-coolify**: Reverted the PATCH URL introduced in v4.0.3 — Coolify has no `/api/v1/applications/{uuid}/envs/{env_uuid}` route; appending the env var UUID returned 404 on every PATCH call.

## [4.0.3] - 2026-06-17


### Fixed

- **sync-env-to-coolify**: Fixed PATCH requests for existing env vars failing with exit code 22 because the request was sent to the collection endpoint `/envs` instead of the resource endpoint `/envs/{uuid}`. The env var UUID is now appended to the URL path, matching Coolify's `update_env_by_uuid` endpoint contract. (The previous v4.0.2 fix removed `uuid` from the body but forgot to add it to the URL.)

## [4.0.2] - 2026-06-15


### Fixed

- **sync-env-to-coolify**: Fixed PATCH requests for existing env vars failing with a 422 ("Validation failed", curl exit 22) because the request body included an `uuid` field, which Coolify's `update_env_by_uuid` endpoint rejects as not allowed. The `uuid` is only needed in the URL, not the body.

## [4.0.1] - 2026-06-15


### Fixed

- **sync-env-to-coolify**: Fixed app lookup, which always failed with "No Coolify app found" because the Coolify `/api/v1/applications` API has no nested `environment.name` field (only `environment_id`). The action now resolves the target environment's id(s) via `/api/v1/projects` and matches applications by `environment_id`.

## [4.0.0] - 2026-06-14


### Added

- **sync-env-to-coolify**: New composite action `.github/actions/sync-env-to-coolify` pushes a local env fragment file to a Coolify application via the Coolify API. Idempotent: looks up the app by name/environment, then POSTs new keys and PATCHes changed values. Runs in the caller's job so plaintext secrets never leave the runner or get persisted as an artifact. Coolify API URL is derived from `coolify_subdomain` + `domain` inputs. New `is_buildtime` / `is_runtime` inputs (default `false` / `true`) are set on synced env vars.

### Removed

- **sync-env-to-server** (**breaking**): Removed the legacy SSH-based `sync-env-to-server.yml` reusable workflow, fully replaced by the `sync-env-to-coolify` composite action. Callers still using `uses: .../sync-env-to-server.yml@...` must migrate to `sync-env-to-coolify`.

## [3.0.1] - 2026-06-04


### Fixed

- **call-redeployment-webhook**: Fixed incorrect secret reference in The Music Deck admin staging branch (now correctly reads `TMD_ADMIN_API_WEBHOOK_SECRET_STAGING` and `TMD_ADMIN_API_WEBHOOK_SECRET_PROD`).

## [3.0.0] - 2026-06-04

### Added

- **call-redeployment-webhook**: Added support for The Music Deck admin **web** app webhook
  (`TMD_ADMIN_WEB_REDEPLOYMENT_HOOK_ID_BASE` / `TMD_ADMIN_WEB_WEBHOOK_SECRET_{PROD,STAGING}`).
  Secret routing is now an explicit three-way match; an unrecognised `hook_id_base` exits with an error
  instead of silently falling back to BTMT secrets.

### Fixed

- **call-redeployment-webhook**: Renamed `TMD_ADMIN_REDEPLOYMENT_HOOK_ID_BASE` →
  `TMD_ADMIN_API_REDEPLOYMENT_HOOK_ID_BASE` in workflow inputs, descriptions, and historical
  changelog entries to distinguish the API hook from the new web hook.

## [2.0.0] - 2026-05-06

### Added

- **set-image-tags-on-server**: New reusable workflow `.github/workflows/set-image-tags-on-server.yml` writes one atomic pooled manifest per stack/env (`/srv/btmt/image-tags/<stack>-<env>.tags.env`) from multiline `KEY=VALUE` input, with optional `RELEASE_ID` / `RELEASE_SHA` metadata.

### Changed

- **sync-env-to-server**: Removed **`redeployment_root`** **`workflow_call`** input. The workflow only writes **`${ENV_POOL_DIR}/${prefix}<app>-<env>.env`** on the server; callers rely on redeploy promotion into **`scripts/sync-env/`** (no merge into **`scripts/.env`**).

## [1.0.4] - 2026-05-02

### Documentation

- **README** / **`workflow_call`** input description: BTMT main stack uses repository variable **`BTMT_REDEPLOYMENT_HOOK_ID_BASE`** (matches **BehindTheMusicTree/infrastructure**); **The Music Deck admin** stays **`TMD_ADMIN_API_REDEPLOYMENT_HOOK_ID_BASE`**. Reverts **v1.0.3** docs that referenced **`BTMT_ADMIN_REDEPLOYMENT_HOOK_ID_BASE`**.

## [1.0.3] - 2026-05-02

### Fixed

- **call-redeployment-webhook**: TMD admin **staging** branch now reads **`TMD_ADMIN_API_WEBHOOK_SECRET_STAGING`** correctly in the POST step (broken env reference).

### Documentation

- **README** / **`workflow_call`** input description: Document repository variable **`BTMT_ADMIN_REDEPLOYMENT_HOOK_ID_BASE`** for BTMT (aligned with **`TMD_ADMIN_API_REDEPLOYMENT_HOOK_ID_BASE`** for The Music Deck admin). Behavior unchanged: **`hook_id_base`** must still match the id base registered in **`hooks.json`**.

## [1.0.2] - 2026-05-03

- **typo**: rename **`TMD_ADMIN_BTMT_REDEPLOYMENT_HOOK_ID_BASE`** to **`TMD_ADMIN_API_REDEPLOYMENT_HOOK_ID_BASE`**

## [1.0.1] - 2026-05-03

### Fixed

- **release.sh**: Release bumps now use the semver-wise maximum of **`VERSION`** and the latest matching **`v*.*.*`** tag as the current version (instead of the file alone). Emits a warning when **`VERSION`** lags behind tags so patch/minor bumps match published releases and the summary reflects the real base.

## [1.0.0] - 2026-05-03

- **call-redeployment-webhook**: Rename _`REDEPLOYMENT_HOOK_ID_BASE`_ to _`BTMT_REDEPLOYMENT_HOOK_ID_BASE`_ for BTMT stack.

## [0.3.0] - 2026-05-02

### Changed

- **call-redeployment-webhook** (**breaking**): BTMT stack webhook secrets renamed from **`REDEPLOYMENT_WEBHOOK_SECRET_{PROD,STAGING}`** to **`BTMT_REDEPLOYMENT_WEBHOOK_SECRET_{PROD,STAGING}`** in **`workflow_call`** / **`workflow_dispatch`**. **`TMD_ADMIN_API_WEBHOOK_SECRET_*`** and hook selection by **`hook_id_base`** are unchanged. Callers must rename GitHub secrets (same values) and bump **`uses:`** to **`@v0.3.0`**.

## [0.2.0] - 2026-05-02

### Changed

- **call-redeployment-webhook** (**breaking**): Input **`hook_id_base`** is **required** (trimmed non-empty). URL is always **`/hooks/<hook_id_base>-<env>`**. **`X-Secret`** is **`TMD_ADMIN_API_WEBHOOK_SECRET_<env>`** when **`hook_id_base`** equals **`vars.TMD_ADMIN_API_REDEPLOYMENT_HOOK_ID_BASE`** (both trimmed, TMD var non-empty); otherwise **`REDEPLOYMENT_WEBHOOK_SECRET_<env>`**. Removed **`redeployment_webhook_secret`**. Callers must pass **`hook_id_base`** (e.g. **`${{ vars.REDEPLOYMENT_HOOK_ID_BASE }}`** for BTMT, **`${{ vars.TMD_ADMIN_API_REDEPLOYMENT_HOOK_ID_BASE }}`** for **The Music Deck admin** on infrastructure). **`secrets: inherit`** is enough for infrastructure’s second job. Unknown hook id still fails at the server (**404** / body check).

## [0.1.7] - 2026-05-02

### Added


## [0.1.5] - 2026-04-28

### CI

- **Release process**: Added a Cursor project rule to always run `.github/scripts/release.sh` when the user asks for a new release

## [0.1.4] - 2026-04-28

### Documentation


## [0.1.3] - 2026-04-18

### Changed


## [0.1.2] - 2026-04-18

### Added

- **Staging vs prod only**: `call-redeployment-webhook` and `set-image-tag-on-server` accept `env: prod` or `env: staging` only (no `test`). Staging uses `REDEPLOYMENT_WEBHOOK_SECRET_STAGING` and hook path `...-staging`. GitHub **Environments** should be `staging` and `prod`.

### Changed



- **Webhook ID**: REDEPLOYMENT_HOOK_ID is no longer a secret but now a var

- **Set image tag on server**: Input renamed `service` → `app_name`, now required (no default)
  - Callers must pass explicit service/app name (e.g. htmt-api, htmt-db, afp); filename on server is `${app_name}-tag`
  - Updated workflow comment and tag description examples

### CI

- **Release automation**: Added `.github/scripts/release.sh` and `VERSION` file to automate release chores
  - Script inserts the release section under `[Unreleased]`, bumps `VERSION`, commits, tags, and pushes the tag

## [0.1.1] - 2025-02-17

### Changed

- **Configuration Check**: Replaced script-based validation with inline bash in workflow
  - Workflow now validates required secrets/variables directly without requiring script file
  - Fixes issue where script was unavailable when workflow called from other repositories
  - Removed dependency on `checkout` action in check-required-config job
- **Webhook Secret**: Renamed `TEST_SERVER_REDEPLOYMENT_WEBHOOK_SECRET` to `REDEPLOYMENT_WEBHOOK_SECRET`
  - More generic naming that works across environments
  - Updated workflow and documentation to reflect new name

### Removed

- **Configuration Check Script**: Removed `.github/scripts/check-required-config.sh`
  - No longer needed since validation is now inline in the workflow
  - Script was not accessible when workflow called from other repositories

### Documentation

- **README**: Clarified secret and variable configuration
  - Added note that this repository doesn't need secrets/variables configured
  - Updated guidance to recommend repository-level secrets by default
  - Clarified that calling repositories must configure secrets/variables
  - Improved setup instructions with clearer organization vs repository level guidance
  - Added manual webhook call example with curl command for testing

## [0.1.0] - 2025-02-01

### Added

- **Call Redeployment Webhook Workflow**: Reusable GitHub Actions workflow for triggering server redeployment webhooks
  - Supports both `workflow_dispatch` (manual trigger) and `workflow_call` (reusable workflow)
  - Validates required configuration (secrets and variables) before proceeding
  - Verifies environment is set to `test` (currently only test environment supported)
  - Calls redeployment webhook endpoint with authentication
  - Validates webhook response matches expected output
  - Provides clear error messages for common failure scenarios
- **Configuration Check Script**: `.github/scripts/check-required-config.sh` for validating required secrets and variables
  - Accepts arguments in format `s:NAME` (secret) or `v:NAME` (variable)
  - Reports missing configuration with clear error messages
  - Supports both command-line arguments and stdin input

### Documentation

- **README**: Comprehensive documentation for reusable workflows
  - Usage examples (basic and with dependencies)
  - Required configuration (secrets and variables tables)
  - Setup instructions
  - Workflow behavior and error handling details
  - Webhook endpoint construction
  - Troubleshooting guide
  - Contributing guidelines
- **CHANGELOG**: Initial changelog following Keep a Changelog format with contributor guidelines
