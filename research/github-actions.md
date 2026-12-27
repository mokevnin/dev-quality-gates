# GitHub Actions: arbitre, actionlint, zizmor

Reviewed 2026-12-27 (first review 2026-10-23). Decision: **recommend arbitre alone by default.** Add zizmor only under the conditions below. Do not recommend actionlint or pinact.

arbitre was called jactionlint before v3. It is the same repository: `jdx/jactionlint` redirects to `jdx/arbitre`.

## State of the three tools

| | [arbitre](https://github.com/jdx/arbitre) | [actionlint](https://github.com/rhysd/actionlint) | [zizmor](https://github.com/zizmorcore/zizmor) |
|---|---|---|---|
| Purpose | Correctness, security, policy, action updates, local runs | Correctness (syntax, expressions, shellcheck) | Security audits |
| Repository created | 2026-10-05 | 2021-05-25 | 2024-08-19 |
| Last push | 2026-12-27 | 2026-07-16 | 2026-12-27 |
| Latest release | v3.2.0 (2026-12-26) | v1.7.12 (2026-03-30) | v1.33.1 (2026-11-22) |
| Stars | 527 | 4.5k | 7.4k |
| Licence | MIT | MIT | MIT |
| Archived or deprecated | No | No | No |

Figures come from the GitHub API on the review date.

## What changed in v3

Read in the [migration guide](https://github.com/jdx/arbitre/blob/main/docs/v3-migration.md) and the [release notes](https://github.com/jdx/arbitre/releases/tag/v3.0.0), except where marked as run.

- **Rewrite in Rust.** The rule IDs, messages, config keys and exit codes are documented as unchanged. Run: this repository's workflows, clean under jactionlint 2.5.0, are clean under arbitre 3.2.0.
- **New package.** Upgrading jactionlint does not install arbitre. v2 keeps the old name and gets no further changes.
- **Local runs.** `arbitre run` executes workflow jobs in a sandbox. We did not test it, and it is not part of this recommendation.

To move from jactionlint:

1. Replace the package. In mise: `arbitre` instead of `jactionlint`. Its registry has arbitre since mise 2026.12.11. Do not carry the `workflow` option over: with `workflow = "release-v3.yaml"` a clean install of 3.2.0 fails the signature check, because the release is signed from `main` and not from a tag. Plain `arbitre = "3.2.0"` installs and is verified against the registry's identity.
2. If mise installed jactionlint on that machine before, run `mise packslip forget github.com/jdx/jactionlint` once, because v3 is signed by another workflow.
3. Rename `.github/jactionlint.yaml` and the `# jactionlint ignore=` comments. v3 still reads both with a warning; v4 will not.
4. Rename `.github/jactionlint-baseline.json` and the `JACTIONLINT_*` variables. v3 does **not** read them, so findings hidden by an old baseline come back.
5. In hk, use `Builtins.arbitre`, available since hk 2.18.0.
6. Rewrite `--format` Go templates in Tera. Replace the pre-commit hook of the repository with a local one: v3 publishes none.

## What arbitre covers

Sources: its [README](https://github.com/jdx/arbitre#readme), [docs/actionlint.md](https://github.com/jdx/arbitre/blob/main/docs/actionlint.md), [docs/zizmor-parity.md](https://github.com/jdx/arbitre/blob/main/docs/zizmor-parity.md) and [docs/update.md](https://github.com/jdx/arbitre/blob/main/docs/update.md).

- **actionlint:** it started as a fork and covers its checks (the `correctness` profile); it adds rules for more mistakes.
- **zizmor:** it has a rule for each audit of zizmor 1.33.1, with the same ID except `unsound-condition` (reported as `if-always-true`) and `unsafe-checkout` (a finding of `untrusted-checkout`). It also adds its own rules, such as `missing-timeout`, `require-shell`, `mutable-runner-label` and `unused-needs`.
- **Fixes:** `--fix` and `--diff`. With `--online`, `unpinned-uses` is fixed by replacing the tag with its commit SHA and a version comment.
- **Updates:** `arbitre update` moves actions to newer releases, with a cooldown (`--min-age`), SHA pinning (`--freeze`) and a gate (`--check`).
- **Adoption:** profiles (`correctness`, `default`, `pedantic`), a baseline that fails only on new findings, `# zizmor: ignore[...]` comments honoured. `zizmor.yml` is not read.
- **Network:** the checks are offline unless `--online`; `update` always asks GitHub.
- **Output:** text, JSON, JSONL, SARIF, GitHub annotations. Exit code 1 on findings of level `error`.

## arbitre against zizmor, our run

Run on 2026-12-27: arbitre 3.2.0 and zizmor 1.33.1, both offline and without ignores or config, on the 766 workflow files of 24 public repositories (React, Kubernetes minikube, PyTorch, Node.js and others, none by the author of arbitre). [corpus.json](fixtures/arbitre-zizmor/corpus.json) pins the commits and [run.py](fixtures/arbitre-zizmor/run.py) reproduces the table. A finding counts as covered when arbitre reports a mapped rule in the same file within 3 lines.

| zizmor audit (default persona) | Findings | Missed by arbitre `default` | Missed by arbitre `pedantic` |
|---|---|---|---|
| All | 3341 | 1696 | 155 |
| `self-repository` | 1204 | 1204 | 0 |
| `artipacked` | 312 | 173 | 59 |
| `template-injection` | 264 | 159 | 0 |
| `cache-poisoning` | 93 | 81 | 63 |
| `excessive-permissions` | 202 | 41 | 17 |
| `unpinned-images` | 37 | 20 | 1 |
| `github-env` | 10 | 10 | 10 |
| `dangerous-triggers` | 75 | 3 | 0 |
| `use-trusted-publishing` | 2 | 2 | 2 |
| `adhoc-packages`, `unsafe-checkout`, `unsound-condition` | 41 | 3 | 3 |
| Eight other audits, `unpinned-uses` and `secrets-inherit` among them | 1101 | 0 | 0 |

**A rule for each audit does not mean the same findings by default.** The `default` profile covers half of what zizmor reports by default, or 77% without `self-repository`, a low-severity style audit. The `pedantic` profile covers 95%.

We read the code behind the misses of high severity:

- **`template-injection`, 17 of high severity and confidence.** None is controlled by an outsider: `github.actor`, `head_sha`, `ref_type`, the repository name, and inputs of type `choice`. `pedantic` reports them all.
- **`cache-poisoning`.** zizmor grades all 81 as low confidence. Most are workflows that also run on pull requests and branches. In the release workflows of Vue and Rails, zizmor reports a `setup-node` step without a `cache` input, because it may cache on its own; arbitre stays silent even in `pedantic`.
- **`artipacked`.** 114 of the 173 are `actions/checkout` v6 or later, which arbitre reports as `persisted-credentials`, only in `pedantic`. The other 59 are in workflows that push or open pull requests, where arbitre documents that it does not report a step whose credential is used later.
- **`github-env`.** All 10 write values that GitHub sets, and the repository ignores them with that reason.
- **`unsound-condition`.** zizmor is wrong here. It calls `if: |` followed by `${{ }}` always true, but GitHub [trims trailing newlines](https://github.blog/changelog/2026-01-29-github-actions-smarter-editing-clearer-debugging-and-a-new-case-function/) since January 2026.
- **`unsafe-checkout`.** One step in PyTorch, in a `workflow_run` workflow. arbitre [treats](https://github.com/jdx/arbitre/blob/main/docs/checks.md#check-untrusted-checkout) the `if:` conditions and the `environment:` of its jobs as gates; with both removed, it reports the step. zizmor reports it either way. For `workflow_run`, arbitre also reads the workflow named in `workflows:`, so check the whole repository and not a single file.

In the other direction, the `default` profile reported problems that zizmor has no audit for, such as 829 jobs without a timeout, 69 pipelines without `pipefail` and 36 unverified downloads. We did not review those for false positives.

On zizmor's own test workflows (206 files) arbitre `pedantic` reported nothing for `unsafe-checkout` in 2 of 2 files, `obfuscation` in 4 of 5, `cache-poisoning` in 4 of 21, `use-trusted-publishing` in 2 of 15 and `template-injection` in 1 of 28 (a value behind a YAML anchor).

The maintainer's [own figures](https://github.com/jdx/arbitre/blob/main/docs/zizmor-measurements.md) (92.8% and 95.7%) are for the `pedantic` profile, jactionlint v2 and zizmor 1.30.1. Our 95% for v3 agrees with them.

**What to do with this:** keep the `default` profile for most repositories. Where a workflow publishes releases or handles pull requests from forks with secrets, set `profile: pedantic`, or at least turn on `persisted-credentials`, and consider zizmor as the second opinion.

## Known gaps against zizmor

From the parity page, "Known gaps":

- No offline `archived-uses` (arbitre needs `--online`).
- No pre-commit configuration audit and no language-server mode.
- No per-finding confidence grading.
- `bot-conditions` does not report a negated bot test.
- `ref-version-mismatch` does not check a comment that names a branch.
- Some rules report at a different line than zizmor.

## When to add zizmor

Add [zizmor](https://github.com/zizmorcore/zizmor) next to arbitre if one of these applies:

- you want a second, independent implementation for security-critical repositories;
- you need archived-action detection with no network access;
- you audit `.pre-commit-config.yaml` or want editor integration through its LSP;
- your organization already runs zizmor and relies on its persona and confidence grading.

Running both is a deliberate choice, not the default. Expect overlapping findings. [sphericon](https://github.com/getsphericon/sphericon) ran both and [dropped zizmor and pinact](https://github.com/getsphericon/sphericon/commit/6837496e465fae75b7fba27fbcf412e53802a249) after moving to arbitre 3. Run on its workflows at `2a760ec`: zizmor reports nothing by default, so it lost no finding.

## Why not actionlint

arbitre's `correctness` profile covers its checks, and the project is a continuation of it. actionlint's last release was 2026-03-30 and its last push 2026-07-16; it still works, and a repository that only wants syntax checks can keep using it. We do not recommend it for new setups. Packages named `actionlint` (for example in Homebrew core) install the original project, not the fork.

## Why not a separate pinning tool

[pinact](https://github.com/suzuki-shunsuke/pinact) pins actions to SHAs and updates them. arbitre does both. Run on 2026-12-27 with arbitre 3.2.0, on a workflow that uses `actions/checkout@v6.0.0`:

| Command | Result |
|---|---|
| `arbitre --online --diff` | Pins v6.0.0 to its commit SHA with a version comment |
| `arbitre update --diff --pin-only` | The same pin, without an upgrade |
| `arbitre update --diff --freeze --min-age 7` | Moves to v7.0.1, pinned to its commit SHA |
| `arbitre update --check --freeze --min-age 7` | Exit code 1 while an update is available |

On this repository, `update --check --min-age 7` held back two `jdx/mise-action` releases younger than 7 days and exited 0.

Use pinact only if you want pinning as a standalone step without adopting the linter. Keep Dependabot or Renovate if you want update pull requests: `arbitre update` only edits files.

## Risks of this recommendation

- **Age and bus factor.** The project is under three months old, has one main maintainer, and has already been renamed and rewritten once. Review again on every major release and if releases stop.
- **The default profile is quieter than zizmor** (see our run). Someone who replaces zizmor and expects the same findings needs `pedantic`.
- **Default profile is strict.** It enforces SHA pinning, `permissions:`, timeouts and concurrency. Start with `--baseline-write` on an existing repository.

## What we did not check

The online checks of both tools, composite actions and `dependabot.yml` were not part of our run. We read the misses of high severity, not every miss, and did not measure false positives of either tool.

## Re-review triggers

- The repository owner confirmed jactionlint as the only default recommendation on 2026-10-23; this review carries that over to arbitre.
- Re-review by **2027-06-27**, or earlier on any trigger below.

- A release of zizmor or arbitre that changes rule coverage.
- arbitre inactivity for 60 days.
- An independent comparison, or a new miss of high severity in our run.
