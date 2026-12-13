import { useEffect, useRef } from "react"
import { observeMotion } from "./optics"

export function Orbit({ percent, direction }: { percent?: number | null; direction?: "up" | "down" }) {
  const ref = useRef<HTMLSpanElement>(null)
  useEffect(() => observeMotion(ref.current!), [])
  return <span className={"orbit " + (direction ?? "")} aria-hidden="true" ref={ref}>
    <svg width="28" height="28" viewBox="0 0 32 32" fill="none">
      <circle cx="16" cy="16" r="13" stroke="currentColor" strokeWidth="2" opacity=".18"/>
      <circle className={percent == null ? "indefinite" : ""} cx="16" cy="16" r="13" pathLength="100" stroke="currentColor"
        strokeWidth="2.4" strokeLinecap="round" transform="rotate(-90 16 16)" strokeDasharray={(percent ?? 28) + " 100"}/>
      {direction && <path d="M16 22V10m-5 5 5-5 5 5" stroke="currentColor" strokeWidth="2" strokeLinecap="round"
        transform={direction === "down" ? "rotate(180 16 16)" : undefined}/>}
    </svg>
  </span>
}
