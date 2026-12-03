# AI Agent Guidelines for conan-center-index (ownCloud fork)

This file provides context for AI coding agents (Claude Code, GitHub Copilot, Cursor, etc.) working in this repository.

## Repository Overview

`conan-center-index` is ownCloud's copy of [conan-io/conan-center-index](https://github.com/conan-io/conan-center-index),
carrying the Conan recipes that the ownCloud Desktop and Kiteworks Desktop clients build their
C++ dependencies from. The built packages were published to an ownCloud Artifactory Conan
remote for the desktop builds to consume.

**That remote is gone.** `artifactory.owncloud-demo.com` does not resolve (NXDOMAIN, checked
2026-09-10) and no replacement has been chosen, so the `oc` remote cannot be added, logged
into, pulled from or uploaded to. Everything can still be built from source via the `local`
remote, but there is no shared binary cache and no way to publish. Do not assume a package is
obtainable prebuilt.

- **Product family:** Desktop (ownCloud Desktop, Kiteworks Desktop)
- **Relationship to upstream:** a *detached copy*, not a GitHub fork. There is no upstream
  parent, so GitHub's cross-repository compare and "sync fork" features do not work here.
  Upstream is tracked by adding it as a plain git remote.
- **Primary language(s):** Python (Conan recipes)
- **Build system:** Conan 2
- **Test framework:** per-recipe `test_package/` consumed by `conan create` / `conan test`
- **CI system:** GitHub Actions, for PR hygiene (PR title and Conventional Commits) and
  the weekly upstream sync PR. Nothing builds, tests or publishes a recipe: packages are
  built and published by hand; see "Build & Test Commands" below.
- **License:** MIT, inherited from upstream (`LICENSE`, Copyright (c) 2019 Conan.io)

## Architecture & Key Paths

- `recipes/` - one directory per package, the full upstream set plus ownCloud's own. Each
  recipe is `recipes/<name>/config.yml` mapping each version to a folder, then
  `recipes/<name>/<folder>/` (usually `all/`, or a version family such as `6.x.x`) containing
  `conanfile.py`, `conandata.yml` (source URLs, checksums, patch list), an optional `patches/`
  directory and a `test_package/`
- There is no root `conanfile.py`: the desktop client's dependency versions and Qt options
  are pinned in the client's own `conanfile.py` ([owncloud/client](https://github.com/owncloud/client)). This repository only provides
  the recipes
- `.config/global.conf` - Conan client configuration installed with `conan config install`
  (HTTP timeout, system package manager mode)
- `.github/profiles/` - Conan profiles, one per target platform:
  `macos-latest-armv8`, `macos-latest-x86_64`, `ubuntu-latest-x86_64`, `windows-latest-x86_64`
- `.github/workflows/` - PR checks `lint-pr-title.yml` (PR title), `commits.yml`
  (Conventional Commits on every commit) and `upstream-tree.yml` (no in-place edits of
  upstream files), plus `sync-upstream.yml`, which opens the weekly upstream sync PR. No
  build workflow
- `.sync/` - upstream sync state: the last synced upstream commit, the list of
  ownCloud-only recipes and the patches carried against upstream recipes
- `scripts/sync-upstream.sh` - the resync itself; `scripts/check-pins.py` - reports pins
  that upstream has pruned
- `docs/` - upstream's recipe authoring documentation, including `docs/adding_packages/` and
  `docs/code_of_conduct.md`
- `assets/` - upstream's images

### ownCloud-only recipes

These five have no upstream counterpart. With the patches below, they are the entire intended
local delta:

- `recipes/kdsingleapplication/` - 1.2.0, 1.1.0
- `recipes/libcrashreporter-qt/` - cci.20261202
- `recipes/libregraphapi/` - 1.0.4
- `recipes/qtkeychain/` - 0.15.0
- `recipes/sparkle/` - 2.9.6, 2.7.0 (macOS only)

Everything else under `recipes/` is upstream content and should be byte-identical to upstream,
except for the files the patches below touch.

### Local patches to upstream recipes

`.sync/patches/` is the source of truth: the sync re-applies each patch to the fresh
upstream tree and deletes it once upstream has absorbed it. Each fix should be upstreamed;
a patch that only keeps a version upstream pruned stays local:

