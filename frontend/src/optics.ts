// Bounded substeps keep both optical axes stable at variable refresh rates.
export function spring(state: { x: number; velocity: number }, target: number, dt: number) {
  for (let n = 0; n < 4; n++) {
    state.velocity += ((target - state.x) * 410 - 32 * state.velocity) * dt / 4
    state.x += state.velocity * dt / 4
  }
}

// Apply only to the animated control, never to the surrounding card or route.
export function observeMotion(element: HTMLElement, onPause?: () => void) {
  const inView = () => {
    const bounds=element.getBoundingClientRect()
    return bounds.bottom>0 && bounds.top<innerHeight && bounds.right>0 && bounds.left<innerWidth
  }
  let visible = inView()
  function sync() {
    if (!visible || document.hidden) {
      element.dataset.paused = "true"
      onPause?.()
    } else delete element.dataset.paused
  }
  const observer = new IntersectionObserver(entries => {
    visible = entries[entries.length-1].isIntersecting && inView()
    sync()
  })
  observer.observe(element)
  document.addEventListener("visibilitychange", sync)
  sync()
  return () => {
    observer.disconnect()
    document.removeEventListener("visibilitychange", sync)
  }
}
