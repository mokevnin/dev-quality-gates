#!/usr/bin/env python3
"""Reproduce the React effect-rule comparison in research/react-effects.md.

Requires Node.js and npm. The first step installs the pinned packages from
app/package.json into the output directory. Every linter runs through Oxlint 1.96.0:
its built-in react plugin, and three ESLint-style plugins loaded with jsPlugins. The
effect plugin also runs under ESLint 10.16.0 (app/eslint.config.mjs) as a baseline.

    python3 research/fixtures/react-effects/run.py /tmp/react-effects-results

app/src/cNN_*.tsx each hold one effect anti-pattern; ok01_legit_effects.tsx holds
effects that are correct (subscription with cleanup, fetch with AbortController).
"""

import json
import shutil
import subprocess
import sys
from pathlib import Path

FIXTURES = Path(__file__).resolve().parent
OUTPUT = Path(sys.argv[1]).resolve()
if OUTPUT.exists() and any(OUTPUT.iterdir()):
    raise SystemExit("Use an empty output directory")
OUTPUT.mkdir(parents=True, exist_ok=True)
WORK = OUTPUT / "work"


def sh(args, check=True):
    result = subprocess.run(args, cwd=WORK, capture_output=True, text=True)
    if check and result.returncode != 0:
        raise SystemExit(f"{args}: exit {result.returncode}\n{result.stdout}{result.stderr}")
    return result


shutil.copytree(FIXTURES / "app", WORK)
shutil.copy(FIXTURES / "recommended.oxlintrc.json", WORK / "recommended.json")
sh(["npm", "install", "--no-audit", "--no-fund"])

# Rule lists come from the installed plugins, so each config enables every rule a plugin
# ships. @eslint-react uses its strict-typescript preset; its strict-type-checked preset is
# run separately to show that type-aware rules fail under Oxlint jsPlugins.
GENERATE = r"""
import fs from "node:fs";
const cats = { correctness: "warn", suspicious: "warn", perf: "warn", pedantic: "warn", nursery: "warn" };
fs.writeFileSync("native.json", JSON.stringify({ plugins: ["react", "react-perf"], categories: cats }));
const js = (file, name, spec, rules) => fs.writeFileSync(file, JSON.stringify({
  plugins: [], categories: { correctness: "off" }, jsPlugins: [{ name, specifier: spec }],
  rules: Object.fromEntries(rules.map((r) => [r, "warn"])) }));
const load = async (n) => { const m = await import(n); return m.default ?? m; };
const prefixed = (prefix, p) => Object.keys(p.rules).map((r) => `${prefix}/${r}`);
js("effect.json", "effect", "eslint-plugin-react-you-might-not-need-an-effect",
  prefixed("effect", await load("eslint-plugin-react-you-might-not-need-an-effect")));
const eslintReact = await load("@eslint-react/eslint-plugin");
js("eslint-react.json", "@eslint-react", "@eslint-react/eslint-plugin",
  Object.keys(eslintReact.configs["strict-typescript"].rules));
js("eslint-react-typed.json", "@eslint-react", "@eslint-react/eslint-plugin",
  Object.keys(eslintReact.configs["strict-type-checked"].rules));
js("react-doctor.json", "react-doctor", "oxlint-plugin-react-doctor",
  prefixed("react-doctor", await load("oxlint-plugin-react-doctor")));
"""
sh(["node", "--input-type=module", "-e", GENERATE])
versions = {
    "node": sh(["node", "--version"]).stdout.strip(),
    "oxlint": sh(["npx", "oxlint", "--version"]).stdout.strip(),
    "eslint": sh(["npx", "eslint", "--version"]).stdout.strip(),
}
print(json.dumps(versions), flush=True)


def lint(config, *flags, plugin_errors=False):
    result = sh(["npx", "oxlint", "-c", config, "-f", "json", *flags, "src"], check=False)
    (OUTPUT / f"{config}.out.json").write_text(result.stdout)
    findings = {}
    for diagnostic in json.loads(result.stdout)["diagnostics"]:
        if not diagnostic.get("code"):
            if plugin_errors:
                return result.returncode, diagnostic["message"]
            raise SystemExit(f"{config}: plugin error\n{diagnostic['message']}")
        case = Path(diagnostic["filename"]).name.split("_")[0]
        findings.setdefault(case, set()).add(diagnostic["code"])
    return result.returncode, {case: sorted(codes) for case, codes in sorted(findings.items())}


summary = {"versions": versions, "configs": {}}
for config in ("native.json", "effect.json", "eslint-react.json", "react-doctor.json"):
    code, findings = lint(config)
    summary["configs"][config] = {"exit": code, "findings": findings}
    print(json.dumps({"config": config, "exit": code, "findings": findings}), flush=True)

# Type-aware rules get no typescript-eslint parser services under jsPlugins.
code, error = lint("eslint-react-typed.json", plugin_errors=True)
print(json.dumps({"config": "eslint-react-typed.json", "exit": code, "error": str(error)[:300]}), flush=True)
if "requires type information" not in str(error):
    raise SystemExit("eslint-react-typed.json: expected a type-information error")

# The same effect rules under ESLint, to tell plugin behaviour from the jsPlugins host.
result = sh(["npx", "eslint", "-f", "json", "src"], check=False)
(OUTPUT / "eslint.out.json").write_text(result.stdout)
eslint_findings = {}
for entry in json.loads(result.stdout):
    for message in entry["messages"]:
        case = Path(entry["filePath"]).name.split("_")[0]
        eslint_findings.setdefault(case, set()).add(message["ruleId"].replace("effect/", "effect(") + ")")
eslint_findings = {case: sorted(codes) for case, codes in sorted(eslint_findings.items())}
summary["configs"]["eslint"] = {"exit": result.returncode, "findings": eslint_findings}
print(json.dumps({"config": "eslint (effect plugin)", "exit": result.returncode, "findings": eslint_findings}), flush=True)
if eslint_findings != summary["configs"]["effect.json"]["findings"]:
    raise SystemExit("ESLint and Oxlint jsPlugins disagree on the effect plugin")

code, findings = lint("recommended.json", "--deny-warnings")
summary["configs"]["recommended.json"] = {"exit": code, "findings": findings}
print(json.dumps({"config": "recommended.json --deny-warnings", "exit": code, "findings": findings}), flush=True)


def expect(config, case, code):
    if code not in summary["configs"][config]["findings"].get(case, []):
        raise SystemExit(f"{config}: expected {code} on {case}")


expect("native.json", "c01", "react(no-deriving-state-in-effects)")
expect("native.json", "c01", "react(set-state-in-effect)")
expect("effect.json", "c06", "effect(no-event-handler)")
expect("effect.json", "c08", "effect(no-pass-live-state-to-parent)")
expect("eslint-react.json", "c09", "@eslint-react(web-api-no-leaked-interval)")
expect("react-doctor.json", "c10", "react-doctor(prefer-use-sync-external-store)")
if summary["configs"]["recommended.json"]["exit"] != 1:
    raise SystemExit("recommended.json: expected exit 1 with --deny-warnings")
if "ok01" in summary["configs"]["recommended.json"]["findings"]:
    raise SystemExit("recommended.json: unexpected finding on ok01_legit_effects.tsx")

(OUTPUT / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
