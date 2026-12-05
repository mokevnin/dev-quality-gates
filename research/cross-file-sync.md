# Cross-file sync and block rules

Reviewed 2026-11-28. **Decision: add [blockwatch](https://github.com/mennanov/blockwatch) under Custom rules.** Record [keep-sorted](https://github.com/google/keep-sorted), [ifttt-lint](https://github.com/simonepri/ifttt-lint), and [ifchange](https://github.com/slnc/ifchange) in [not-adopted](../docs/not-adopted.md).

**Conflict of interest:** blockwatch is maintained by its author, who proposed this entry.

## The gap

None of the currently listed tools enforce cross-file value equality, cross-file change coupling between code and docs, or inline block invariants across languages:

- **ast-grep** checks one file at a time (no cross-file resolution). See [research/custom-rules.md](custom-rules.md).
- **easement** checks import-graph boundaries across four languages, not value sync or documentation coupling.
- **Conftest** runs Rego policies over config files, not cross-file code-to-doc or diff-based coupling.
- **rumdl**, **lychee**, and **typos** lint Markdown style, links, and spelling, not whether documentation matches constants or config values in code.

## Executed comparison

Ran on 2026-11-28 on macOS arm64 using pinned releases:

- **blockwatch 0.22.0** (`uv tool run --from blockwatch-cli==0.22.0 blockwatch`)
- **keep-sorted v0.11.0** (`167f8ca`, GitHub release binary)
- **ifttt-lint 0.11.3** (GitHub release archive, SHA-256 verified)

Reproduce all 19 checks with:

```sh
python3 research/fixtures/blockwatch/run.py /tmp/blockwatch-results
```

| Scenario | blockwatch 0.22.0 | ifttt-lint 0.11.3 | keep-sorted v0.11.0 |
|---|---|---|---|
| Cross-file value sync (`PORT` in `settings.py`, `Dockerfile`, and `deploy.json` via `blockwatch.toml`), clean | Exit 0; SARIF 2.1.0 with 0 results | N/A | N/A |
| Same fixture after `PORT` drifts to `9090` (no diff needed) | Exit 1; JSON and SARIF report `same-as` on `Dockerfile` and `deploy.json` | Exit 0 (no `LINT.IfChange` markers; cannot compare values) | N/A |
| Diff coupling (no tags in `docs/roles.md`): edit `src/roles.py` only | Exit 1 (`affects="docs/roles.md#/Roles"`) | Exit 1 (`LINT.ThenChange(//docs/roles.md)`) | N/A |
| Diff coupling (no tags in `docs/roles.md`): also edit unrelated `# Overview` section | Exit 1 (`#/Roles` section did not change) | Exit 0 (whole-file target passes; section targeting requires `LINT.IfChange`/`LINT.ThenChange` labels in `docs/roles.md`) | N/A |
| Diff coupling: update `# Roles` section in `docs/roles.md` | Exit 0 | Exit 0 | N/A |
| SARIF output (`--format sarif`) | Supported (SARIF 2.1.0 on stderr) | Exit 2 (`invalid value 'sarif'`) | Not supported |
| Unsorted list with duplicate item | Exit 1 (`keep-sorted` and `keep-unique`); check-only | N/A | `--mode=lint` exits 1 with JSON fix; `--mode=fix` rewrites file and exits 0 |
| Broken target reference (`missing.py#/PORT`) | Exit 2 | Not run | Not run |

### Third-party repository run

Reproduced inside [run.py](fixtures/blockwatch/run.py) against a clean archive of this repository (`mokevnin/dev-quality-gates`) at commit `8f1e2f30592d72a11ccb84f657c4c5da532feb65` using [dev-quality-gates/blockwatch.toml](fixtures/blockwatch/dev-quality-gates/blockwatch.toml) (no source files edited). The config checks two real version links:

- `hk` version in `hk.pkl` (`v2.11.1` / `hk@2.11.1` across `amends` and `import`) matches `mise.toml#/tools/hk/version`;
- Node major version in `package.json#/engines/node` (`>=26`) matches `mise.toml#/tools/node`.

Results:

- Clean tree (`blockwatch --verbosity summary`): exit 0 — `2/103 files, 2 blocks (0 unchecked, 0 need --diff), 2 checks, 0 violations`.
- Bumping `hk` from `2.11.1` to `2.12.0` in `mise.toml` without updating `hk.pkl`: exit 1, reporting `hk.pkl:hk-version` disagrees with `mise.toml#/tools/hk/version` (`["2.11.1"] != ["2.12.0"]`).

## Alternatives (run and read)

| Tool | Last release | Last push | Licence | Stars | Comparison |
|---|---|---|---|---|---|
| [blockwatch](https://github.com/mennanov/blockwatch) | [v0.22.0](https://github.com/mennanov/blockwatch/releases/tag/v0.22.0) (2026-11-26) | 2026-11-26 | [MIT](https://github.com/mennanov/blockwatch/blob/v0.22.0/LICENSE) | 34 | **Ran.** Rust single binary. Cross-file `same-as` (no diff needed) and `affects` (diff-based), symbol targets (`file#/symbol`), `blockwatch.toml` virtual blocks for commentless files like JSON, plus `keep-sorted`, `keep-unique`, `line-pattern`, `line-count`, `check-lua`, and optional `check-ai`. JSON and SARIF 2.1.0 output. Check-only (no autofix). |
| [keep-sorted](https://github.com/google/keep-sorted) | [v0.11.0](https://github.com/google/keep-sorted/releases/tag/v0.11.0) (2026-11-14) | 2026-11-20 | Apache-2.0 | 406 | **Ran.** Go binary. Stronger when you only want sorted/deduplicated blocks because `--mode=fix` rewrites files in place and `--mode=lint` outputs JSON replacements. Does not check cross-file sync, diff coupling, regex, or custom rules. |
| [ifttt-lint](https://github.com/simonepri/ifttt-lint) | [v0.11.3](https://github.com/simonepri/ifttt-lint/releases/tag/v0.11.3) (2026-10-26) | 2026-10-26 | MIT | 30 | **Ran.** Rust binary implementing Google's `LINT.IfChange`/`LINT.ThenChange` comments with git and jj diff support and JSON output. Whole-file targets (`//path`) need no marker in the target file; sub-file targets (`//path:label`) require labels in the target. Diff coupling only: no diff-free value equality, no symbol targets, no config blocks for JSON, and no SARIF. |
| [ifchange](https://github.com/slnc/ifchange) | [v0.3.3](https://github.com/slnc/ifchange/releases/tag/v0.3.3) (read only) | 2026-11-28 | MIT | 7 | **Read only.** Smaller `LINT.IfChange`/`LINT.ThenChange` implementation; same scope limits as `ifttt-lint`. |

Repository figures are from `gh api` on 2026-11-28.

Claims **read** from [blockwatch docs](https://github.com/mennanov/blockwatch/blob/v0.22.0/docs/cli.md), [symbols](https://github.com/mennanov/blockwatch/blob/v0.22.0/docs/symbols.md), and [validators](https://github.com/mennanov/blockwatch/blob/v0.22.0/docs/validators/README.md) (not executed in the fixture): 39 supported languages, `--suppress`, `--suppress-from`, `severity`, `line-pattern`, `line-count`, `check-lua`, `check-ai`, `blockwatch skill`, and the GitHub Action (`mennanov/blockwatch-action@v1`).

## Currency and open issues

Checked via `gh api` on 2026-11-28:

- Created 2025-03-14, not archived, no deprecation notice or fork/successor, MIT licence.
- Latest release: [v0.22.0](https://github.com/mennanov/blockwatch/releases/tag/v0.22.0) on 2026-11-26 (five releases in two weeks from `v0.19.1` on 2026-11-13 to `v0.22.0`); 2 contributors, 34 stars.
- Open bug issues: [#138](https://github.com/mennanov/blockwatch/issues/138) (passing paths before `list` runs validation instead of `list`) and [#151](https://github.com/mennanov/blockwatch/issues/151) (git hooks check untracked files). Open feature request [#169](https://github.com/mennanov/blockwatch/issues/169) tracks `--fix` for sorting and deduplication.

## Limitations

- **Maintained by its author, who proposed this entry**; pre-1.0 (`v0.22.0`), small user base (34 stars), and effectively one maintainer.
- **High pre-1.0 release churn:** five releases in two weeks (`v0.19.1` to `v0.22.0`), so breaking changes before 1.0 are likely; pin the version.
- **No autofix yet:** `keep-sorted` can fix unsorted blocks in place; `blockwatch` only reports them ([#169](https://github.com/mennanov/blockwatch/issues/169)).
- **No baseline file:** existing violations are suppressed per address (`--suppress` / `--suppress-from`) or lowered with `severity="warning"`.

Note for CI wiring: JSON diagnostics and SARIF logs write to `stderr` (`blockwatch --format sarif 2> blockwatch.sarif`), and all core validators run offline (`check-ai` only runs if a block opts in).

## Decision

Add **blockwatch** under **Custom rules** for cross-file value sync, code-to-doc change coupling, and inline block invariants. Keep **keep-sorted**, **ifttt-lint**, and **ifchange** in [not-adopted](../docs/not-adopted.md), noting that `keep-sorted` remains the right pick when you only need auto-formatted sorted blocks.
