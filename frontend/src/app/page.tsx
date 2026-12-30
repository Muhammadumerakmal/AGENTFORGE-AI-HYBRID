"use client";

import { createClient, type SupabaseClient } from "@supabase/supabase-js";
import { FormEvent, useMemo, useState } from "react";

const supabaseUrl = process.env.NEXT_PUBLIC_SUPABASE_URL;
const supabaseKey = process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY;
const apiUrl = process.env.NEXT_PUBLIC_API_URL;

export default function Home() {
  const client = useMemo<SupabaseClient | null>(() => supabaseUrl && supabaseKey ? createClient(supabaseUrl, supabaseKey, { auth: { persistSession: false, autoRefreshToken: true } }) : null, []);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [userId, setUserId] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function login(event: FormEvent) {
    event.preventDefault();
    if (!client || !apiUrl) return;
    setError(""); setBusy(true);
    try {
      const { data, error: signInError } = await client.auth.signInWithPassword({ email, password });
      setPassword("");
      if (signInError || !data.session) throw new Error("Sign-in failed. Check your credentials.");
      const response = await fetch(`${apiUrl}/v1/me`, { headers: { Authorization: `Bearer ${data.session.access_token}` } });
      if (!response.ok) { await client.auth.signOut(); throw new Error("Could not verify your session with the backend."); }
      const user = await response.json();
      setUserId(user.user_id);
    } catch (err) {
      await client.auth.signOut({ scope: "local" });
      setError(err instanceof Error ? err.message : "Sign-in failed.");
    }
    finally { setPassword(""); setBusy(false); }
  }

  async function logout() {
    await client?.auth.signOut({ scope: "local" });
    setUserId("");
  }

  return <main><div className="brand">AGENTFORGE</div><h1>Knowledge, grounded in evidence.</h1>
    {!client || !apiUrl ? <p>Sign-in is unavailable until the service is configured.</p> : userId ?
      <section><p>Signed in as {userId}</p><button onClick={logout}>Sign out</button><p>Document upload and chat are still under construction.</p></section> :
      <form onSubmit={login}><p>Sign in with your invited account.</p>
        <label>Email <input type="email" autoComplete="username" value={email} onChange={e => setEmail(e.target.value)} required /></label>
        <label>Password <input type="password" autoComplete="current-password" value={password} onChange={e => setPassword(e.target.value)} required /></label>
        <button disabled={busy}>{busy ? "Signing in…" : "Sign in"}</button>
        {error && <p role="alert">{error}</p>}
      </form>}
  </main>;
}
