import { useId, useState } from "react"
import "./optical-otp.css"

export type OpticalState = "idle" | "pending" | "invalid" | "verified"

export function OpticalOtpInput({ value, onChange, state, describedBy }: {
  value: string; onChange: (value: string) => void; state: OpticalState; describedBy?: string
}) {
  const id = useId()
  const [position, setPosition] = useState(0)
  return <div className="optical-otp-field">
    {state !== "verified" && <label htmlFor={id}>6-digit verification code</label>}
    <div className="optical-otp" data-state={state}>
      {state !== "verified" && <input id={id} autoFocus type="text" inputMode="numeric" autoComplete="one-time-code"
        spellCheck={false} autoCapitalize="none" value={value} readOnly={state === "pending"}
        aria-describedby={describedBy} aria-invalid={state === "invalid" || undefined}
        onFocus={event => setPosition(event.target.selectionStart ?? value.length)}
        onSelect={event => setPosition(event.currentTarget.selectionStart ?? value.length)}
        onChange={event => {
          const input = event.currentTarget
          const clean = input.value.replace(/[^0-9]/g, "").slice(0, 6)
          const cursor = input.value.slice(0, input.selectionStart ?? clean.length).replace(/[^0-9]/g, "").length
          if (input.value !== clean) input.value = clean
          input.setSelectionRange(Math.min(cursor, clean.length), Math.min(cursor, clean.length))
          setPosition(cursor)
          onChange(clean)
        }}/>}
      <div className="optical-otp-tiles" aria-hidden="true">
        {Array.from({ length: 6 }, (_, index) => <span className="optical-otp-tile" key={index}
          data-active={index === Math.min(position, 5)} data-filled={Boolean(value[index])}>
          {value[index] && <b key={value[index]}>{value[index]}</b>}
        </span>)}
      </div>
      {state === "verified" && <div className="optical-otp-capsule" role="status">
        <svg viewBox="0 0 28 28" width="28" height="28" aria-hidden="true"><path d="M5 14l6 6 12-13"/></svg>
        <span>Verified</span><i aria-hidden="true"/><i aria-hidden="true"/><i aria-hidden="true"/>
      </div>}
    </div>
  </div>
}
