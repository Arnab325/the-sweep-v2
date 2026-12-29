
"use client";

import { FormEvent, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { authRequest } from "../../lib/auth";

export default function LoginPage() {
  const router = useRouter();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [logoutWarning, setLogoutWarning] = useState("");
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    const warning = window.sessionStorage.getItem("sweep-logout-warning");
    if (warning) {
      setLogoutWarning(warning);
      window.sessionStorage.removeItem("sweep-logout-warning");
    }
  }, []);

  async function handleSubmit(event: FormEvent) {
  event.preventDefault();
  setError("");
  setLoading(true);

  try {
    const result = await authRequest("/login", {
      email,
      password,
    });

    if (!result.access_token) {
      throw new Error("Access token missing.");
    }

    sessionStorage.setItem(
      "sweep-access-token",
      result.access_token
    );

    router.replace("/");
  } catch (err) {
    setError(
      err instanceof Error ? err.message : "Login failed."
    );
  } finally {
    setLoading(false);
  }
}

  return (
    <main className="auth-page">
      <form className="auth-card" onSubmit={handleSubmit}>
        <Link href="/" className="auth-brand">
          The Sweep<span>.</span>
        </Link>

        <p className="auth-eyebrow">WELCOME BACK</p>
        <h1>Sign in</h1>
        <p className="auth-description">
          Sign in to continue to your data workspace.
        </p>

        {logoutWarning && <div className="auth-error" role="status">{logoutWarning}</div>}
        {error && <div className="auth-error">{error}</div>}

        <label htmlFor="email">Email address</label>
        <input
          id="email"
          type="email"
          autoComplete="email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          required
        />

        <label htmlFor="password">Password</label>
        <input
          id="password"
          type="password"
          autoComplete="current-password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          required
        />

        <button disabled={loading} type="submit">
          {loading ? "Signing in..." : "Sign in"}
        </button>

        <p className="auth-footer">
          Don't have an account?{" "}
          <Link href="/register">Create one</Link>
        </p>
      </form>
    </main>
  );
}
