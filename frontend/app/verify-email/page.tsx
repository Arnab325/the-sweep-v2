"use client";

import { FormEvent, Suspense, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { authRequest } from "../../lib/auth";

function VerifyEmailContent() {
  const searchParams = useSearchParams();
  const token = searchParams.get("token") ?? "";
  const attemptedTokenRef = useRef("");

  const [status, setStatus] = useState<"verifying" | "verified" | "error">("verifying");
  const [verifiedEmail, setVerifiedEmail] = useState("");
  const [message, setMessage] = useState("Confirming your verification link…");

  const [resendEmail, setResendEmail] = useState("");
  const [resendMessage, setResendMessage] = useState("");
  const [resendError, setResendError] = useState("");
  const [resending, setResending] = useState(false);

  useEffect(() => {
    if (!token) {
      setStatus("error");
      setMessage("Verification token is missing from the link.");
      return;
    }

    if (attemptedTokenRef.current === token) return;
    attemptedTokenRef.current = token;

    let cancelled = false;

    async function runVerification() {
      setStatus("verifying");
      setMessage("Confirming your verification link…");
      try {
        const result = await authRequest("/verify-email", { token });
        if (!cancelled) {
          setVerifiedEmail(result.email || "");
          setMessage(
            result.message || "Email verified successfully. You can now sign in."
          );
          setStatus("verified");
        }
      } catch (err) {
        if (!cancelled) {
          setStatus("error");
          setMessage(
            err instanceof Error
              ? err.message
              : "This verification link is invalid or has expired."
          );
        }
      }
    }

    void runVerification();
    return () => {
      cancelled = true;
    };
  }, [token]);

  async function handleResend(event: FormEvent) {
    event.preventDefault();
    const targetEmail = resendEmail.trim().toLowerCase();
    if (!targetEmail || resending) return;
    setResending(true);
    setResendError("");
    setResendMessage("");
    try {
      const result = await authRequest("/resend-verification", {
        email: targetEmail,
      });
      setResendMessage(
        result.message ||
          "If an unverified account exists for that email, a verification link has been sent."
      );
    } catch (err) {
      setResendError(
        err instanceof Error
          ? err.message
          : "Could not send a new verification link."
      );
    } finally {
      setResending(false);
    }
  }

  return (
    <main className="auth-page">
      <section className="auth-card" aria-live="polite">
        <Link href="/login" className="auth-brand">
          The Sweep<span>.</span>
        </Link>

        {status === "verifying" && (
          <>
            <p className="auth-eyebrow">EMAIL VERIFICATION</p>
            <h1>Verifying your email</h1>
            <p className="auth-description">{message}</p>
          </>
        )}

        {status === "verified" && (
          <>
            <p className="auth-eyebrow">ALL SET</p>
            <h1>Email verified</h1>
            <p className="auth-description">
              {verifiedEmail ? (
                <>
                  <strong>{verifiedEmail}</strong> is now verified.
                </>
              ) : (
                "Your email address is now verified."
              )}
            </p>
            <div className="auth-success" role="status">{message}</div>
            <Link className="auth-cta-link" href="/login">
              Continue to sign in
            </Link>
          </>
        )}

        {status === "error" && (
          <>
            <p className="auth-eyebrow">VERIFICATION ISSUE</p>
            <h1>Link couldn&apos;t be verified</h1>
            <div className="auth-error" role="alert">{message}</div>

            <form onSubmit={handleResend}>
              <label htmlFor="resend-email">Send a new verification link</label>
              <input
                id="resend-email"
                type="email"
                autoComplete="email"
                placeholder="you@example.com"
                value={resendEmail}
                onChange={(e) => setResendEmail(e.target.value)}
                required
              />
              {resendMessage && (
                <div className="auth-success" role="status" style={{ marginTop: 12 }}>
                  {resendMessage}
                </div>
              )}
              {resendError && (
                <div className="auth-error" role="alert" style={{ marginTop: 12 }}>
                  {resendError}
                </div>
              )}
              <button type="submit" disabled={resending}>
                {resending ? "Sending..." : "Resend verification email"}
              </button>
            </form>

            <p className="auth-footer">
              Already verified? <Link href="/login">Sign in</Link>
            </p>
          </>
        )}
      </section>
    </main>
  );
}

export default function VerifyEmailPage() {
  return (
    <Suspense
      fallback={
        <main className="auth-page">
          <section className="auth-card" aria-live="polite">
            <Link href="/login" className="auth-brand">
              The Sweep<span>.</span>
            </Link>
            <p className="auth-eyebrow">EMAIL VERIFICATION</p>
            <h1>Verifying your email</h1>
            <p className="auth-description">Confirming your verification link…</p>
          </section>
        </main>
      }
    >
      <VerifyEmailContent />
    </Suspense>
  );
}
