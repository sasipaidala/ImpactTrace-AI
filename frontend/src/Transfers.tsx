import { useEffect, useId, useRef, useState, type ReactNode } from "react"
import { ArrowDownToLine, Check, FileCheck2, Upload, X } from "lucide-react"
import { download, type TransferProgress } from "./api"
import { useAction } from "./hooks"
import { Orbit } from "./Orbit"
import { ErrorBox } from "./ui"

export function FileWell({ label, title, accept, hint, file, disabled, errorId, onFile, optional }: {
  label: string; title: string; accept: string; hint: string; file: File | null; disabled: boolean
  errorId?: string; onFile: (candidate: File | null) => void; optional?: boolean
}) {
  const control = useRef<HTMLInputElement>(null)
  const id = useId()
  const [over, setOver] = useState(false)
  function choose(next: File | null) {
    if (disabled) return
    // The File object is the single source for picker, drop and repeated selection.
    if (control.current) control.current.value = ""
    onFile(next)
    setOver(false)
  }
  return <div className="file-well" data-drag={over} data-selected={!!file}
    onDragOver={event => { event.preventDefault(); if (!disabled) setOver(true) }}
    onDragLeave={event => { if (!(event.relatedTarget instanceof Node && event.currentTarget.contains(event.relatedTarget))) setOver(false) }}
    onDrop={event => { event.preventDefault(); if (event.dataTransfer.files.length) choose(event.dataTransfer.files[0]) }}>
    <span className="upload-emblem">{file ? <FileCheck2/> : <Upload/>}</span>
    <div className="file-detail">
      <strong>{file?.name ?? title}</strong>
      <small>{file && file.size.toLocaleString() + " bytes · "}{hint}</small>
      <span id={id} className="sr-only" role="status">{file ? optional ? "File selected" : "Ready to upload" : hint}</span>
    </div>
    <div className="row wrap">
      <label className="optic file-button"><span>{file ? "Replace" : "Choose file"}</span>
        <input type="file" ref={control} aria-label={label} name="file" accept={accept} required={!optional && !file}
          disabled={disabled} aria-invalid={!!errorId || undefined} aria-describedby={errorId ?? id}
          onChange={event => { if (event.target.files?.length) choose(event.target.files[0]) }}/>
      </label>
      {file && <button className="icon-button" type="button" aria-label="Remove file" disabled={disabled}
        onClick={() => { choose(null); control.current?.focus() }}><X size={17}/></button>}
    </div>
  </div>
}

export function useTransfer() {
  const action = useAction()
  const [percent, setPercent] = useState<number | null>(null)
  const [done, setDone] = useState(false)
  useEffect(() => {
    if (!done) return
    // Only clear the visual receipt. Completion is driven by the API.
    const timer = window.setTimeout(() => setDone(false), 2800)
    return () => clearTimeout(timer)
  }, [done])
  return { ...action, percent, done, reset: () => { setDone(false); action.clearError() },
    runTransfer: (work: (progress: TransferProgress) => Promise<void>) => action.run(async () => {
      setDone(false)
      setPercent(null)
      await work(setPercent)
      setDone(true)
    }),
  }
}

type Transfer = ReturnType<typeof useTransfer>

function TransferButton({ transfer, label, success, processing, direction, icon, disabled, onClick }: {
  transfer: Transfer; label: string; success: string; processing: string; direction: "up" | "down"
  icon: ReactNode; disabled?: boolean; onClick?: () => void
}) {
  const { busy, percent, done } = transfer
  const waiting = direction === "up" && percent === 100
  const current = waiting ? null : percent
  const status = waiting ? processing : (direction === "up" ? "Uploading" : "Downloading")
  return <div className="transfer" data-phase={busy ? waiting ? "processing" : "transfer" : done ? "complete" : "idle"}>
    <button className="optic transfer-button" type={onClick ? "button" : "submit"} aria-label={label}
      disabled={busy || disabled} onClick={onClick}>
      {busy ? <Orbit direction={waiting ? undefined : direction} percent={current}/> :
        done ? <><Check size={17}/>{success}<span className="glints" aria-hidden="true"/></> : <>{icon}{label}</>}
    </button>
    <span role="status" className={busy ? "transfer-label" : "sr-only"}>
      {busy ? status : done ? success : ""}
      {busy && <span role="progressbar" aria-label={status} aria-valuenow={current ?? undefined}>
        {current != null && " " + current + "%"}
      </span>}
    </span>
  </div>
}

export function UploadButton({ transfer, label, processing, success, disabled }: {
  transfer: Transfer; label: string; processing: string; success: string; disabled?: boolean
}) {
  return <TransferButton disabled={disabled} transfer={transfer} label={label} processing={processing} success={success} direction="up" icon={<Upload size={16}/>}/>
}

export function DownloadButton({ path, filename, label, disabled }: {
  path: string; filename: string; label: string; disabled?: boolean
}) {
  const transfer = useTransfer()
  return <div className="export-action">
    <TransferButton label={label} success="Download started" processing="" direction="down" transfer={transfer}
      icon={<ArrowDownToLine size={16}/>} disabled={disabled}
      onClick={() => void transfer.runTransfer(progress => download(path, filename, progress))}/>
    {transfer.error && <ErrorBox message={transfer.error}/>}
  </div>
}
