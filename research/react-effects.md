# React effect rules in Oxlint

Reviewed 2026-12-01. **Decision: for React projects on the Oxlint entry, add `react` to its `plugins` and load `eslint-plugin-react-you-might-not-need-an-effect` through `jsPlugins`.** This configures the existing entry; it does not add a new one. React Doctor stays [not adopted](../docs/not-adopted.md): eight of its effect rules are ported from this MIT plugin, and its own extra effect rules did not outweigh its licence and overlap.

## Question

The [React Doctor review](stack-javascript.md#react-doctor-reviewed-2026-10-26) left one point open: do its React-specific rules (derived state, effects, rerenders) catch what the linter does not, and can they run without the React Doctor CLI? This note answers with a run on Oxlint 1.96.0.

## Candidates

| Plugin | Version | Licence | Activity | How it runs in Oxlint |
|---|---|---|---|---|
| Oxlint built-in `react`, `react_perf` | 1.96.0 (npm, 2026-11-30) | MIT | see [the JavaScript notes](stack-javascript.md) | `react` in `plugins`, native Rust |
| [eslint-plugin-react-you-might-not-need-an-effect](https://github.com/nickjvandyke/eslint-plugin-react-you-might-not-need-an-effect) | 1.3.4 (npm, 2026-12-01) | MIT | 1.9k stars, push 2026-12-01 | `jsPlugins` |
| [@eslint-react/eslint-plugin](https://github.com/Rel1cx/eslint-react) | 5.30.7 (npm, 2026-11-28) | MIT | 595 stars, push 2026-11-28 | `jsPlugins`, without type-aware rules |
| [oxlint-plugin-react-doctor](https://github.com/millionco/react-doctor/blob/main/packages/oxlint-plugin-react-doctor/README.md) | 0.9.23 (2026-11-13) | Modified MIT | 15.2k stars, 539 open issues | `jsPlugins` |

Rule counts (**ran**: `oxlint --rules`, and each plugin's exported `rules` object): Oxlint has 85 `react`, 4 `react_perf` and 36 `jsx_a11y` rules, all off until the plugin is listed. Setting `plugins` replaces the default set (`typescript`, `unicorn`, `oxc`): `{}` enables 111 rules, `["react"]` alone 88, and `["typescript", "unicorn", "oxc", "react"]` 142. With `react` added and default categories, its correctness rules turn on; among them are the React Compiler rules `set-state-in-effect`, `purity`, `immutability`, `refs` and `static-components`, plus `exhaustive-deps`. `no-deriving-state-in-effects` is in the `perf` category and needs to be enabled by name. The effect plugin ships 9 rules, @eslint-react 141 and the React Doctor plugin 907.

Read, not run: the React Doctor plugin README says eight of its rules are "ported 1:1" from eslint-plugin-react-you-might-not-need-an-effect, with the same rule IDs and messages.

## Executed comparison

Ran on 2026-12-01 with Node 26.14.0. The [fixture runner](fixtures/react-effects/run.py) installs the pinned packages, enables every rule of each plugin (for @eslint-react, its `strict-typescript` preset), runs `oxlint -f json` over the fixture and checks the key findings below. It also runs the effect plugin under ESLint 10.16.0 with the typescript-eslint parser and checks that the findings match Oxlint's.

```sh
python3 research/fixtures/react-effects/run.py /tmp/react-effects-results
```

Each `app/src/cNN_*.tsx` holds one anti-pattern; `ok01_legit_effects.tsx` holds correct effects (a WebSocket with cleanup, a scroll on new text, a fetch with `AbortController`). "General" means only `set-state-in-effect` fired: it sees a setState call in an effect but does not name the mistake.

| Case | Oxlint `react` | Effect plugin | @eslint-react | React Doctor plugin |
|---|---|---|---|---|
| c01 derived state in an effect | `no-deriving-state-in-effects` | `no-derived-state` | general | `no-derived-state` |
| c02 prop mirrored into state | `no-deriving-state-in-effects` | `no-derived-state` | general | `no-mirror-prop-effect` |
| c03 reset all state on prop change | general | `no-reset-all-state-on-prop-change` | general | same rule |
| c04 fetch in an effect | none | none | `web-api-no-leaked-fetch` | `no-fetch-in-effect` |
| c05 chain of effects | general | `no-chain-state-updates` | general | `no-effect-chain` |
| c06 event handled through state and an effect | none | `no-event-handler` | none for the pattern | `no-event-trigger-state` |
| c07 state initialised in an effect | general | `no-initialize-state` | general | `rendering-hydration-no-flicker` only |
| c08 data passed to the parent from an effect | none | `no-pass-live-state-to-parent` | none | same rule |
| c09 interval and listener without cleanup | none | none | `web-api-no-leaked-interval`, `-event-listener` | `effect-needs-cleanup` |
| c10 manual store subscription | none | none | none | `prefer-use-sync-external-store` |
| c11 `useState` from a prop, no effect | none | none | none | `rerender-lazy-state-init` only |
| c12 object rebuilt each render in deps | `exhaustive-deps` | `no-derived-state` | `exhaustive-deps` | `no-effect-with-fresh-deps` |
| c13 three setState calls on prop change | general | `no-adjust-state-on-prop-change` | general | same rule |
| ok01 correct effects | `exhaustive-effect-dependencies` (`suspicious`, off by default) on the scroll effect | none | none | `no-fetch-response-used-without-status-check` |

Oxlint and React Doctor also reported `react-in-jsx-scope`, `no-undef` for browser globals, and Preact preset rules on every file. These come from enabling every rule without an environment, not from the code, and are left out of the table.

With [`recommended.oxlintrc.json`](fixtures/react-effects/recommended.oxlintrc.json) (the default plugins plus `react`, `no-deriving-state-in-effects` and the nine effect rules as errors) and `--deny-warnings`, Oxlint exits 1 and reports nothing on `ok01`.

Two effect rules did not fire. `no-external-store-subscription` stayed silent on c10: its documented example calls the update function once inside the effect, and c10 reads the initial value in `useState` instead. `no-pass-data-to-parent` targets data from a hook such as `useQuery`; c08 passes local state, which `no-pass-live-state-to-parent` caught. Under ESLint the plugin gave exactly the same findings, so these gaps belong to the rules, not to the `jsPlugins` host.

Through Oxlint `jsPlugins`, @eslint-react's `strict-type-checked` preset (and exporting every rule) fails on every file with "You have used a rule which requires type information": `jsPlugins` provide no typescript-eslint parser services.

## Result

- Oxlint's built-in `react` plugin already catches setState in effects, impure render and wrong dependencies. It names derived state precisely only with `no-deriving-state-in-effects`.
- The effect plugin names the mistake in six cases where Oxlint gave nothing or only the general rule (c03, c05, c06, c07, c08, c13), with no false positive on `ok01`. React Doctor ships these same rules as ports.
- Missing cleanup (c04, c09) needs @eslint-react's `web-api-no-leaked-*` rules or React Doctor. A useful extra for projects that want it; not part of the minimum.
- Only React Doctor flagged the manual store subscription (c10) and the rebuilt dependency object by name. That is not enough to outweigh its licence, remote score and overlap.

Limits: one fixture of 14 small files that I wrote, so false-positive rates on real code are not measured. Speed was not measured. The [Oxlint JS plugins page](https://oxc.rs/docs/guide/usage/linter/js-plugins.html) still says "JS plugins are currently in alpha" (read 2026-12-01). Under ESLint only the effect plugin was run; @eslint-react and the React Doctor plugin were run only through Oxlint.
