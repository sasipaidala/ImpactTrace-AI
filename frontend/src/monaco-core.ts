import { useLayoutEffect, useSyncExternalStore } from "react"
import * as monaco from "monaco-editor/editor/editor.api.js"
import "monaco-editor/editor/browser/coreCommands.js"
import "monaco-editor/features/bracketMatching/register.js"
import "monaco-editor/features/clipboard/register.js"
import "monaco-editor/features/codicon/register.js"
import "monaco-editor/features/contextmenu/register.js"
import "monaco-editor/features/find/register.js"
import "monaco-editor/features/folding/register.js"
import "monaco-editor/features/gotoLine/register.js"
import "monaco-editor/features/indentation/register.js"
import "monaco-editor/features/readOnlyMessage/register.js"
import "monaco-editor/features/toggleTabFocusMode/register.js"
import "monaco-editor/features/tokenization/register.js"
import "monaco-editor/languages/definitions/python/register.js"
import EditorWorker from "monaco-editor/editor/editor.worker.js?worker"

import "monaco-editor/languages/definitions/javascript/register.js"
import "monaco-editor/languages/definitions/typescript/register.js"

import "monaco-editor/languages/definitions/java/register.js"
import "monaco-editor/languages/definitions/cpp/register.js"

export function syntax(path: string) {
  if (/\.java$/i.test(path)) return "java"
  if (/\.(?:c|h|cc|cpp|cxx|hh|hpp|hxx)$/i.test(path)) return "cpp"
  return /\.(?:[cm]?ts|tsx)$/i.test(path) ? "typescript" : /\.py$/i.test(path) ? "python" : "javascript"
}

// Syntax highlighting uses Monaco's core worker for text analysis and diff computation.
globalThis.MonacoEnvironment = {
  getWorker: () => new EditorWorker(),
}

function subscribeTheme(update: () => void) {
  const observer = new MutationObserver(update)
  observer.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] })
  return () => observer.disconnect()
}

function editorTheme() {
  return document.documentElement.dataset.theme === "dark" ? "trace-obsidian" : "trace-mocha"
}

// Monaco needs concrete hex values. Read the resolved palette once per scheme.
const registered = new Set<string>()
function registerTheme(name: string) {
  if (registered.has(name)) return
  const tokens = getComputedStyle(document.documentElement)
  const color = (key: string) => tokens.getPropertyValue("--" + key).trim()
  monaco.editor.defineTheme(name, {
    base: name === "trace-obsidian" ? "vs-dark" : "vs",
    inherit: true,
    rules: [
      { token: "", foreground: color("editor-text") },
      { token: "keyword", foreground: color("editor-keyword") },
      { token: "comment", foreground: color("editor-comment"), fontStyle: "italic" },
      { token: "string", foreground: color("editor-string") },
      { token: "number", foreground: color("editor-number") },
      { token: "delimiter", foreground: color("editor-text") },
      { token: "identifier", foreground: color("editor-text") },
    ],
    colors: {
      "editor.background": color("editor-bg"),
      "editor.foreground": color("editor-text"),
      "editorLineNumber.foreground": color("subtle"),
      "editorLineNumber.activeForeground": color("brand"),
      "editorCursor.foreground": color("brand"),
      "editor.selectionBackground": color("editor-selection"),
      "editor.lineHighlightBackground": color("base"),
      "editorWidget.background": color("raised"),
      "editorWidget.foreground": color("text"),
      "editorWidget.border": color("control-border"),
      "focusBorder": color("focus"),
      "input.background": color("input"),
      "input.foreground": color("text"),
      "diffEditor.insertedTextBackground": color("success") + "32",
      "diffEditor.removedTextBackground": color("danger") + "32",
      "diffEditor.insertedLineBackground": color("success") + "14",
      "diffEditor.removedLineBackground": color("danger") + "14",
    },
  })
  registered.add(name)
}

const editorOptions: monaco.editor.IStandaloneEditorConstructionOptions = {
  automaticLayout: true,
  fontSize: 13,
  lineNumbersMinChars: 3,
  minimap: { enabled: false },
  folding: true,
  foldingStrategy: "indentation",
  showFoldingControls: "always",
  scrollBeyondLastLine: false,
  wordWrap: "on",
  links: false,
  dropIntoEditor: { enabled: false },
  tabSize: 4,
}

export function useEditorTheme() {
  const theme = useSyncExternalStore(subscribeTheme, editorTheme)
  useLayoutEffect(() => registerTheme(theme), [theme])
  return theme
}

export { monaco, editorOptions }
