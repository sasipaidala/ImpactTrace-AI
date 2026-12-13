import { useRef, useLayoutEffect, useState } from "react"
import { Check, Trash2, X } from "lucide-react"
import { Dialog, ErrorBox } from "./ui"
import { useAction } from "./hooks"
import { Orbit } from "./Orbit"

export function SplitConfirm({ subject, detail, onClose, onConfirm }: {
  subject: "repository" | "report"; detail: string; onClose: () => void; onConfirm: () => Promise<void>
}) {
  const request = useAction()
  const [done, setDone] = useState(false)
  const receipt = useRef<HTMLButtonElement>(null)
  useLayoutEffect(() => { if (done) receipt.current?.focus() }, [done])
  const label = subject === "report" ? "Report" : "Repository"
  return <Dialog title={done ? label + " deleted" : "Delete " + subject + "?"} pending={request.busy} onClose={onClose}>
    {!done && <p>{detail}</p>}
    {request.error && <ErrorBox message={request.error}/>}
    <div className="split-confirm" data-complete={done}>
      <span aria-hidden="true" className="neck"/>
      {done ? <button type="button" className="optic receipt" ref={receipt} onClick={onClose}>
        <Check size={17}/>{label} deleted · Done<span className="glints" aria-hidden="true"/>
      </button> : <>
        <button type="button" className="optic cancel" data-dialog-focus disabled={request.busy} onClick={onClose}>
          <X size={16}/>Cancel
        </button>
        <button type="button" className="optic confirm" disabled={request.busy} onClick={() => void request.run(async () => {
          await onConfirm()
          setDone(true)
        })}>{request.busy ? <Orbit/> : <Trash2 size={16}/>}Delete {subject}</button>
      </>}
    </div>
    <span role="status" className="sr-only">{request.busy ? "Deleting " + subject : done ? label + " deleted" : ""}</span>
  </Dialog>
}
