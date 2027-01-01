"use client";

import { FormEvent, useEffect, useState } from "react";
import Link from "next/link";
import { authRequest } from "../../lib/auth";
import { PasswordInput } from "../components/PasswordInput";

type Step = "email" | "otp" | "password" | "done";

export default function ForgotPasswordPage() {
  const [step, setStep] = useState<Step>("email");
  const [email, setEmail] = useState("");
  const [otp, setOtp] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [error, setError] = useState("");
  const [info, setInfo] = useState("");
  const [loading, setLoading] = useState(false);
  const [resending, setResending] = useState(false);
  const [cooldown, setCooldown] = useState(0);

  useEffect(() => {
    if (cooldown <= 0) return;
    const timer = window.setTimeout(() => setCooldown((s) => s - 1), 1000);
    return () => window.clearTimeout(timer);
  }, [cooldown]);

  async function requestOtp(targetEmail: string, isResend = false) {
    if (isResend) {
      setResending(true);
    } else {
      setLoading(true);
    }
    setError("");
    try {
      const result = await authRequest("/forgot-password", {
        email: targetEmail,
      });
      setInfo(
        result.message ||
          "If an account exists for that email, a 6-digit reset code has been sent."
      );
      setCooldown(60);
      setStep("otp");
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Could not send a reset code. Please try again."
      );
    } finally {
      setLoading(false);
      setResending(false);
    }
  }

  async function handleEmailSubmit(event: FormEvent) {
    event.preventDefault();
    const cleaned = email.trim().toLowerCase();
    if (!cleaned) return;
    setEmail(cleaned);
    await requestOtp(cleaned, false);
  }

  async function handleOtpSubmit(event: FormEvent) {
    event.preventDefault();
    const cleanedOtp = otp.replace(/\D/g, "").slice(0, 6);
    if (cleanedOtp.length !== 6) {
      setError("Please enter the 6-digit code from your email.");
      return;
    }

    setLoading(true);
    setError("");
    setInfo("");
    try {
      const result = await authRequest("/verify-reset-otp", {
        email,
        otp: cleanedOtp,
      });
      setOtp(cleanedOtp);
      setInfo(result.message || "Code verified. You can now choose a new password.");
      setStep("password");
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Invalid or expired reset code."
      );
    } finally {
      setLoading(false);
    }
  }

  async function handleResetSubmit(event: FormEvent) {
    event.preventDefault();
    setError("");
    setInfo("");

    if (newPassword.length < 12) {
      setError("Password must contain at least 12 characters.");
      return;
    }
    if (newPassword !== confirmPassword) {
      setError("Passwords do not match.");
      return;
    }

    setLoading(true);
    try {
      const result = await authRequest("/reset-password", {
        email,
        otp,
        new_password: newPassword,
      });
      setInfo(
        result.message ||
          "Password updated successfully. You can now sign in with your new password."
      );
      setStep("done");
    } catch (err) {
      const message =
        err instanceof Error ? err.message : "Could not reset password.";
      setError(message);
      if (
        message.toLowerCase().includes("expired") ||
        message.toLowerCase().includes("invalid") ||
        message.toLowerCase().includes("attempts")
      ) {
        setStep("otp");
      }
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="auth-page">
      <section className="auth-card" aria-live="polite">
        <Link href="/login" className="auth-brand">
          The Sweep<span>.</span>
        </Link>

        {step === "email" && (
          <form onSubmit={handleEmailSubmit}>
            <p className="auth-eyebrow">ACCOUNT RECOVERY</p>
            <h1>Forgot password?</h1>
            <p className="auth-description">
              Enter your email address and we&apos;ll send you a 6-digit code to reset your password.
            </p>

            {error && <div className="auth-error" role="alert">{error}</div>}

            <label htmlFor="reset-email">Email address</label>
            <input
              id="reset-email"
              type="email"
              autoComplete="email"
              placeholder="you@example.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
            />

            <button disabled={loading} type="submit">
              {loading ? "Sending code..." : "Send reset code"}
            </button>

            <p className="auth-footer">
              Remember your password? <Link href="/login">Sign in</Link>
            </p>
          </form>
        )}

        {step === "otp" && (
          <form onSubmit={handleOtpSubmit}>
            <p className="auth-eyebrow">STEP 2 OF 3</p>
            <h1>Enter reset code</h1>
            <p className="auth-description">
              We sent a 6-digit code to <strong>{email}</strong>. Enter it below to continue.
            </p>

            {info && <div className="auth-success" role="status">{info}</div>}
            {error && <div className="auth-error" role="alert">{error}</div>}

            <label htmlFor="reset-otp">6-digit code</label>
            <input
              id="reset-otp"
              className="auth-otp-input"
              type="text"
              inputMode="numeric"
              autoComplete="one-time-code"
              maxLength={6}
              placeholder="000000"
              value={otp}
              onChange={(e) => setOtp(e.target.value.replace(/\D/g, "").slice(0, 6))}
              required
            />

            <button disabled={loading || otp.length !== 6} type="submit">
              {loading ? "Verifying..." : "Verify code"}
            </button>

            <button
              type="button"
              className="auth-secondary-btn"
              disabled={resending || cooldown > 0}
              onClick={() => void requestOtp(email, true)}
            >
              {resending
                ? "Sending..."
                : cooldown > 0
                  ? `Resend code (${cooldown}s)`
                  : "Resend code"}
            </button>

            <p className="auth-footer">
              Wrong email?{" "}
              <button
                type="button"
                className="auth-inline-link"
                onClick={() => {
                  setStep("email");
                  setOtp("");
                  setError("");
                  setInfo("");
                }}
              >
                Change email
              </button>
            </p>
          </form>
        )}

        {step === "password" && (
          <form onSubmit={handleResetSubmit}>
            <p className="auth-eyebrow">STEP 3 OF 3</p>
            <h1>Set new password</h1>
            <p className="auth-description">
              Choose a strong password with at least 12 characters.
            </p>

            {info && <div className="auth-success" role="status">{info}</div>}
            {error && <div className="auth-error" role="alert">{error}</div>}

            <label htmlFor="new-password">New password</label>
            <PasswordInput
              id="new-password"
              autoComplete="new-password"
              minLength={12}
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              required
            />

            <label htmlFor="confirm-password">Confirm new password</label>
            <PasswordInput
              id="confirm-password"
              autoComplete="new-password"
              minLength={12}
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              required
            />

            <button disabled={loading} type="submit">
              {loading ? "Updating password..." : "Change password"}
            </button>
          </form>
        )}

        {step === "done" && (
          <>
            <p className="auth-eyebrow">PASSWORD UPDATED</p>
            <h1>All set</h1>
            <div className="auth-success" role="status">{info}</div>
            <Link className="auth-cta-link" href="/login">
              Sign in with new password
            </Link>
          </>
        )}
      </section>
    </main>
  );
}
