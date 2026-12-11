import { createContext, useCallback, useContext, useSyncExternalStore, type ReactNode } from "react"
import { LazyMotion, MotionConfig } from "motion/react"

const ReducedMotion = createContext(false)
const easing = [0.2, 0, 0, 1] as const
const normalTransition = { duration: .16, ease: easing }
const reducedTransition = { duration: 0, ease: easing }
const reveal = { initial: { opacity: .9 }, animate: { opacity: 1 } }
const immediate = { initial: false as const }
const loadAnimationFeatures = () => import("./motion-features").then(module => module.default)

export function useMediaQuery(query: string) {
  const subscribe = useCallback((notify: () => void) => {
    const media = matchMedia(query)
    media.addEventListener("change", notify)
    return () => media.removeEventListener("change", notify)
  }, [query])
  const current = useCallback(() => matchMedia(query).matches, [query])
  return useSyncExternalStore(subscribe, current)
}

export function WorkspaceMotion({ children }: { children: ReactNode }) {
  const reduced = useMediaQuery("(prefers-reduced-motion: reduce)")
  return <ReducedMotion.Provider value={reduced}>
    <LazyMotion features={loadAnimationFeatures} strict>
      <MotionConfig reducedMotion={reduced ? "always" : "never"} transition={reduced ? reducedTransition : normalTransition}>
        {children}
      </MotionConfig>
    </LazyMotion>
  </ReducedMotion.Provider>
}

export function useReducedWorkspaceMotion() {
  return useContext(ReducedMotion)
}

export function useReveal() {
  return useReducedWorkspaceMotion() ? immediate : reveal
}
