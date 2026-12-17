import { useState, type FormEvent, type ReactNode } from "react"
import { ArrowRight, Eye, EyeOff, LogOut, Monitor, Moon, ShieldCheck, Sun } from "lucide-react"
import { api, payload, setToken } from "./api"
import { go, useAction } from "./hooks"
import type { Session, Theme, User } from "./types"
import { Brand, Button, ErrorBox, FieldError, Heading, Hint, IconButton, Loading, NavLink, Panel, ThemeToggle, type ThemeControls } from "./ui"
import { GeminiPrivacy } from "./GeminiAccess"
import { LiquidTabs } from "./LiquidTabs"
import { VerifyRegistration, type RegistrationChallenge } from "./VerifyRegistration"

export function AuthFrame({ dark, setTheme, children }: ThemeControls & { children: ReactNode }) {
  return <div className="auth-page">
    <header><Brand/><div className="row"><ThemeToggle dark={dark} setTheme={setTheme}/>
      <NavLink to="/" className="text-link">Back to home</NavLink></div></header>
    <main className="auth-panel panel">
      <div className="feature-icon cyan"><ShieldCheck size={23}/></div>
      {children}
    </main>
  </div>
}

export function Account({ register, accept, enter, demoBusy, demoError, dark, setTheme }: ThemeControls & {
  register: boolean; accept: (session: Session) => void; enter: () => void; demoBusy: boolean; demoError: string;
}) {
  const action = useAction()
  const [challenge, setChallenge] = useState<RegistrationChallenge | null>(null)
  const [showPassword, setShowPassword] = useState(false)
  const [invalid, setInvalid] = useState<{ name: string; message: string } | null>(null)
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = event.currentTarget
    const name = form.elements.namedItem("name") as HTMLInputElement | null
    const email = form.elements.namedItem("email") as HTMLInputElement
    const password = form.elements.namedItem("password") as HTMLInputElement
    const first = [
      { field: name, message: "Enter your name.", valid: !name || Boolean(name.value.trim()) },
      { field: email, message: "Enter a valid email address.", valid: email.validity.valid },
      { field: password, message: register ? "Use at least 12 characters." : "Enter your password.",
        valid: password.validity.valid && (!register || password.value.length >= 12) },
    ].find(item => !item.valid)
    if (first?.field) {
      setInvalid({ name: first.field.name, message: first.message })
      first.field.focus()
      return
    }
    setInvalid(null)
    const data = Object.fromEntries(new FormData(form))
    void action.run(async () => {
      const session = await api<Session | RegistrationChallenge>(register ? "/auth/register" : "/auth/login", payload(data))
      if ("verification_required" in session) {
        form.reset()
        setChallenge(session)
        return
      }
      accept(session)
      // The app shell can render sign-in directly at a bookmarked graph URL.
      if (window.location.pathname !== "/app/architecture") go("/app")
    })
  }
  const fieldError = (name: string) => invalid?.name === name ? <FieldError id={name + "-error"}>{invalid.message}</FieldError> : null
  const invalidProps = (name: string, hint?: string) => ({
    "aria-invalid": invalid?.name === name || undefined,
    "aria-describedby": invalid?.name === name ? name + "-error" : hint,
  })
  return <AuthFrame dark={dark} setTheme={setTheme}>
      {register && challenge ? <VerifyRegistration initial={challenge} restart={() => setChallenge(null)}/> : <>
      <h1>{register ? "Create your account" : "Sign in to ImpactTrace"}</h1>
      <p>{register ? "Connect your first repository." : "Open your engineering workspace."}</p>
      <form className="form" noValidate aria-busy={action.busy} onSubmit={submit} onChange={event => {
        if (event.target instanceof HTMLInputElement && event.target.name === invalid?.name) setInvalid(null)
      }}>
        {register && <div className="form-field"><label htmlFor="account-name">Name</label><input id="account-name" name="name"
          autoComplete="name" maxLength={100} required {...invalidProps("name")}/>{fieldError("name")}</div>}
        <div className="form-field"><label htmlFor="account-email">Email</label><input id="account-email" name="email" type="email"
          autoComplete="email" maxLength={254} required {...invalidProps("email")}/>{fieldError("email")}</div>
        <div className="form-field"><label htmlFor="account-password">Password</label><div className="password-field">
          <input id="account-password" name="password" type={showPassword ? "text" : "password"}
            autoComplete={register ? "new-password" : "current-password"} minLength={register ? 12 : undefined}
            maxLength={128} required {...invalidProps("password", register ? "password-hint" : undefined)}/>
          <IconButton type="button" label={showPassword ? "Hide characters" : "Show characters"} aria-controls="account-password"
            onClick={() => setShowPassword(value => !value)}>{showPassword ? <EyeOff size={16}/> : <Eye size={16}/>}</IconButton>
        </div>{register && invalid?.name !== "password" && <small id="password-hint">Use at least 12 characters.</small>}{fieldError("password")}</div>
        {action.error && <ErrorBox message={action.error}/>}
        <Button variant="primary" disabled={action.busy}>{action.busy ? "Please wait…" : register ? "Create account" : "Sign in"}<ArrowRight size={17}/></Button>
      </form>
      {!register && <p><NavLink to="/forgot-password" className="text-link">Forgot password?</NavLink></p>}
      {action.busy && <Loading label={register ? "Creating your workspace" : "Signing in"}/>}
      <div className="auth-divider"><span>or</span></div>
      <Button onClick={enter} disabled={demoBusy}>Explore demo workspace</Button>
      {demoError && <ErrorBox message={demoError}/>}
      </>}
      {(register || import.meta.env.VITE_REGISTRATION_MODE !== "disabled") &&
        <p>{register ? "Already have an account?" : "New to ImpactTrace?"} <NavLink to={register ? "/login" : "/register"} className="text-link">{register ? "Sign in" : "Create an account"}</NavLink></p>}
  </AuthFrame>
}

