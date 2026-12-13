import { useLayoutEffect, useRef } from "react"
import { observeMotion, spring } from "./optics"
import { useReducedWorkspaceMotion } from "./workspace-motion"

// One non-interactive surface follows the real link in the nav's scroll coordinates.
export function NavigationLens({ page, compact, open }: { page: string; compact: boolean; open: boolean }) {
  const lens = useRef<HTMLSpanElement>(null)
  const reduced = useReducedWorkspaceMotion()
  const position = useRef({ x: 0, velocity: 0, group: null as HTMLElement | null })

  useLayoutEffect(() => {
    const glass = lens.current!
    const nav = glass.parentElement!
    const active = nav.querySelector<HTMLElement>('a[aria-current="page"]')
    glass.hidden = !active || !open
    if (!active || !open) { position.current.group = null; return }
    const group = active.parentElement!
    const state = position.current
    let frame = 0, last = 0
    let target = active.offsetTop, navHeight = nav.clientHeight
    const jump = state.group !== group
    const animate = !!state.group && !reduced && navigator.hardwareConcurrency > 2
    state.group = group
    let separation = jump && animate ? 1 : 0
    function paint() {
      const energy = Math.min(1, Math.abs(state.velocity) / 410 + separation)
      glass.style.transform = "translateY(" + state.x + "px) scale(" + (1 - .065 * energy) + "," + (1 + .21 * energy) + ")"
      glass.style.opacity = String(1 - separation)
      glass.style.setProperty("--shine", (46 + 35 * energy) + "%")
    }
    function settle() {
      cancelAnimationFrame(frame)
      frame = 0
      state.x = target
      state.velocity = separation = 0
      delete glass.dataset.moving
      paint()
    }
    function measure() {
      navHeight = nav.clientHeight
      const height = active!.offsetHeight
      target = active!.offsetTop
      glass.style.height = height + "px"
      // Scroll the nav alone, never the document or its keyboard focus.
      if (target < nav.scrollTop) nav.scrollTop = Math.max(0, target - 28)
      else if (target + height > nav.scrollTop + nav.clientHeight)
        nav.scrollTop = target + height - nav.clientHeight + 6
    }
    function tick(now: number) {
      const dt = last ? Math.min(.032, (now - last) / 1000) : .016
      last = now
      spring(state, target, dt)
      separation *= Math.exp(-dt * 18)
      if (Math.abs(target - state.x) < .12 && Math.abs(state.velocity) < 2 && separation < .01) return settle()
      paint()
      frame = requestAnimationFrame(tick)
    }
    measure()
    const stop = observeMotion(nav, settle)
    if (!animate || nav.dataset.paused || (target === state.x && !jump)) settle()
    else {
      // Refract in place across headings. A continuous glide stays within one section.
      if (jump) {
        const direction = Math.sign(target - state.x)
        state.x = target - direction * 4
        state.velocity = 0
      }
      glass.dataset.moving = "true"
      paint()
      frame = requestAnimationFrame(tick)
    }
    const resize = new ResizeObserver(() => {
      if (navHeight !== nav.clientHeight || active.offsetTop !== target || active.offsetHeight !== glass.offsetHeight) {
        measure()
        settle()
      }
    })
    resize.observe(nav)
    resize.observe(active)
    for (const child of nav.querySelectorAll(".nav-group")) resize.observe(child)
    return () => { cancelAnimationFrame(frame); stop(); resize.disconnect() }
  }, [page, compact, open, reduced])
  return <span ref={lens} className="nav-lens" aria-hidden="true"/>
}
