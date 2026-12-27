export async function api(path, options = {}) {
  const res = await fetch(`/api${path}`, options);
  const body = await res.json().catch(() => ({}));
  if (!res.ok) {
    const { detail } = body;
    const error = new Error(Array.isArray(detail) ? detail[0].msg : detail || "Request failed");
    error.status = res.status;
    throw error;
  }
  return body;
}

// One refresh at a time, even across tabs: reusing an old token ends the session.
export const refresh = () =>
  navigator.locks.request("refresh", () => api("/refresh", { method: "POST" }));

export const post = (path, data) =>
  api(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });

