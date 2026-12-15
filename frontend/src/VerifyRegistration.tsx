import { useEffect, useState, type FormEvent } from "react"
import { api, ApiError, payload } from "./api"
import { OpticalOtpInput } from "./OpticalOtpInput"
import { Button, ErrorBox, Hint, NavLink } from "./ui"

export type RegistrationChallenge = {
  verification_required: true
  challenge_id: string
  delivery?: "accepted" | "unavailable"
  expires_at: number | null
  flow_expires_at: number
  resend_at: number
  resends_left: number
  server_time: number
}

export function VerifyRegistration({ initial, restart, acceptReset }: {
  initial: RegistrationChallenge; restart: () => void; acceptReset?: (token: string) => void
}) {
  const endpoint = acceptReset ? "/auth/recovery" : "/auth/register"
  const [challenge, setChallenge] = useState(initial)
  const [offset, setOffset] = useState(() => initial.server_time - Date.now() / 1000)
  const [clock, setClock] = useState(() => Date.now() / 1000)
  const [code, setCode] = useState("")
  const [pending, setPending] = useState<"verify" | "resend" | null>(null)
  const [verified, setVerified] = useState(false)
  const [invalid, setInvalid] = useState(false)
  const [codeExpired, setCodeExpired] = useState(false)
  const [locked, setLocked] = useState(false)
  const [error, setError] = useState("")
  const [retryAt, setRetryAt] = useState(0)
  const now = clock + offset
  const ended = locked || now >= challenge.flow_expires_at
  const liveCode = !codeExpired && challenge.expires_at !== null && now < challenge.expires_at
  const wait = Math.max(0, Math.ceil(Math.max(challenge.resend_at, retryAt) - now))

  useEffect(() => {
    if (verified || ended) return
    const timer = window.setInterval(() => setClock(Date.now() / 1000), 500)
    return () => window.clearInterval(timer)
  }, [verified, ended])

  async function send(kind: "verify" | "resend", event?: FormEvent<HTMLFormElement>) {
    event?.preventDefault()
    if (pending || ended || verified || (kind === "verify" ? !liveCode || code.length !== 6 : wait || !challenge.resends_left)) return
    setPending(kind)
    setError("")
    setInvalid(false)
    try {
      const body = { challenge_id: challenge.challenge_id }
      if (kind === "verify") {
        const result = await api<{ verified: boolean; reset_token?: string }>(endpoint + "/verify", payload({ ...body, code }))
        if (result.verified !== true || (acceptReset && !result.reset_token)) {
          throw new Error("Verification could not be confirmed. Try again.")
        }
        setVerified(true)
        if (acceptReset && result.reset_token) acceptReset(result.reset_token)
      } else {
        const next = await api<RegistrationChallenge>(endpoint + "/resend", payload(body))
        setChallenge(next)
        setOffset(next.server_time - Date.now() / 1000)
        setClock(Date.now() / 1000)
        setRetryAt(0)
        if (acceptReset || next.delivery === "accepted") {
          setCode("")
          setCodeExpired(false)
        }
      }
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "Verification is temporarily unavailable.")
      if (failure instanceof ApiError) {
        if (kind === "verify") {
          if (failure.status === 422) setInvalid(true)
          if (failure.status === 410) setCodeExpired(true)
          if ((failure.status === 429 && !failure.retryAfter) ||
              (failure.status === 409 && failure.message.includes("account could not be created"))) setLocked(true)
        }
        if (failure.status === 429 && failure.retryAfter) setRetryAt(now + failure.retryAfter)
      }
    } finally {
      setPending(null)
    }
  }

  const statusMessage = pending === "resend" ? "Requesting another code." : pending === "verify" ? "Checking your code." :
    ended ? (acceptReset ? "Start a new password recovery request." : "Start a new registration or sign in if you already have an account.") :
    challenge.delivery === "unavailable" ? "Email delivery could not be confirmed. Request another code when available." :
    !liveCode ? "This code has expired. Request another code when available." :
    acceptReset ? "If this address belongs to an eligible account, a recovery code will be sent. Check your inbox and spam folder." :
    "The email provider accepted the request. Check your inbox and spam folder."

  return <>
    <h1>{acceptReset ? (verified ? "Recovery code verified" : "Verify your recovery code") :
      (verified ? "Email verified" : "Verify your email")}</h1>
    <form className="form" aria-busy={pending !== null} onSubmit={event => void send("verify", event)}>
      <OpticalOtpInput value={code} onChange={value => { setCode(value); setInvalid(false); setError("") }}
        describedBy="otp-status" state={verified ? "verified" : pending ? "pending" : invalid ? "invalid" : "idle"}/>
      {verified ? (!acceptReset && <NavLink to="/login" className="button primary">Continue to sign in</NavLink>) : <>
        <div id="otp-status" role="status"><Hint>{statusMessage}</Hint></div>
        {error && <ErrorBox message={error}/>}
        <Button variant="primary" disabled={!liveCode || ended || pending !== null || code.length !== 6}>{acceptReset ? "Verify code" : "Verify email"}</Button>
        <div className="row wrap">
          <Button type="button" disabled={ended || wait > 0 || challenge.resends_left === 0 || pending !== null}
            onClick={() => void send("resend")}>{wait > 0 ? "Resend in " + wait + "s" : "Resend code"}</Button>
          <Button type="button" disabled={pending !== null} onClick={restart}>Start again</Button>
        </div>
      </>}
    </form>
  </>
}
