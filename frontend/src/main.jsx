import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import "./style.css";
import { api, post, refresh } from "./api.js";
import Dashboard from "./Dashboard.jsx";

// Email links look like /#verify?email=..&code=..
function readLink() {
  const [view, query] = location.hash.slice(1).split("?");
  if (!["verify", "reset"].includes(view)) return null;
  return { view, ...Object.fromEntries(new URLSearchParams(query)) };
}
const link = readLink();
if (link) history.replaceState(null, "", location.pathname);

const titles = {
  login: ["Welcome back", "Log in to your account", "Log in"],
  register: ["Create your account", "It takes less than a minute", "Create account"],
  verify: ["Verify your email", "Enter the 8-digit code we sent you", "Activate account"],
  forgot: ["Forgot password?", "We will email you a code and a link", "Send reset email"],
  reset: ["Set a new password", "At least 12 characters with A, a and 1", "Change password"],
};

function Field({ label, type, ...props }) {
  const [show, setShow] = useState(false);
  const secret = type === "password";
  return (
    <label>
      {label}
      <span className="field">
        <input required type={secret && show ? "text" : type} {...props} />
        {secret && <button type="button" onClick={() => setShow(!show)}>{show ? "Hide" : "Show"}</button>}
      </span>
    </label>
  );
}

const rules = [
  ["12+ characters", (p) => p.length >= 12],
  ["Upper case", (p) => /[A-Z]/.test(p)],
  ["Lower case", (p) => /[a-z]/.test(p)],
  ["Number", (p) => /\d/.test(p)],
];

function Strength({ value }) {
  const passed = rules.filter(([, test]) => test(value)).length;
  return (
    <div className="strength">
      <progress max={rules.length} value={passed} />
      {rules.map(([text, test]) => <small key={text} className={test(value) ? "ok" : ""}>{text}</small>)}
    </div>
  );
}

function AuthForms({ onLogin }) {
  const [view, setView] = useState(link?.view || "login");
  const [email, setEmail] = useState(link?.email || "");
  const [password, setPassword] = useState("");
  const [needsOtp, setNeedsOtp] = useState(false);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [newPassword, setNewPassword] = useState("");
  const [title, subtitle, action] = titles[view];

  const go = (next, text = "") => { setView(next); setMessage(text); };

  async function submit(event) {
    event.preventDefault();
    const form = Object.fromEntries(new FormData(event.target));
    const data = { email, password, code: link?.code, ...form };
    setBusy(true);
    setMessage("");
    try {
      const paths = { login: "/login", register: "/register", verify: "/verify", forgot: "/forgot-password", reset: "/reset-password" };
      const body = await post(paths[view], data);
      if (view === "login") return onLogin(body.access_token);
      if (view === "register") go("verify");
      if (view === "forgot") go("reset");
      if (view === "verify") go("login", "Account activated. You can now log in.");
      if (view === "reset") { setPassword(""); go("login", "Password changed. Log in."); }
    } catch (error) {
      if (error.message === "Verify your email first") {
        await post("/resend", { email }).catch(() => {});
        go("verify", "Verify your email to continue.");
      } else {
        if (error.message === "Enter your 2FA code") setNeedsOtp(true);
        setMessage(error.message);
      }
    } finally {
      setBusy(false);
    }
  }

  const emailField = <Field label="Email" name="email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} />;
  const passwordField = (label) => <Field label={label} name="password" type="password" value={password} onChange={(e) => setPassword(e.target.value)} />;

  return (
    <div className="auth">
      <section className="hero">
        <div className="logo">SA</div>
        <h2>SecureAuth</h2>
        <p>Verified accounts, two-factor protection and full control of your sessions.</p>
        <ul>
          <li>Email verification and 2FA</li>
          <li>Role-based access for teams</li>
          <li>Login history and security alerts</li>
        </ul>
        <small>Version 5</small>
      </section>
      <main>
        {["login", "register"].includes(view) && (
          <div className="switch">
            <button className={view === "login" ? "on" : ""} onClick={() => go("login")}>Log in</button>
            <button className={view === "register" ? "on" : ""} onClick={() => go("register")}>Sign up</button>
          </div>
        )}
        <h1>{title}</h1>
        <p className="muted">{subtitle}</p>
        <form key={view} onSubmit={submit}>
          {view === "register" && <Field label="Full name" name="name" minLength={2} />}
          {["login", "register", "forgot"].includes(view) && emailField}
          {/* Ask again only when the page was reached without it. */}
          {["verify", "reset"].includes(view) && !email && emailField}
          {["login", "register"].includes(view) && passwordField("Password")}
          {view === "verify" && (!password || link) && passwordField("Your password")}
          {["verify", "reset"].includes(view) && !link?.code && <Field label="Code" name="code" inputMode="numeric" maxLength={8} />}
          {view === "reset" && <Field label="New password" name="password" type="password" minLength={12} onChange={(e) => setNewPassword(e.target.value)} />}
          {view === "register" && <Strength value={password} />}
          {view === "reset" && <Strength value={newPassword} />}
          {needsOtp && view === "login" && <Field label="Authenticator or recovery code" name="otp" />}
          <button disabled={busy}>{busy ? "Please wait..." : action}</button>
        </form>
        <p role="status">{message}</p>
        {view === "login" && <button className="link" onClick={() => go("forgot")}>Forgot password?</button>}
        {view === "verify" && <button className="link" onClick={() => post("/resend", { email }).then((b) => setMessage(b.message), (e) => setMessage(e.message))}>Resend code</button>}
        {["verify", "forgot", "reset"].includes(view) && <button className="link" onClick={() => go("login")}>Back to log in</button>}
      </main>
    </div>
  );
}

function App() {
  const [token, setToken] = useState(link ? null : undefined);

  useEffect(() => {
    if (!link) refresh().then((b) => setToken(b.access_token), () => setToken(null));
  }, []);

  if (token === undefined) return <p className="loading">Loading...</p>;
  return token
    ? <Dashboard initialToken={token} onLogout={() => setToken(null)} />
    : <AuthForms onLogin={setToken} />;
}

createRoot(document.getElementById("root")).render(<App />);
