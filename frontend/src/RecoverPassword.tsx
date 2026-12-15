import { useState, type FormEvent } from "react"
import { AuthFrame } from "./Account"
import { api, ApiError, payload } from "./api"
import { useAction } from "./hooks"
import { Button, ErrorBox, FieldError, NavLink, type ThemeControls } from "./ui"
import { VerifyRegistration, type RegistrationChallenge } from "./VerifyRegistration"

export default function RecoverPassword(props: ThemeControls) {
  const request = useAction()
  const [challenge, setChallenge] = useState<RegistrationChallenge | null>(null)
  const [token, setToken] = useState("")
  const [completion, setCompletion] = useState<{ notification_requested: boolean } | null>(null)

  function start(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = event.currentTarget
    const body = Object.fromEntries(new FormData(form))
    void request.run(async () => {
      setChallenge(await api<RegistrationChallenge>("/auth/recovery/start", payload(body)))
      form.reset()
    })
  }

  function restart() {
    setToken("")
    setChallenge(null)
  }

  return <AuthFrame {...props}>
    {completion ? <>
      <h1>Password reset complete</h1>
      <p role="status">Existing sessions have ended. Sign in with your new password.</p>
      {!completion.notification_requested && <p>A confirmation email could not be scheduled.</p>}
      <NavLink to="/login" className="button primary">Continue to sign in</NavLink>
    </> : challenge ? <>
      <VerifyRegistration initial={challenge} restart={restart} acceptReset={setToken}/>
      {token && <NewPassword challengeId={challenge.challenge_id} token={token} restart={restart} complete={result => {
        setToken("")
        setChallenge(null)
        setCompletion(result)
      }}/>}
    </> : <>
      <h1>Recover your password</h1>
      <p>Enter the email address associated with your ImpactTrace account.</p>
      <form className="form" aria-busy={request.busy} onSubmit={start}>
        <label>Email<input name="email" type="email" autoComplete="email" required maxLength={254}/></label>
        {request.error && <ErrorBox message={request.error}/>}
        <Button variant="primary" disabled={request.busy}>{request.busy ? "Requesting code…" : "Request recovery code"}</Button>
      </form>
    </>}
    {!completion && <p><NavLink to="/login" className="text-link">Back to sign in</NavLink></p>}
  </AuthFrame>
}

function NewPassword({ challengeId, token, restart, complete }: {
  challengeId: string; token: string; restart: () => void; complete: (result: { notification_requested: boolean }) => void
}) {
  const reset = useAction()
  const [mismatch, setMismatch] = useState(false)
  const [expired, setExpired] = useState(false)

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = event.currentTarget
    const body = Object.fromEntries(new FormData(form))
    if (body.new_password !== body.confirm_password) {
      setMismatch(true)
      form.querySelector<HTMLInputElement>("[name=confirm_password]")?.focus()
      return
    }
    void reset.run(async () => {
      try {
        const result = await api<{ reset: boolean; notification_requested: boolean }>("/auth/recovery/reset", payload({
          ...body, challenge_id: challengeId, reset_token: token,
        }))
        if (result.reset !== true) throw new Error("The password change could not be confirmed.")
        form.reset()
        complete(result)
      } catch (error) {
        if (error instanceof ApiError && error.status === 410) {
          form.reset()
          setExpired(true)
        }
        throw error
      }
    })
  }

  return <form className="form section-gap" aria-busy={reset.busy} onSubmit={submit} onChange={() => setMismatch(false)}>
    <label>New password<input autoFocus name="new_password" type="password" autoComplete="new-password" required
      disabled={expired || reset.busy} minLength={12} maxLength={128} aria-describedby="recovery-password-hint"/></label>
    <small id="recovery-password-hint">Use at least 12 characters.</small>
    <label>Confirm new password<input name="confirm_password" type="password" autoComplete="new-password" required
      disabled={expired || reset.busy} minLength={12} maxLength={128} aria-invalid={mismatch || undefined}
      aria-describedby={mismatch ? "recovery-password-mismatch" : undefined}/></label>
    {mismatch && <FieldError id="recovery-password-mismatch">The passwords must match.</FieldError>}
    {reset.error && <ErrorBox message={reset.error}/>}
    {expired ? <Button type="button" onClick={restart}>Start again</Button> :
      <Button variant="primary" disabled={reset.busy}>{reset.busy ? "Resetting password…" : "Reset password"}</Button>}
  </form>
}
