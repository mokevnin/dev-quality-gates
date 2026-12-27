"""Compare arbitre with zizmor on the workflows of public repositories.

    mise x arbitre@3.2.0 zizmor@1.33.1 -- python3 -I research/fixtures/arbitre-zizmor/run.py WORKDIR

Downloads the workflow files of every repository in corpus.json, at its pinned commit, into WORKDIR
(kept between runs), runs both tools on them offline and prints which zizmor findings arbitre also
reports. A finding matches when arbitre reports a mapped rule in the same file within 3 lines.
`--pin` rewrites corpus.json to the current commits. Needs `gh`, signed in. Nothing downloaded is run.
"""

import collections
import concurrent.futures as cf
import json
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).parent
CORPUS = HERE / "corpus.json"
TOLERANCE = 3
# zizmor audit -> arbitre rules, where the ID differs or one audit is split into several rules.
RULES = {
    "artipacked": ["artipacked", "persisted-credentials"],
    "excessive-permissions": ["excessive-permissions", "missing-permissions"],
    "unsound-condition": ["if-always-true"],
    "unsafe-checkout": ["untrusted-checkout"],
    "unpinned-images": ["unpinned-images", "unpinned-uses"],
    "ref-version-mismatch": ["ref-version-mismatch", "missing-version-comment"],
    "hardcoded-container-credentials": ["hardcoded-container-credentials", "credentials"],
}


def graphql(repo, rev):
    owner, name = repo.split("/")
    query = """query($o:String!,$n:String!,$w:String!,$c:String!){repository(owner:$o,name:$n){
      head:object(expression:$c){oid}
      dir:object(expression:$w){... on Tree{entries{name object{... on Blob{text}}}}}}}"""
    args = ["-f", f"query={query}", "-f", f"o={owner}", "-f", f"n={name}"]
    args += ["-f", f"w={rev}:.github/workflows", "-f", f"c={rev}"]
    out = subprocess.run(["gh", "api", "graphql", *args], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)["data"]["repository"]


def fetch(work, repo, rev):
    root = work / repo.replace("/", "__") / rev[:12]
    workflows = root / ".github" / "workflows"
    if not (root / "done").exists():
        workflows.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "init", "-q", str(root)], check=True)
        for entry in graphql(repo, rev)["dir"]["entries"]:
            text = (entry["object"] or {}).get("text")
            if text and entry["name"].endswith((".yml", ".yaml")):
                (workflows / pathlib.PurePath(entry["name"]).name).write_text(text)
        (root / "done").touch()
    return root


def lint(command, root):
    files = sorted(str(p.relative_to(root)) for p in (root / ".github/workflows").iterdir())
    run = subprocess.run([*command, *files], cwd=root, capture_output=True, text=True)
    if not run.stdout.strip():
        raise SystemExit(f"{command[0]} failed in {root} ({run.returncode}):\n{run.stderr[-2000:]}")
    return json.loads(run.stdout)


def zizmor(root):
    command = ["zizmor", "--offline", "--no-config", "--no-ignores", "--no-progress", "--quiet"]
    found = set()
    for f in lint([*command, "--format=json-v1", "--persona=auditor"], root):
        primary = [x for x in f["locations"] if x["symbolic"]["kind"] == "Primary"] or f["locations"]
        where = primary[0]
        path = pathlib.PurePath(where["symbolic"]["key"]["Local"]["verbatim_path"]).name
        line = where["concrete"]["location"]["start_point"]["row"] + 1
        level = f["determinations"]["severity"], f["determinations"]["confidence"]
        found.add((f["ident"], path, line, *level, f["determinations"]["persona"]))
    return found


def arbitre(root, profile):
    # shellcheck and pyflakes findings have no zizmor counterpart and take most of the time.
    command = ["arbitre", "--no-ignores", "--format=json", f"--profile={profile}", "--shellcheck=", "--pyflakes="]
    data = lint(command, root)
    findings = data if isinstance(data, list) else data["findings"]
    return {(f["id"], pathlib.PurePath(f["filepath"]).name, f["line"]) for f in findings}


def split(theirs, ours):
    lines = collections.defaultdict(list)
    for rule, path, line in ours:
        lines[rule, path].append(line)
    hit, miss = [], []
    for f in theirs:
        audit, path, line = f[:3]
        near = (abs(n - line) for r in RULES.get(audit, [audit]) for n in lines[r, path])
        (hit if any(d <= TOLERANCE for d in near) else miss).append(f)
    return hit, miss


def compare(work, repo, rev):
    root = fetch(work, repo, rev)
    ours = {p: arbitre(root, p) for p in ("default", "pedantic")}
    result = {"files": len(list((root / ".github/workflows").iterdir())), "ours": ours}
    everything = zizmor(root)
    for persona in ("regular", "auditor"):
        theirs = {f for f in everything if persona == "auditor" or f[5] == "Regular"}
        result[persona] = {p: split(theirs, ours[p]) for p in ours}
    return repo, root, result


def main():
    if "--pin" in sys.argv:
        pins = json.loads(CORPUS.read_text())
        pins = {repo: graphql(repo, "HEAD")["head"]["oid"] for repo in pins}
        CORPUS.write_text(json.dumps(pins, indent=2) + "\n")
        return
    work = pathlib.Path(sys.argv[1]).resolve()
    pins = json.loads(CORPUS.read_text())
    with cf.ThreadPoolExecutor(6) as pool:
        results = list(pool.map(lambda x: compare(work, *x), pins.items()))
    print(f"{len(results)} repositories, {sum(r['files'] for _, _, r in results)} workflow files")
    for persona in ("regular", "auditor"):
        total = collections.Counter()
        for profile in ("default", "pedantic"):
            for _, _, r in results:
                hit, miss = r[persona][profile]
                for f in hit + miss:
                    total[profile, f[0], "all"] += 1
                    total[profile, f"severity {f[3]}", "all"] += 1
                    total[profile, "TOTAL", "all"] += 1
                for f in miss:
                    total[profile, f[0], "miss"] += 1
                    total[profile, f"severity {f[3]}", "miss"] += 1
                    total[profile, "TOTAL", "miss"] += 1
        print(f"\nzizmor persona {persona}: findings / missed by arbitre default / by arbitre pedantic")
        for name in sorted({k[1] for k in total}, key=lambda n: -total["default", n, "all"]):
            cells = total["default", name, "all"], total["default", name, "miss"], total["pedantic", name, "miss"]
            print(f"  {name:34}" + "".join(f"{c:7}" for c in cells))
    report = [
        {"root": str(root), "persona": p, "profile": q, "finding": f}
        for _, root, r in results for p in ("regular", "auditor") for q in r["ours"] for f in sorted(r[p][q][1])
    ]
    (work / "missed.json").write_text(json.dumps(report, indent=1))
    known = {rule for _, _, r in results for f in sum(r["auditor"]["pedantic"], []) for rule in RULES.get(f[0], [f[0]])}
    extra = collections.Counter(f[0] for _, _, r in results for f in r["ours"]["default"] if f[0] not in known)
    print("\narbitre default findings of rules with no zizmor finding in this corpus:")
    print("  " + ", ".join(f"{k} {v}" for k, v in extra.most_common()))


main()
