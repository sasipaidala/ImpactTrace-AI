import { useEffect, useId, useRef, useState, type ButtonHTMLAttributes, type ComponentPropsWithRef, type ReactNode } from "react"
import { AnimatePresence } from "motion/react"
import * as m from "motion/react-m"
import { AlertCircle, ArrowUpRight, Check, ChevronRight, CircleHelp, FileCode2, GitBranch, Moon, Sun, X } from "lucide-react"
import type { Theme } from "./types"
import { Orbit } from "./Orbit"
import { go } from "./hooks"
import { useReducedWorkspaceMotion, useReveal } from "./workspace-motion"

export function Brand() {
  return <NavLink to="/" className="brand">
    <svg width="35" height="35" viewBox="0 0 42 42" className="bg-action text-action-text" aria-hidden="true">
      <path d="m10 28 11-15 11 15H10" fill="none" stroke="currentColor" strokeWidth="2" strokeLinejoin="round"/>
      <g fill="currentColor"><circle cx="10" cy="28" r="4"/><circle cx="21" cy="13" r="4"/><circle cx="32" cy="28" r="4"/></g>
    </svg>
    <span>ImpactTrace <b>AI</b></span>
  </NavLink>
}

export type ThemeControls = { dark: boolean; setTheme: (theme: Theme) => void }

export function ThemeToggle({ dark, setTheme }: ThemeControls) {
  return <IconButton label={dark ? "Switch to light theme" : "Switch to dark theme"}
    onClick={() => setTheme(dark ? "light" : "dark")}>
    {dark ? <Sun size={17}/> : <Moon size={17}/>}
  </IconButton>
}

export function Button({ children, className = "", variant = "", ...props }: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: string }) {
  return <button className={"button " + variant + " " + className} {...props}>{children}</button>
}

export function NavLink({ to, children, className = "" }: { to: string; children: ReactNode; className?: string }) {
  return <a href={to} className={className} onClick={event => {
    if (!event.metaKey && !event.ctrlKey && !event.shiftKey && !event.altKey) { event.preventDefault(); go(to) }
  }}>{children}</a>
}

export function IconButton({ label, children, ...props }: ComponentPropsWithRef<"button"> & { label: string }) {
  return <button className="icon-button" aria-label={label} title={label} {...props}>{children}</button>
}

export function Flag({ children, tone = "" }: { children: ReactNode; tone?: string }) {
  return <span className={"flag " + tone}>{children}</span>
}

export function Panel({ title, caption, action, children, className = "" }: {
  title?: string; caption?: string; action?: ReactNode; children: ReactNode; className?: string;
}) {
  return <section className={"panel " + className}>
    {(title || action) && <div className="panel-head"><div>{title && <h2>{title}</h2>}{caption && <p>{caption}</p>}</div>{action}</div>}
    {children}
  </section>
}

export function Empty({ title, children, action }: { title: string; children?: ReactNode; action?: ReactNode }) {
  const reveal = useReveal()
  return <m.div className="empty" {...reveal}><div className="empty-icon"><GitBranch size={23}/></div><h3>{title}</h3>{children && <p>{children}</p>}{action}</m.div>
}

export function ErrorBox({ message, retry }: { message: string; retry?: () => void }) {
  return <div className="notice error" role="alert"><AlertCircle size={18}/><span>{message}</span>{retry && <Button onClick={retry}>Retry</Button>}</div>
}

export function FieldError({ id, children }: { id: string; children: ReactNode }) {
  return <small className="field-error" id={id} role="alert">{children}</small>
}

export function Loading({ label = "Loading analysis" }: { label?: string }) {
  const reveal = useReveal()
  return <m.div className="loading" role="status" {...reveal}><Orbit/>{label}</m.div>
}

export function Dialog({ title, onClose, children, pending }: { title: string; onClose: () => void; children: ReactNode; pending?: boolean }) {
  const ref = useRef<HTMLDialogElement>(null)
  const id = useId()
  const reveal = useReveal()
  useEffect(() => {
    const dialog = ref.current
    const trigger = document.activeElement
    dialog?.showModal()
    dialog?.querySelector<HTMLElement>("[data-dialog-focus]")?.focus()
    return () => {
      if (dialog?.open) dialog.close()
      if (trigger instanceof HTMLElement && trigger.isConnected) trigger.focus({ preventScroll: true })
    }
  }, [])
  return <dialog ref={ref} aria-labelledby={id} onCancel={event => { if (pending) event.preventDefault(); else onClose() }} onClick={event => {
    if (!pending && event.currentTarget === event.target) onClose()
  }}><m.div className="dialog-body" {...reveal}>
    <div className="row between"><h2 id={id}>{title}</h2><IconButton label="Close dialog" disabled={pending} onClick={onClose}><X size={18}/></IconButton></div>
    {children}
  </m.div></dialog>
}

export function Disclosure({ title, className, children, defer = false }: {
  title: string; className?: string; children: ReactNode; defer?: boolean
}) {
  const [open, setOpen] = useState(false)
  const reduced = useReducedWorkspaceMotion()
  return <details className={className} onToggle={event => setOpen(event.currentTarget.open)}>
    <summary>{title}</summary>
    <m.div initial={false} animate={{ opacity: open || reduced ? 1 : .88 }}>{(!defer || open) && children}</m.div>
  </details>
}

export function Crumbs({ label }: { label: string }) {
  return <nav className="crumbs" aria-label="Breadcrumb"><NavLink to="/app">Workspace</NavLink><ChevronRight size={13} aria-hidden="true"/><strong aria-current="page">{label}</strong></nav>
}

export function CodeLink({ path, line, snapshot }: { path: string; line?: number; snapshot?: string }) {
  return <NavLink to={"/app/code?path=" + encodeURIComponent(path) + (line ? "&line=" + line : "") + (snapshot ? "&snapshot=" + encodeURIComponent(snapshot) : "")} className="code-link">
    <FileCode2 size={14}/><span>{path}{line ? ":" + line : ""}</span><ArrowUpRight size={13}/>
  </NavLink>
}

export function utc(value: string | null | undefined) {
  if (!value) return "No timestamp"
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? "Invalid timestamp" : date.toLocaleString(undefined, {
    month: "short", day: "numeric", hour: "2-digit", minute: "2-digit", timeZone: "UTC",
  }) + " UTC"
}

export function Toast({ message }: { message: string }) {
  const reduced = useReducedWorkspaceMotion()
  return <AnimatePresence>
    {message && <m.div key="toast" className="toast" role="status"
      initial={reduced ? false : { opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }}
      exit={reduced ? { opacity: 1 } : { opacity: 0, y: 4 }}><Check size={17}/>{message}</m.div>}
  </AnimatePresence>
}

export function Hint({ children }: { children: ReactNode }) {
  return <div className="notice"><CircleHelp size={17}/><span>{children}</span></div>
}

export function Heading({ title, children, action }: { title: string; children?: ReactNode; action?: ReactNode }) {
  return <header className="page-intro"><div><h1>{title}</h1>{children && <p>{children}</p>}</div>{action}</header>
}
