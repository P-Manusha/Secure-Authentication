import { useEffect, useRef, useState } from "react";
import { api, refresh } from "./api.js";

const when = (value) => new Date(value).toLocaleString();

export default function Dashboard({ initialToken, onLogout }) {
  const token = useRef(initialToken);
  const [me, setMe] = useState(null);
  const [tab, setTab] = useState("Profile");
  const [data, setData] = useState([]);
  const [message, setMessage] = useState("");
  const [setup, setSetup] = useState(null);

  async function call(path, method = "GET", body) {
    const send = () => api(path, {
      method,
      headers: { Authorization: `Bearer ${token.current}`, "Content-Type": "application/json" },
      body: body && JSON.stringify(body),
    });
    try {
      return await send();
    } catch (e) {
      if (e.status !== 401) throw e;
      const fresh = await refresh().catch((r) => { onLogout(); throw r; });
      token.current = fresh.access_token;
      return send();
    }
  }

  const run = async (work) => {
    setMessage("");
    try { await work(); } catch (e) { setMessage(e.message); }
  };

  const paths = { Sessions: "/sessions", History: "/history", Alerts: "/alerts", Users: "/admin/users", Audit: "/admin/audit" };

  async function open(name) {
    setData([]);
    setTab(name);
    if (paths[name]) await run(async () => setData(await call(paths[name])));
  }

  useEffect(() => { run(async () => setMe(await call("/me"))); }, []);

  const submit = (handler) => (event) => {
    event.preventDefault();
    const form = event.target;
    run(async () => {
      await handler(Object.fromEntries(new FormData(form)));
      form.reset();
    });
  };

  const save = (path, method) => async (body) => {
    const result = await call(path, method, body);
    setMe(await call("/me"));
    setMessage(result.message);
  };

  if (!me) return <p className="loading">{message || "Loading..."}</p>;

  const tabs = ["Profile", "Security", "Sessions", "History", "Alerts",
    ...(me.role !== "user" ? ["Users"] : []), ...(me.role === "admin" ? ["Audit"] : [])];

  const change = (user, part) => run(async () => {
    await call(`/admin/users/${user.id}`, "PATCH", { role: user.role, is_active: user.is_active, ...part });
    setData(await call("/admin/users"));
  });

  const initials = me.name.split(" ").map((w) => w[0]).slice(0, 2).join("").toUpperCase();
  const access = {
    user: "Manage your own profile, security and sessions.",
    manager: "Everything a user can do, plus view all users.",
    admin: "Full access: manage roles, account status and audit logs.",
  };

  return (
    <div className="shell">
      <aside>
        <h2>SecureAuth</h2>
        <nav>
          {tabs.map((name) => (
            <button key={name} className={name === tab ? "on" : ""} onClick={() => open(name)}>{name}</button>
          ))}
        </nav>
        <button onClick={() => run(async () => { await call("/logout", "POST"); onLogout(); })}>Log out</button>
      </aside>
      <main className="content">
        <h1>{tab}</h1>
        <p role="status">{message}</p>
        {tab === "Users" && (
          <div className="stats">
            {["admin", "manager", "user"].map((r) => (
              <div className="card" key={r}><b>{data.filter((u) => u.role === r).length}</b>{r}s</div>
            ))}
          </div>
        )}

      {tab === "Profile" && (
        <>
          <div className="card profile">
            <div className="avatar">{initials}</div>
            <div>
              <h2>{me.name}</h2>
              <p className="muted">{me.email}</p>
              <span className={`badge ${me.role}`}>{me.role}</span>{" "}
              <span className="badge">2FA {me.two_factor ? "on" : "off"}</span>
              <p>{access[me.role]}</p>
            </div>
          </div>
          <div className="card">
            <h2>Edit profile</h2>
            <form onSubmit={submit(save("/profile", "PATCH"))}>
              <label>Full name<input name="name" defaultValue={me.name} minLength={2} required /></label>
              <button>Save changes</button>
            </form>
          </div>
        </>
      )}

      {tab === "Security" && (
        <div className="card">
          <h2>Change password</h2>
          <form onSubmit={submit(save("/change-password", "POST"))}>
            <input name="password" type="password" placeholder="Current password" required />
            <input name="new_password" type="password" placeholder="New password (12+, Aa, 1)" minLength={12} required />
            <button>Change password</button>
          </form>
          <h2>Two-factor authentication: {me.two_factor ? "on" : "off"}</h2>
          {me.two_factor ? (
            <form onSubmit={submit(save("/2fa/disable", "POST"))}>
              <input name="password" type="password" placeholder="Password" required />
              <input name="code" placeholder="Authenticator or recovery code" required />
              <button className="danger">Turn off 2FA</button>
            </form>
          ) : !setup ? (
            <form onSubmit={submit(async (body) => setSetup(await call("/2fa/setup", "POST", body)))}>
              <input name="password" type="password" placeholder="Password" required />
              <button>Set up 2FA</button>
            </form>
          ) : (
            <form onSubmit={submit(async (body) => {
              const { recovery_codes } = await call("/2fa/enable", "POST", body);
              setSetup({ codes: recovery_codes });
              setMe(await call("/me"));
            })}>
              <img src={setup.qr} alt="2FA QR code" />
              <small>Or enter this key: {setup.secret}</small>
              <input name="code" placeholder="6-digit code" required />
              <button>Turn on 2FA</button>
            </form>
          )}
          {setup?.codes && <><p>Save these recovery codes now. They are shown once.</p><pre>{setup.codes.join("\n")}</pre></>}
        </div>
      )}

      {paths[tab] && (
        <ul className="card">
          {data.length === 0 && <li className="muted">Nothing to show yet.</li>}
          {data.map((item) => (
            <li key={item.id}>
              {tab === "Users" ? (
                <>
                  <span>{item.name}<br /><small>{item.email}</small></span>
                  {me.role === "admin" ? (
                    <span className="row">
                      <select value={item.role} onChange={(e) => change(item, { role: e.target.value })}>
                        {["user", "manager", "admin"].map((r) => <option key={r}>{r}</option>)}
                      </select>
                      <button className="plain" onClick={() => change(item, { is_active: !item.is_active })}>
                        {item.is_active ? "Disable" : "Enable"}
                      </button>
                    </span>
                  ) : <b>{item.role}</b>}
                </>
              ) : (
                <>
                  <span>
                    {item.action || item.status || item.device}
                    <br />
                    <small>
                      {tab === "Audit" && `user ${item.user_id}, by ${item.actor_id} · `}
                      {item.ip} · {when(item.at || item.created_at)}
                    </small>
                  </span>
                  {tab === "Sessions" && (item.current ? <b>This device</b> : (
                    <button className="danger" onClick={() => run(async () => {
                      await call(`/sessions/${item.id}`, "DELETE");
                      await open("Sessions");
                    })}>Revoke</button>
                  ))}
                </>
              )}
            </li>
          ))}
        </ul>
      )}
      {tab === "Sessions" && (
        <button className="danger" onClick={() => run(async () => { await call("/sessions", "DELETE"); onLogout(); })}>
          Log out all devices
        </button>
      )}
      </main>
    </div>
  );
}
