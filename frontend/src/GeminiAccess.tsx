import { useState } from "react"
import { api, payload } from "./api"
import { useAction, useRemote } from "./hooks"
import { Button, ErrorBox, Hint, Loading, NavLink, Panel } from "./ui"

export type AiAccess = { status: string; notice: string; version: string; consented: boolean }

export function GeminiAccessHint({ access }: { access?: Pick<AiAccess, "status" | "notice"> }) {
  return <Hint>{access?.notice || "Local evidence is available."}{" "}
    {access?.status === "consent" && <NavLink to="/app/settings" className="text-link">Review Gemini privacy and consent</NavLink>}
  </Hint>
}

export function GeminiPrivacy() {
  const access = useRemote<AiAccess>("/ai-access")
  const action = useAction()
  const [open, setOpen] = useState(false)
  const [reply, setReply] = useState<AiAccess>()
  const current = reply ?? access.data
  return <Panel title="Gemini privacy and consent"><div className="panel-body form" aria-busy={action.busy}>
    {access.loading && <Loading label="Checking Gemini access"/>}
    {access.error && <ErrorBox message={access.error} retry={access.refresh}/>}
    {current && <p role="status">{current.notice}</p>}
    <p>Google Gemini is an external AI provider. Google may use Free-tier inputs and outputs to improve services and models. Human reviewers may read them.</p>
    <p>Keep confidential and personal information out of external requests. AI observations can be inaccurate. Local analysis stays available without Gemini.</p>
    <a className="text-link" href="https://aistudio.google.com/docs/terms" target="_blank" rel="noreferrer">Google Gemini API terms</a>
    {current?.status === "consent" && !open && <Button onClick={() => setOpen(true)}>Review and confirm eligibility</Button>}
    {open && current?.status === "consent" && <form className="form" onSubmit={event => {
      event.preventDefault()
      const form = new FormData(event.currentTarget)
      void action.run(async () => {
        setReply(await api<AiAccess>("/ai-access", payload({ version: current.version, adult: form.has("adult"),
          professional: form.has("professional"), consent: form.has("consent") })))
        setOpen(false)
      })
    }}>
      <label className="row checkbox"><input name="adult" type="checkbox" required/>I am at least 18 years old.</label>
      <label className="row checkbox"><input name="professional" type="checkbox" required/>I will use Gemini for professional or business development.</label>
      <label className="row checkbox"><input name="consent" type="checkbox" required/>I agree to the described processing when I explicitly request Gemini.</label>
      <div className="row wrap"><Button variant="primary" disabled={action.busy}>Confirm Gemini consent</Button>
        <Button type="button" disabled={action.busy} onClick={() => setOpen(false)}>Cancel</Button></div>
    </form>}
    {current?.consented && <Button disabled={action.busy} onClick={() => void action.run(async () => {
      setReply(await api<AiAccess>("/ai-access", { method: "DELETE" }))
      setOpen(false)
      access.refresh()
    })}>Revoke Gemini consent</Button>}
    {action.error && <ErrorBox message={action.error}/>}
  </div></Panel>
}
