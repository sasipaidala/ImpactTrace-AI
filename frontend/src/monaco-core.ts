import { useSyncExternalStore } from "react"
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

// Python uses Monaco's core worker for text analysis and diff computation.
globalThis.MonacoEnvironment = {
  getWorker: () => new EditorWorker(),
}

function subscribeTheme(update: () => void) {
  const observer = new MutationObserver(update)
  observer.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] })
  return () => observer.disconnect()
}

function editorTheme() {
  return document.documentElement.dataset.theme === "dark" ? "vs-dark" : "vs"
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
  return useSyncExternalStore(subscribeTheme, editorTheme)
}

export { monaco, editorOptions }
