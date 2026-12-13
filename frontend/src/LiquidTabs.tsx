import { useId, useLayoutEffect, useRef, useState, type ReactNode } from "react"
import { ChevronDown } from "lucide-react"
import { useReducedWorkspaceMotion } from "./workspace-motion"
import { observeMotion } from "./optics"

type Choice<T extends string> = { value: T; label: string; icon?: ReactNode; disabled?: boolean; description?: string }
type Props<T extends string> = {
  label: string
  options: Choice<T>[]
  value?: T
  defaultValue?: T
  onChange: (value: T) => void
  disabled?: boolean
  nativeMenu?: string
  hint?: string
}

// A capsule with two local cubic shoulders. Constant geometry cost even on wide displays.
function contour(w: number, h: number, x: number, lift: number) {
  const r = Math.min(h / 2, w / 2)
  const c = Math.max(r, Math.min(w - r, x))
  const d = Math.min(48, c - r, w - r - c)
  const b = lift * Math.min(1, d / 14)
  return [
    "M", r, 0, "H", c-d, "C", c-d/2, 0, c-d/2, -b, c, -b, "S", c+d/2, 0, c+d, 0,
    "H", w-r, "A", r, r, 0, 0, 1, w-r, h,
    "H", c+d, "C", c+d/2, h, c+d/2, h+b, c, h+b, "S", c-d/2, h, c-d, h,
    "H", r, "A", r, r, 0, 0, 1, r, 0, "Z",
  ].join(" ")
}

export function LiquidTabs<T extends string>({ label, options, value, defaultValue, onChange, disabled, nativeMenu, hint }: Props<T>) {
  const [local, setLocal] = useState(defaultValue ?? options.find(o => !o.disabled)?.value)
  const active = value ?? local
  const track = useRef<HTMLDivElement>(null)
  const lens = useRef<HTMLSpanElement>(null)
  const shell = useRef<SVGPathElement>(null)
  const geometry = useRef<{ x: number; width: number; velocity: number } | null>(null)
  const reduced = useReducedWorkspaceMotion()
  const id = useId()
  const keys = options.map(o => o.value).join("|")

  useLayoutEffect(() => {
    const host = track.current!
    const glass = lens.current!
    const outline = shell.current!
    const button = host.querySelector<HTMLButtonElement>('[aria-pressed="true"]')
    if (!button) return
    let frame = 0
    let last = 0
    let w = 0, h = 0, target = 0, width = 0
    const measure = () => {
      w = host.clientWidth
      h = host.clientHeight
      width = button.offsetWidth
      target = button.offsetLeft + width / 2
    }
    measure()
    const initial = geometry.current === null
    const state = geometry.current ??= { x: target, width, velocity: 0 }
    function paint() {
      const energy = Math.min(1, Math.abs(state.velocity) / 1050)
      const size = Math.min(w-6, state.width + Math.min(32, state.width * .3) * energy)
      const left = Math.max(3, Math.min(w - size - 3, state.x - size/2))
      glass.style.width = size + "px"
      glass.style.transform = "translateX(" + left + "px) scaleY(" + (1 - energy * .16) + ")"
      glass.style.setProperty("--shine", (50 - Math.sign(state.velocity) * energy * 29) + "%")
      outline.setAttribute("d", contour(w, h, state.x, energy * 3.4))
    }
    function settle() {
      cancelAnimationFrame(frame)
      frame = 0
      delete host.dataset.moving
      Object.assign(state, { x: target, width, velocity: 0 })
      paint()
    }
    function tick(now: number) {
      const dt = last ? Math.min((now - last) / 1000, .032) : .016
      last = now
      // Bounded substeps for stability on slow or variable-refresh devices.
      for (let n = 0; n < 4; n++) {
        state.velocity += ((target - state.x) * 410 - 32 * state.velocity) * dt / 4
        state.x += state.velocity * dt / 4
      }
      state.width += (width - state.width) * (1 - Math.exp(-19 * dt))
      if (Math.abs(target - state.x) + Math.abs(width - state.width) < .15 && Math.abs(state.velocity) < 2) return settle()
      paint()
      frame = requestAnimationFrame(tick)
    }
    const stop = observeMotion(host, settle)
    if (initial || reduced || host.dataset.paused || !w || navigator.hardwareConcurrency <= 2) settle()
    else {
      host.dataset.moving = "true"
      frame = requestAnimationFrame(tick)
    }
    const resize = new ResizeObserver(() => {
      const previous = [w, h, target, width]
      measure()
      if ([w,h,target,width].some((v,i) => v !== previous[i])) settle()
    })
    resize.observe(host)
    host.querySelectorAll("button").forEach(el => resize.observe(el))
    return () => { cancelAnimationFrame(frame); stop(); resize.disconnect() }
  }, [active, keys, reduced])

  function select(next: T) {
    if (next === active || disabled || options.find(o => o.value === next)?.disabled) return
    if (value === undefined) setLocal(next)
    onChange(next)
  }
  return <div className="liquid-selector">
    <div className="liquid-tabs" ref={track} role="group" aria-label={label} aria-describedby={hint}
      onKeyDown={event => {
        const buttons = Array.from(event.currentTarget.querySelectorAll<HTMLButtonElement>("button:enabled"))
        const index = buttons.indexOf(event.target as HTMLButtonElement)
        if (index < 0) return
        const next = ({ ArrowLeft: index - 1, ArrowRight: index + 1, Home: 0, End: buttons.length - 1 } as Record<string, number>)[event.key]
        if (next === undefined) return
        event.preventDefault()
        const button = buttons[(next + buttons.length) % buttons.length]
        button.focus()
        button.click()
      }}>
      <svg aria-hidden="true" className="liquid-shell" width="100%" height="100%">
        <defs>
          <linearGradient id={id} x2="0" y2="1">
            <stop stopColor="var(--glass-glint)"/><stop offset=".42" stopColor="var(--glass-rim)"/>
            <stop offset=".82" stopColor="var(--glass-shade)"/><stop offset="1" stopColor="var(--glass-rim)"/>
          </linearGradient>
        </defs>
        <path ref={shell} fill="var(--glass)" stroke={"url(#" + id + ")"}/>
      </svg>
      <span className="liquid-lens" aria-hidden="true" ref={lens}/>
      {options.map(o => <button key={o.value} type="button" title={o.description} aria-pressed={active === o.value}
        disabled={disabled || o.disabled} onClick={() => select(o.value)}>{o.icon}{o.label}</button>)}
    </div>
    {nativeMenu && <span className="liquid-menu">
      <ChevronDown size={16} aria-hidden="true"/>
      <select value={active} aria-label={nativeMenu} aria-describedby={hint} disabled={disabled} onChange={event => select(event.target.value as T)}>
        {options.map(o => <option key={o.value} disabled={o.disabled} value={o.value}>{o.description ?? o.label}</option>)}
      </select>
    </span>}
  </div>
}
