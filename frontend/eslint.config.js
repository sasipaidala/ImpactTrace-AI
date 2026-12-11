export default [
  { ignores: ["dist/**"] },
  { files: ["**/*.{js,mjs}"], rules: { "no-debugger": "error", "no-dupe-keys": "error", "no-unreachable": "error" } }
]
