#!/usr/bin/env python3
"""Compare blockwatch 0.22.0 against google/keep-sorted v0.11.0 and simonepri/ifttt-lint 0.11.3.

Requires Python 3, git (a full clone containing THIRD_PARTY_COMMIT), uv (for
blockwatch-cli==0.22.0), plus keep-sorted v0.11.0 and ifttt-lint 0.11.3 on PATH.
Use an empty output directory:

    python3 research/fixtures/blockwatch/run.py /tmp/blockwatch-results
"""

import io
import json
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

FIXTURES = Path(__file__).resolve().parent
REPO_ROOT = FIXTURES.parents[2]
THIRD_PARTY_COMMIT = "8f1e2f30592d72a11ccb84f657c4c5da532feb65"

if len(sys.argv) != 2:
    raise SystemExit("Pass an empty output directory")
OUTPUT = Path(sys.argv[1]).resolve()
if OUTPUT.exists() and any(OUTPUT.iterdir()):
    raise SystemExit("Use an empty output directory")
OUTPUT.mkdir(parents=True, exist_ok=True)
WORK = OUTPUT / "work"

BW = ["uv", "tool", "run", "--from", "blockwatch-cli==0.22.0", "blockwatch"]
KS = ["keep-sorted"]
IFTTT = ["ifttt-lint"]


def sh(cmd, cwd, text=None, check=False):
    res = subprocess.run(cmd, cwd=cwd, input=text, capture_output=True, text=True)
    if check and res.returncode != 0:
        raise SystemExit(f"{cmd}: exit {res.returncode}\n{res.stdout}{res.stderr}")
    return res


def check_version(cmd, expected):
    out = sh([*cmd, "--version"], OUTPUT, check=True).stdout.strip()
    print(out, flush=True)
    if expected not in out:
        raise SystemExit(f"Expected {expected!r} from {cmd}, got {out!r}")


def commit(repo, message):
    if not (repo / ".git").exists():
        sh(["git", "init", "-q"], repo, check=True)
    sh(["git", "add", "."], repo, check=True)
    sh(
        ["git", "-c", "user.name=fixture", "-c", "user.email=fixture@example.invalid",
         "commit", "-q", "-m", message],
        repo,
        check=True,
    )


summary = []


def expect(name, cmd, cwd, code, text=None):
    res = sh(cmd, cwd, text=text)
    (OUTPUT / f"{name}.stdout").write_text(res.stdout)
    (OUTPUT / f"{name}.stderr").write_text(res.stderr)
    summary.append({"case": name, "exit": res.returncode})
    print(f"{name}: exit={res.returncode}", flush=True)
    if res.returncode != code:
        raise SystemExit(f"{name}: exit {res.returncode}, expected {code}\n{res.stdout}{res.stderr}")
    return res


check_version(BW, "blockwatch 0.22.0")
check_version(KS, "167f8ca")
check_version(IFTTT, "ifttt-lint 0.11.3")

# 1. Cross-file value sync without a diff (`same-as` + commentless JSON via blockwatch.toml)
sync = WORK / "sync"
shutil.copytree(FIXTURES / "sync", sync)
commit(sync, "init synced port")

clean = expect("sync-clean-sarif", [*BW, "--format", "sarif"], sync, 0)
assert json.loads(clean.stderr)["runs"][0]["results"] == []

(sync / "app/settings.py").write_text("PORT = 9090\n")
commit(sync, "bump port only in settings.py")

drift = expect("sync-drift-json", BW, sync, 1)
assert set(json.loads(drift.stderr)) == {"Dockerfile", "deploy.json"}

drift_sarif = expect("sync-drift-sarif", [*BW, "--format", "sarif"], sync, 1)
assert len(json.loads(drift_sarif.stderr)["runs"][0]["results"]) == 2

expect("sync-drift-ifttt-lint", [*IFTTT, "--diff", "HEAD~1...HEAD", "--format", "json"], sync, 0)

# 2. Diff coupling without tags in docs/roles.md: whole-file (ifttt-lint) vs heading section (blockwatch)
DOCS_BASE = "# Overview\n\nIntro.\n\n# Roles\n\n- admin\n"
DOCS_WRONG_SECTION = "# Overview\n\nUpdated intro.\n\n# Roles\n\n- admin\n"
DOCS_ROLES_UPDATED = "# Overview\n\nUpdated intro.\n\n# Roles\n\n- admin\n- editor\n"

bw_repo = WORK / "coupling-bw"
(bw_repo / "src").mkdir(parents=True)
(bw_repo / "docs").mkdir(parents=True)
(bw_repo / "src/roles.py").write_text('# <block name="roles" affects="docs/roles.md#/Roles">\nROLES = ["admin"]\n# </block>\n')
(bw_repo / "docs/roles.md").write_text(DOCS_BASE)
commit(bw_repo, "init")

(bw_repo / "src/roles.py").write_text('# <block name="roles" affects="docs/roles.md#/Roles">\nROLES = ["admin", "editor"]\n# </block>\n')
commit(bw_repo, "edit code only")
diff1 = sh(["git", "diff", "--patch", "HEAD~1...HEAD"], bw_repo, check=True).stdout
bw_fail1 = expect("coupling-bw-code-only-fail", [*BW, "--diff"], bw_repo, 1, text=diff1)
assert json.loads(bw_fail1.stderr)["src/roles.py"][0]["code"] == "affects"

(bw_repo / "docs/roles.md").write_text(DOCS_WRONG_SECTION)
commit(bw_repo, "edit unrelated doc section")
diff2 = sh(["git", "diff", "--patch", "HEAD~2...HEAD"], bw_repo, check=True).stdout
bw_fail2 = expect("coupling-bw-wrong-section-fail", [*BW, "--diff"], bw_repo, 1, text=diff2)
assert json.loads(bw_fail2.stderr)["src/roles.py"][0]["code"] == "affects"

