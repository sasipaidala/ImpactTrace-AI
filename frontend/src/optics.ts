// Apply only to the animated control, never to the surrounding card or route.
export function observeMotion(element: HTMLElement, onPause?: () => void) {
  let visible = true
  function sync() {
    if (!visible || document.hidden) {
      element.dataset.paused = "true"
      onPause?.()
    } else delete element.dataset.paused
  }
  const observer = new IntersectionObserver(([entry]) => { visible = entry.isIntersecting; sync() })
  observer.observe(element)
  document.addEventListener("visibilitychange", sync)
  sync()
  return () => {
    observer.disconnect()
    document.removeEventListener("visibilitychange", sync)
  }
}
