<<<<<<< HEAD
"use client";

import { FormEvent, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { authRequest } from "../../lib/auth";
import { PasswordInput } from "../components/PasswordInput";

export default function LoginPage() {
  const router = useRouter();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [info, setInfo] = useState("");
  const [needsVerification, setNeedsVerification] = useState(false);
  const [resending, setResending] = useState(false);
  const [resendCooldown, setResendCooldown] = useState(0);
  const [logoutWarning, setLogoutWarning] = useState("");
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    const warning = window.sessionStorage.getItem("sweep-logout-warning");
    if (warning) {
      setLogoutWarning(warning);
      window.sessionStorage.removeItem("sweep-logout-warning");
    }
  }, []);

  useEffect(() => {
    if (resendCooldown <= 0) return;
    const timer = window.setTimeout(() => setResendCooldown((s) => s - 1), 1000);
    return () => window.clearTimeout(timer);
  }, [resendCooldown]);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setError("");
    setInfo("");
    setNeedsVerification(false);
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
      const message = err instanceof Error ? err.message : "Login failed.";
      setError(message);
      if (message.toLowerCase().includes("verify your email")) {
        setNeedsVerification(true);
      }
    } finally {
      setLoading(false);
    }
  }

  async function handleResendVerification() {
    const targetEmail = email.trim().toLowerCase();
    if (!targetEmail || resending || resendCooldown > 0) return;
    setResending(true);
    setError("");
    try {
      const result = await authRequest("/resend-verification", {
        email: targetEmail,
      });
      setInfo(
        result.message ||
          "If an unverified account exists for that email, a verification link has been sent."
      );
      setResendCooldown(60);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Could not resend the verification email."
      );
    } finally {
      setResending(false);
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
        {error && <div className="auth-error" role="alert">{error}</div>}
        {info && <div className="auth-success" role="status">{info}</div>}

        <label htmlFor="email">Email address</label>
        <input
          id="email"
          type="email"
          autoComplete="email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          required
        />

        <div className="auth-label-row">
          <label htmlFor="password">Password</label>
          <Link href="/forgot-password" className="auth-forgot-link">
            Forgot password?
          </Link>
        </div>
        <PasswordInput
          id="password"
          autoComplete="current-password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          required
        />

        <button disabled={loading} type="submit">
          {loading ? "Signing in..." : "Sign in"}
        </button>

        {needsVerification && (
          <button
            type="button"
            className="auth-secondary-btn"
            disabled={resending || resendCooldown > 0 || !email.trim()}
            onClick={() => void handleResendVerification()}
          >
            {resending
              ? "Sending..."
              : resendCooldown > 0
                ? `Resend verification email (${resendCooldown}s)`
                : "Resend verification email"}
          </button>
        )}

        <p className="auth-footer">
          Don&apos;t have an account?{" "}
          <Link href="/register">Create one</Link>
        </p>
      </form>
    </main>
  );
}
=======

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
>>>>>>> b4abb6a86acae37450323819053de10423ea1772
