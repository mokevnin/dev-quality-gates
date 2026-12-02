// ESLint baseline for the effect plugin: the same rules as effect.json in run.py.
import tseslint from "typescript-eslint";
import effect from "eslint-plugin-react-you-might-not-need-an-effect";

export default [
  {
    files: ["src/**/*.tsx"],
    languageOptions: { parser: tseslint.parser },
    plugins: { effect },
    rules: Object.fromEntries(Object.keys(effect.rules).map((rule) => [`effect/${rule}`, "warn"])),
  },
];
