<<<<<<< HEAD
"use client";

import { FormEvent, useEffect, useState } from "react";
import Link from "next/link";
import { authRequest } from "../../lib/auth";
import { PasswordInput } from "../components/PasswordInput";

export default function RegisterPage() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const [registeredEmail, setRegisteredEmail] = useState("");
  const [emailSent, setEmailSent] = useState(true);
  const [statusMessage, setStatusMessage] = useState("");
  const [resending, setResending] = useState(false);
  const [resendCooldown, setResendCooldown] = useState(0);

  useEffect(() => {
    if (resendCooldown <= 0) return;
    const timer = window.setTimeout(() => setResendCooldown((s) => s - 1), 1000);
    return () => window.clearTimeout(timer);
  }, [resendCooldown]);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setError("");

    if (password.length < 12) {
      setError("Password must contain at least 12 characters.");
      return;
    }

    setLoading(true);

    try {
      const result = await authRequest("/register", {
        email,
        password,
      });

      setRegisteredEmail(result.email || email.trim().toLowerCase());
      setEmailSent(Boolean(result.verification_email_sent));
      setStatusMessage(
        result.message ||
          "Account created. Please check your inbox to verify your email before signing in."
      );
      if (result.verification_email_sent) {
        setResendCooldown(60);
      }
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Registration failed."
      );
    } finally {
      setLoading(false);
    }
  }

  async function handleResend() {
    if (!registeredEmail || resending || resendCooldown > 0) return;
    setError("");
    setResending(true);
    try {
      const result = await authRequest("/resend-verification", {
        email: registeredEmail,
      });
      setEmailSent(true);
      setStatusMessage(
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

  if (registeredEmail) {
    return (
      <main className="auth-page">
        <section className="auth-card" aria-live="polite">
          <Link href="/" className="auth-brand">
            The Sweep<span>.</span>
          </Link>

          <p className="auth-eyebrow">VERIFY YOUR EMAIL</p>
          <h1>Check your inbox</h1>
          <p className="auth-description">
            We registered <strong>{registeredEmail}</strong>. Click the verification link in your email to activate your account.
          </p>

          <div className={emailSent ? "auth-success" : "auth-error"} role="status">
            {statusMessage}
          </div>
          {error && <div className="auth-error" role="alert">{error}</div>}

          <Link className="auth-cta-link" href="/login">
            Go to sign in
          </Link>

          <button
            type="button"
            className="auth-secondary-btn"
            disabled={resending || resendCooldown > 0}
            onClick={() => void handleResend()}
          >
            {resending
              ? "Sending..."
              : resendCooldown > 0
                ? `Resend email (${resendCooldown}s)`
                : "Resend verification email"}
          </button>

          <p className="auth-footer">
            Wrong email?{" "}
            <button
              type="button"
              className="auth-inline-link"
              onClick={() => {
                setRegisteredEmail("");
                setStatusMessage("");
                setError("");
                setResendCooldown(0);
              }}
            >
              Start over
            </button>
          </p>
        </section>
      </main>
    );
  }

  return (
    <main className="auth-page">
      <form className="auth-card" onSubmit={handleSubmit}>
        <Link href="/" className="auth-brand">
          The Sweep<span>.</span>
        </Link>

        <p className="auth-eyebrow">GET STARTED</p>
        <h1>Create account</h1>
        <p className="auth-description">
          Create your account to start working with your data. We&apos;ll send a link to verify your email.
        </p>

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
        <PasswordInput
          id="password"
          autoComplete="new-password"
          minLength={12}
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          required
        />

        <button disabled={loading} type="submit">
          {loading ? "Creating account..." : "Create account"}
        </button>

        <p className="auth-footer">
          Already registered? <Link href="/login">Sign in</Link>
        </p>
      </form>
    </main>
  );
}
=======

"use client";

import { FormEvent, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { authRequest } from "../../lib/auth";

export default function RegisterPage() {
  const router = useRouter();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setError("");

    if (password.length < 12) {
      setError("Password must contain at least 12 characters.");
      return;
    }

    setLoading(true);

    try {
      await authRequest("/register", {
        email,
        password,
      });

      const result = await authRequest("/login", { email, password });
      if (!result.access_token) {
        throw new Error("Your account was created, but automatic sign-in failed. Please sign in with your new account.");
      }

      window.sessionStorage.setItem("sweep-access-token", result.access_token);
      router.replace("/");
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Registration failed."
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

        <p className="auth-eyebrow">GET STARTED</p>
        <h1>Create account</h1>
        <p className="auth-description">
          Create your account to start working with your data.
        </p>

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
          autoComplete="new-password"
          minLength={12}
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          required
        />

        <button disabled={loading} type="submit">
          {loading ? "Creating account..." : "Create account"}
        </button>

        <p className="auth-footer">
          Already registered? <Link href="/login">Sign in</Link>
        </p>
      </form>
    </main>
  );
}
>>>>>>> b4abb6a86acae37450323819053de10423ea1772