(bw_repo / "docs/roles.md").write_text(DOCS_ROLES_UPDATED)
commit(bw_repo, "update Roles section")
diff3 = sh(["git", "diff", "--patch", "HEAD~3...HEAD"], bw_repo, check=True).stdout
expect("coupling-bw-roles-pass", [*BW, "--diff"], bw_repo, 0, text=diff3)

ifttt_repo = WORK / "coupling-ifttt"
(ifttt_repo / "src").mkdir(parents=True)
(ifttt_repo / "docs").mkdir(parents=True)
(ifttt_repo / "src/roles.py").write_text('# LINT.IfChange\nROLES = ["admin"]\n# LINT.ThenChange(//docs/roles.md)\n')
(ifttt_repo / "docs/roles.md").write_text(DOCS_BASE)
commit(ifttt_repo, "init")

(ifttt_repo / "src/roles.py").write_text('# LINT.IfChange\nROLES = ["admin", "editor"]\n# LINT.ThenChange(//docs/roles.md)\n')
commit(ifttt_repo, "edit code only")
ifttt_fail = expect("coupling-ifttt-code-only-fail", [*IFTTT, "--diff", "HEAD~1...HEAD", "--format", "json"], ifttt_repo, 1)
assert len(json.loads(ifttt_fail.stdout)["diagnostics"]) == 1
expect("coupling-ifttt-sarif", [*IFTTT, "--diff", "HEAD~1...HEAD", "--format", "sarif"], ifttt_repo, 2)

# Whole-file ThenChange(//docs/roles.md) passes on any edit to docs/roles.md;
# narrowing to a section requires LINT.IfChange/LINT.ThenChange labels inside docs/roles.md.
(ifttt_repo / "docs/roles.md").write_text(DOCS_WRONG_SECTION)
commit(ifttt_repo, "edit unrelated doc section")
expect("coupling-ifttt-wrong-section-pass", [*IFTTT, "--diff", "HEAD~2...HEAD", "--format", "json"], ifttt_repo, 0)

(ifttt_repo / "docs/roles.md").write_text(DOCS_ROLES_UPDATED)
commit(ifttt_repo, "update Roles section")
expect("coupling-ifttt-roles-pass", [*IFTTT, "--diff", "HEAD~3...HEAD", "--format", "json"], ifttt_repo, 0)

# 3. Sorted and unique block (`blockwatch` check-only vs `keep-sorted` autofix)
sort_bw = WORK / "sort-bw"
sort_bw.mkdir()
(sort_bw / "items.py").write_text('# <block name="items" keep-sorted="asc" keep-unique>\n"zebra",\n"apple",\n"apple",\n# </block>\n')
commit(sort_bw, "init")
sort_fail = expect("sort-bw-fail", BW, sort_bw, 1)
assert {v["code"] for v in json.loads(sort_fail.stderr)["items.py"]} == {"keep-sorted", "keep-unique"}

(sort_bw / "items.py").write_text('# <block name="items" keep-sorted="asc" keep-unique>\n"apple",\n"zebra",\n# </block>\n')
expect("sort-bw-pass", BW, sort_bw, 0)

sort_ks = WORK / "sort-ks"
sort_ks.mkdir()
ks_file = sort_ks / "items.py"
ks_file.write_text('# keep-sorted start\n"zebra",\n"apple",\n"apple",\n# keep-sorted end\n')
expect("sort-ks-lint-fail", [*KS, "--mode=lint", str(ks_file)], sort_ks, 1)
expect("sort-ks-fix", [*KS, "--mode=fix", str(ks_file)], sort_ks, 0)
expect("sort-ks-lint-pass", [*KS, "--mode=lint", str(ks_file)], sort_ks, 0)

# 4. Broken target reference exits 2 instead of silently passing
broken = WORK / "broken-ref"
broken.mkdir()
(broken / "app.py").write_text('# <block name="port" same-as="missing.py#/PORT">\nPORT = 8080\n# </block>\n')
commit(broken, "init")
expect("broken-ref-exits-2", BW, broken, 2)

# 5. Independent third-party repo run (dev-quality-gates at THIRD_PARTY_COMMIT, config-only)
real = WORK / "dev-quality-gates"
real.mkdir()
archive = subprocess.run(
    ["git", "-C", str(REPO_ROOT), "archive", "--format=tar", THIRD_PARTY_COMMIT],
    capture_output=True,
)
if archive.returncode != 0:
    raise SystemExit(
        f"git archive failed for {THIRD_PARTY_COMMIT} (run from a full clone):\n"
        f"{archive.stderr.decode(errors='replace')}"
    )
with tarfile.open(fileobj=io.BytesIO(archive.stdout), mode="r:") as tar:
    tar.extractall(real, filter="data")
shutil.copy(FIXTURES / "dev-quality-gates/blockwatch.toml", real / "blockwatch.toml")
commit(real, "add blockwatch.toml")

real_clean = expect("third-party-clean", [*BW, "--verbosity", "summary"], real, 0)
assert "2 blocks" in real_clean.stdout and "2 checks" in real_clean.stdout, real_clean.stdout
mise = real / "mise.toml"
mise.write_text(mise.read_text().replace("2.11.1", "2.12.0", 1))
real_drift = expect("third-party-drift", BW, real, 1)
assert set(json.loads(real_drift.stderr)) == {"hk.pkl"}

(OUTPUT / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
print(f"All {len(summary)} checks passed.", flush=True)