export function Settings({ user, setUser, theme, setTheme, notify, logout }: {
  user: User; setUser: (user: User) => void; theme: Theme; setTheme: (value: Theme) => void;
  notify: (message: string) => void; logout: () => void;
}) {
  const profile = useAction()
  const password = useAction()
  const [name, setName] = useState(user.name)
  return <div className="page-stack"><Heading title="Settings">Manage your account and workspace preferences.</Heading>
    <div className="split">
      <Panel title="Profile" caption={user.demo ? "Demo session" : user.email || ""}>
        <form className="form panel-body" onSubmit={event => {
          event.preventDefault()
          void profile.run(async () => {
            const updated = await api<User>("/settings", payload({ ...(user.demo ? {} : { name }), theme }, "PATCH"))
            setUser(updated)
            notify("Preferences saved")
          })
        }}>
          {!user.demo && <label>Display name<input value={name} onChange={event => setName(event.target.value)} required maxLength={100}/></label>}
          <div className="theme-controls"><span>Theme</span>
            <LiquidTabs<Theme> label="Appearance" nativeMenu="Theme" hint="theme-hint" value={theme} onChange={setTheme} options={[
              { value: "dark", label: "Dark", icon: <Moon size={15}/>, description: "Dark · Neon Obsidian" },
              { value: "light", label: "Light", icon: <Sun size={15}/>, description: "Light · Platinum Mocha" },
              { value: "system", label: "System", icon: <Monitor size={15}/>, description: "Use system setting" },
            ]}/>
          </div>
          <small id="theme-hint">{theme === "system" ? "Follows your device appearance" : theme === "dark" ? "Neon Obsidian" : "Platinum Mocha"}. Save to apply on sign-in.</small>
          {profile.error && <ErrorBox message={profile.error}/>}
          <Button variant="primary" disabled={profile.busy}>Save preferences</Button>
        </form>
      </Panel>
      <Panel title="Session security" caption={user.role === "administrator" ? "Administrator" : "Developer"}>
        <div className="panel-body">
          {user.demo ? <Hint>This demo session expires automatically. {import.meta.env.VITE_REGISTRATION_MODE === "disabled"
            ? "Repository imports require an authorized developer account." : "Create a developer account to analyze a repository."}</Hint> :
            <form className="form" onSubmit={event => {
              event.preventDefault()
              const form = event.currentTarget
              const data = Object.fromEntries(new FormData(form))
              void password.run(async () => {
                const session = await api<Session>("/auth/password", payload(data))
                setToken(session.access_token, session.user.id)
                setUser(session.user)
                form.reset()
                notify("Password changed. Other sessions ended.")
              })
            }}>
              <label>Current password<input name="current_password" type="password" autoComplete="current-password" required maxLength={128}/></label>
              <label>New password<input name="new_password" type="password" autoComplete="new-password" required minLength={12} maxLength={128}/></label>
              {password.error && <ErrorBox message={password.error}/>}<Button disabled={password.busy}>Change password</Button>
            </form>}
          <div className="section-gap"><Button onClick={logout}><LogOut size={16}/> Sign out</Button></div>
        </div>
      </Panel>
    </div>
    {!user.demo && <GeminiPrivacy/>}
  </div>
}
