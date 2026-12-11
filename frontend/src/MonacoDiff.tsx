import { useLayoutEffect, useRef } from "react"
import "monaco-editor/features/diffEditor/register.js"
import { editorOptions, monaco, useEditorTheme } from "./monaco-core"

const options: monaco.editor.IDiffEditorConstructionOptions = {
  ...editorOptions,
  originalAriaLabel: "Original Python",
  modifiedAriaLabel: "Proposed Python",
  originalEditable: false,
  renderSideBySide: true,
  renderSideBySideInlineBreakpoint: 720,
  useInlineViewWhenSpaceIsLimited: true,
  diffWordWrap: "on",
}

export function SimulationDiff({ original, readOnly, onMount }: {
  original: string
  readOnly: boolean
  onMount: (editor: monaco.editor.IStandaloneDiffEditor) => void
}) {
  const theme = useEditorTheme()
  const frame = useRef<HTMLDivElement>(null)
  const editor = useRef<monaco.editor.IStandaloneDiffEditor>(null)

  useLayoutEffect(() => {
    if (!frame.current) return
    const widget = monaco.editor.createDiffEditor(frame.current, options)
    const models = {
      original: monaco.editor.createModel(original, "python"),
      modified: monaco.editor.createModel(original, "python"),
    }
    widget.setModel(models)
    editor.current = widget
    onMount(widget)
    return () => {
      editor.current = null
      widget.setModel(null)
      widget.dispose()
      models.original.dispose()
      models.modified.dispose()
    }
  }, [original, onMount])

  useLayoutEffect(() => {
    monaco.editor.setTheme(theme)
    editor.current?.updateOptions({ ...options, readOnly })
  }, [original, onMount, theme, readOnly])

  return <div className="monaco-frame monaco-diff-frame" ref={frame}/>
}