- `dbus-meson-version-range.patch` - `recipes/dbus/all/conanfile.py` pins `meson/1.4.0`,
  which upstream pruned; changed to `meson/[>=1.4.0 <2]`. Upstream the fix to
  `conan-io/conan-center-index`.
- `qt-qmlintegration-module.patch` - `recipes/qt/6.x.x/conanfile.py`: a header-only
  `qtQmlIntegration` component, required by `qtQml`, so `<QtQmlIntegration>` and
  `<qqmlintegration.h>` resolve.
  Upstream: [conan-io/conan-center-index#31476](https://github.com/conan-io/conan-center-index/pull/31476).
- `qt-glib-version-range.patch` - `recipes/qt/6.x.x/conanfile.py`: `glib/2.78.3` changed to
  `glib/[>=2.78.3 <3]`, so qt's `with_glib` follows the glib the rest of the graph resolves to
  (libsecret).
  Upstream: [conan-io/conan-center-index#31477](https://github.com/conan-io/conan-center-index/pull/31477).
- `extra-cmake-modules-relocatable-prefix.patch` - `recipes/extra-cmake-modules/all/`: adds
  `patches/0002-relocatable-prefix.patch` (`ECM_PREFIX` from `PACKAGE_PREFIX_DIR`, no
  ECM-chosen default install prefix), its `conandata.yml` entry and the test_package check.
  Upstream: [conan-io/conan-center-index#31478](https://github.com/conan-io/conan-center-index/pull/31478).
- `qt-keep-6.10.3.patch` - `recipes/qt/`: keeps Qt 6.10.3 (`config.yml`, its `conandata.yml`
  sources and patches, `patches/6.10.3-fix-macos-26.4.diff`), which upstream pruned when 6.12.0
  arrived (sync #86). The desktop client pins it; drop the patch once the client moves to a newer
  Qt. It also needs `qtmodules6.10.3.conf`, which upstream still has; if a sync deletes it,
  add it to this patch.
- `qt-version-6.12.1.patch` - `recipes/qt/`: Qt 6.12.1 in place of 6.12.0 (`config.yml`,
  `conandata.yml`, `qtmodules6.12.1.conf`), so the desktop client can move to the maintained
  Qt before ConanCenter has it. All of
  [conan-io/conan-center-index#31547](https://github.com/conan-io/conan-center-index/pull/31547);
  the sync drops the patch once upstream has the same change. Upstream's `patches: "6.12.0"`
  entry (`6.12.0-entrypoint-sync-headers.patch`, an iOS fix) stays under 6.12.0 on purpose: it
  does not apply to the 6.12.1 sources, so 6.12.1 builds without it.
- `qt-xcode27-6.8-sequence-sort-copy.patch` - `recipes/qt/6.x.x/`: adds
  `patches/6.8.x-sequence-sort-copy.diff` and its `conandata.yml` entry for 6.8.5, so
  qtdeclarative's `sortSequence()` sorts a `QVariantList` copy and writes it back instead of
  running `std::sort` on `QSequentialIterable`'s iterators. Xcode 27's libc++ subscripts the
  iterators `std::sort` gets, and those have no `operator[]` (one can't be added safely: their
  `QVariantRef` points at the iterator it came from). Qt 6.9 and newer no longer sort through
  these iterators. The desktop client's 7.2 and 6 branches build Qt 6.8.5 on macOS with Xcode
  27. Named to sort after the other qt patches, whose results its context includes. Upstream it
  to `conan-io/conan-center-index`.
- `opengl-apt-libopengl.patch` - `recipes/opengl/all/conanfile.py`: on apt, checks
  `libopengl-dev` alongside `libgl-dev`, so the GLVND `libOpenGL.so` that Qt links is there, as
  `libglvnd-devel` already gives on dnf.
  Upstream: [conan-io/conan-center-index#31539](https://github.com/conan-io/conan-center-index/pull/31539).
- `libmount-version-range.patch` - `recipes/{eudev,libsystemd}/all/conanfile.py`:
  `libmount/2.39.2` changed to `libmount/[>=2.39.2 <3]`, so the desktop client can lock libmount
  2.42.4; upstream's glib and libwebsockets already require it as a range. All of
  [conan-io/conan-center-index#31516](https://github.com/conan-io/conan-center-index/pull/31516);
  the sync drops the patch once upstream has the same change. A libmount/2.39.2 pin elsewhere
  conflicts with the client's lock.
- `pcre2-version-range.patch` - every recipe that pinned pcre2 (glib, libselinux, qt 5 and 6,
  wxwidgets, ...) requires `pcre2/[>=10.43 <11]`, plus the allowlist entry in
  `docs/adding_packages/dependencies.md`: all of
  [conan-io/conan-center-index#31497](https://github.com/conan-io/conan-center-index/pull/31497),
  so the desktop client can lock a newer pcre2 in both the host and the build context. All
  consumers at once, because a pin next to a range conflicts. pcre2/10.42 no longer resolves
  next to these recipes.

## Development Conventions

- **Branching:** `master` only; there are no maintenance branches.
- **Commit messages:** DCO sign-off required (`git commit -s`) and commits must be signed
  (`git commit -S`). Use [Conventional Commits](https://www.conventionalcommits.org/) format.
  The repository squash-merges and takes the PR title as the commit subject, so the PR title
  must follow the same format.
- **Checked on every PR:** the PR title (`lint-pr-title.yml`), and the Conventional Commits
  format of *every* commit in the PR, not just the squash subject (`commits.yml`), and that
  the shared tree matches upstream plus `.sync/` (`upstream-tree.yml`). DCO
  sign-off is checked by the DCO app, commit signatures by the org branch policy. Fix
  offending commits before pushing (`git commit --amend`, `git rebase --signoff`).
- **Linear history:** the org default branch policy requires it. A merge commit cannot be
  pushed to `master` - never resync upstream with `git merge`.
- **PR process:** open a PR against `master`; one approval is required and self-approval is
  not allowed.
- **Upstream recipe changes belong upstream.** Fix recipes in
  `conan-io/conan-center-index` and pick the fix up on the next resync.

## Build & Test Commands

```bash
# One-time client setup
conan config install ./.config/global.conf

# `local` must come before `oc` so recipes from this checkout beat the published ones
conan remote add local .
conan remote remove conancenter

# The two `oc` lines below CANNOT WORK today - this host is NXDOMAIN. Kept for the record
# until a replacement Artifactory URL is decided. Skip them and build from `local` only.
conan remote add oc https://artifactory.owncloud-demo.com/artifactory/api/conan/conan-local
conan remote login oc "$CONAN_USER" -p "$CONAN_PASSWORD"

# Show the resolved configuration
conan remote list
conan profile show

# In a checkout of the desktop client (github.com/owncloud/client), with its profiles:
# cheap gate - resolve the dependency graph without compiling anything
conan graph info . --profile=.conan/profiles/macos-latest-armv8.conanprofile -s build_type=Release

# build all of the client's dependencies for one profile
conan install . --profile=.conan/profiles/macos-latest-armv8.conanprofile -s build_type=Release --build=missing

# Exercise a single recipe against its test_package
conan create recipes/qtkeychain/all --version=0.15.0 --build=missing

# Publish to Artifactory (blocked - see the NXDOMAIN note above)
conan upload -r oc "*" -c
```

On Windows, set `CONAN_HOME` to a short path (e.g. `D:\a\b\`) before building to stay clear
of the path length limit.

## Important Constraints

- **Never hand-edit an upstream recipe.** Send the fix upstream. If the build cannot wait,
  carry it as a patch in `.sync/patches/` (generated with `git diff`), never as an in-place
  edit: the next resync would overwrite it, so the Upstream tree check
  (`scripts/sync-upstream.sh --verify`) fails every pull request that has one. Commit the
  patch together with its result in `recipes/`: the check also fails on a patch whose result
  is missing, or on a result without its patch.
- **The Upstream tree check must be required, with up-to-date branches.** It checks a pull
  request against `master` as `master` was when the check ran. Once a sync PR merges and
  moves `.sync/upstream-commit`, an older green PR can still squash-merge cleanly and leave
  `master` failing `--verify`, and only the push run on `master` reports that, after the
  fact. So the `master` ruleset must require "Upstream tree" with "Require branches to be up
  to date before merging"; rebase a PR on `master` before merging it.
- **Resync with `scripts/sync-upstream.sh`, not by merging.** `master` requires linear
  history, and the repository squash-merges, so a merge commit is neither pushable nor
  useful. The script replaces the shared tree with upstream's, restores the recipes listed in
  `.sync/owncloud-recipes` and re-applies `.sync/patches/`. Normally the weekly
  `sync-upstream.yml` workflow runs it.
- **Upstream prunes old versions.** Upstream keeps only the newest patch release per minor,
  so a resync routinely deletes exact versions that are pinned, and builds stop resolving.
  For the pins in the ownCloud recipes, `scripts/check-pins.py` lists them with the version to
  bump to, and the sync PR stays a draft until they are bumped. Bump them on the sync PR's
  branch, because the new versions often arrive only with that sync. Nothing here checks the
  desktop client's `conanfile.py`: after every resync, re-check each `requires`/`tool_requires`
  there against the relevant `recipes/<name>/config.yml` and bump the client as needed.
- **`cmake` must stay below 4.** `recipes/extra-cmake-modules/all/conanfile.py` pins
  `cmake/[>=3.16 <4]`, so the desktop client cannot `tool_requires` a 4.x cmake.
- **Do not check `.github/`, `CONTRIBUTING.md` or `README.md` out from upstream.** Upstream's
  issue templates, PR template and `stale.yml` workflow were removed deliberately, and the
  README and contribution guidance here are ownCloud's.
- **License:** MIT, inherited from upstream. Recipes describe third-party software and each
  declares its own upstream license in `conanfile.py`; do not change either.
- **No build CI.** The PR checks only cover titles, commit messages, sign-off and the
  upstream tree; nothing verifies that a recipe resolves or builds. Any recipe or version
  change must be built locally on the affected profiles before it is proposed, and the platforms that were
  not covered must be named explicitly in the PR.

## OSPO Policy Constraints

### GitHub Actions
- **Only** use actions owned by `owncloud`, created by GitHub (`actions/*`), verified on the GitHub Marketplace, or verified by the ownCloud Maintainers.
- Pin all actions to their full commit SHA (not tags): `uses: actions/checkout@<SHA> # vX.Y.Z`
- Never introduce actions from unverified third parties.

### Dependency Management
- Dependabot is configured for automated dependency updates.
- Review and merge Dependabot PRs as part of regular maintenance.
- Do not introduce new dependencies without discussion in an issue first.

### Git Workflow
- **Rebase policy**: Always rebase; never create merge commits. Use `git pull --rebase` and `git rebase` before pushing.
- **Signed commits**: All commits **must** be PGP/GPG signed (`git commit -S -s`). The sync
  workflow's own commit on `chore/sync-upstream` is signed by GitHub: the workflow re-creates
  it through the API as the app. An unsigned commit on a head branch blocks even a squash merge.
- **DCO sign-off**: Every commit needs a `Signed-off-by` line (`git commit -s`).
- **Conventional Commits & Squash Merge**: Use the [Conventional Commits](https://www.conventionalcommits.org/) format where the repository enforces it. Many repos use squash merge, where the PR title becomes the commit message on the default branch — apply Conventional Commits format to PR titles as well. A reusable GitHub Actions workflow enforces this.

## Context for AI Agents

- This is a Conan recipe index, not an application. Almost every file here is upstream
  content that ownCloud carries rather than maintains, so the default answer to "should I
  change this file?" is no.
- The dependency versions the desktop clients get are decided in the client's
  `conanfile.py`, not here; a resync can still break the client build by removing a pinned
  version.
- Qt is the dominant dependency, and its recipe options (`qtdeclarative`, `qtshadertools`,
  `qtwayland`, `with_egl`, `with_libjpeg`, `with_odbc`, `with_pq`, ...) move between Qt
  minors. A Qt bump is never just a version string.
- Recipe changes are expensive to verify: a full Qt build takes a long time and disk is a
  real constraint. Use `conan graph info` to check resolution first, and `conan create` on a
  single recipe rather than building all of the client's dependencies when only one package
  changed.
- The `docs/` directory is upstream's recipe authoring guide and is the right reference for
  how a recipe should be written.
- Match existing recipe style, keep PRs focused, and do not refactor unrelated recipes in the
  same PR.
