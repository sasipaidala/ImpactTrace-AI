import { useLayoutEffect, useRef } from "react"
import "monaco-editor/features/diffEditor/register.js"
import { editorOptions, monaco, syntax, useEditorTheme } from "./monaco-core"

const options: monaco.editor.IDiffEditorConstructionOptions = {
  ...editorOptions,

  originalEditable: false,
  renderSideBySide: true,
  renderSideBySideInlineBreakpoint: 720,
  useInlineViewWhenSpaceIsLimited: true,
  diffWordWrap: "on",
}

export function SimulationDiff({ path, original, proposed, readOnly, onMount }: {
  path: string
  original: string
  readOnly: boolean
  proposed?: string
  onMount?: (editor: monaco.editor.IStandaloneDiffEditor) => void
}) {
  const theme = useEditorTheme()
  const label = { python:"Python", typescript:"TypeScript", javascript:"JavaScript", java:"Java", cpp:/\.(?:c|h)$/i.test(path) ? "C/C++" : "C++" }[syntax(path)]
  const frame = useRef<HTMLDivElement>(null)
  const editor = useRef<monaco.editor.IStandaloneDiffEditor>(null)

  useLayoutEffect(() => {
    if (!frame.current) return
    const widget = monaco.editor.createDiffEditor(frame.current, { ...options, originalAriaLabel:"Original "+label, modifiedAriaLabel:"Proposed "+label })
    const models = {
      original: monaco.editor.createModel(original, syntax(path)),
      modified: monaco.editor.createModel(proposed ?? original, syntax(path)),
    }
    widget.setModel(models)
    editor.current = widget
    onMount?.(widget)
    return () => {
      editor.current = null
      widget.setModel(null)
      widget.dispose()
      models.original.dispose()
      models.modified.dispose()
    }
  }, [original, proposed, onMount, path, label])

  useLayoutEffect(() => {
    monaco.editor.setTheme(theme)
    editor.current?.updateOptions({ ...options, readOnly })
    editor.current?.getOriginalEditor().updateOptions({ ariaLabel:"Original "+label })
    editor.current?.getModifiedEditor().updateOptions({ ariaLabel:"Proposed "+label })
  }, [original, onMount, theme, readOnly, label])

  return <div className="monaco-frame monaco-diff-frame" ref={frame}/>
}
