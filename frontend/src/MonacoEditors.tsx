import { useEffect, useState } from "react"
import Editor, { loader } from "@monaco-editor/react"
import { editorOptions, monaco, syntax, useEditorTheme } from "./monaco-core"
import { Button, Loading } from "./ui"

loader.config({ monaco })

const sourceOptions: monaco.editor.IStandaloneEditorConstructionOptions = {
  ...editorOptions,
  ariaLabel: "Repository source",
  readOnly: true,
  domReadOnly: true,
}

export function SourceEditor({ source, line, path, onLines }: {
  path: string; source: string; line: number; onLines?: (range: { path: string; line: number; end: number } | null) => void;
}) {
  const theme = useEditorTheme()
  const [editor, setEditor] = useState<monaco.editor.IStandaloneCodeEditor | null>(null)

  useEffect(() => {
    const model = editor?.getModel()
    if (!editor || !model) return

    const lineNumber = Math.min(Math.max(1, Math.trunc(line)), model.getLineCount())
    const range = new monaco.Range(lineNumber, 1, lineNumber, 1)
    const highlight = editor.createDecorationsCollection([{
      range,
      options: { isWholeLine: true, className: "monaco-source-highlight" },
    }])
    editor.setPosition(range.getStartPosition())
    editor.revealLineInCenterIfOutsideViewport(lineNumber)
    return () => highlight.clear()
  }, [editor, line])

  useEffect(() => {
    if (!editor || !onLines) return
    const subscription = editor.onDidChangeCursorSelection(({ selection }) => onLines(selection.isEmpty() ? null : {
      path, line: selection.startLineNumber, end: selection.endLineNumber,
    }))
    return () => subscription.dispose()
  }, [editor, path, onLines])

  function runAction(id: string) {
    editor?.focus()
    void editor?.getAction(id)?.run()
  }

  return <div className="source-editor">
    <div className="code-toolbar row wrap">
      <small aria-label="Syntax language">{editor?.getModel()?.getLanguageId()}</small>
      <Button className="small" disabled={!editor} onClick={() => runAction("actions.find")}>Find in file</Button>
      <Button className="small" disabled={!editor} onClick={() => runAction("editor.action.gotoLine")}>Go to line</Button>
    </div>
    <div className="monaco-frame">
      <Editor language={syntax(path)} value={source} theme={theme} options={sourceOptions}
        saveViewState={false} onMount={setEditor} loading={<Loading label="Loading source editor"/>}/>
    </div>
  </div>
}
