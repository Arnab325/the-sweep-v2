"use client";

import { ChangeEvent, DragEvent, FormEvent, useCallback, useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { resolveApiBase } from "../lib/api-base";
<<<<<<< HEAD
import { MarkdownMessage } from "./components/MarkdownMessage";
=======
>>>>>>> b4abb6a86acae37450323819053de10423ea1772

type Mode = "automatic" | "clean_only" | "analysis_only";
type Json = Record<string, any>;
type AskMessage = { role: "user" | "assistant"; content: string };

const API_DEFAULT = process.env.NEXT_PUBLIC_API_BASE_URL || "";
const operationLabels: Record<string, string> = {
  remove_empty_rows: "Remove fully empty rows", remove_empty_columns: "Remove fully empty columns",
  remove_duplicates: "Remove duplicate rows", trim_whitespace: "Trim extra whitespace",
  normalize_column_names: "Standardize column names", protect_formula_injection: "Protect spreadsheet formulas",
};

function Icon({ name, size = 18 }: { name: string; size?: number }) {
  const paths: Record<string, React.ReactNode> = {
    sweep: <><path d="M4 17.5 17.5 4"/><path d="M10 4h7.5v7.5"/><path d="m4.5 10.5 9 9"/><path d="m3 21 6-6"/></>,
    upload: <><path d="M12 16V4"/><path d="m7 9 5-5 5 5"/><path d="M20 16.5v2A1.5 1.5 0 0 1 18.5 20h-13A1.5 1.5 0 0 1 4 18.5v-2"/></>,
    spark: <><path d="m12 3 1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8L12 3Z"/><path d="m19 16 .9 2.1L22 19l-2.1.9L19 22l-.9-2.1L16 19l2.1-.9L19 16Z"/></>,
    chart: <><path d="M4 19V5"/><path d="M4 19h17"/><path d="m7 15 4-4 3 2 5-7"/></>,
    broom: <><path d="m14 4 6 6"/><path d="m16 2 6 6"/><path d="m3 21 10-10"/><path d="m8 16 5 5"/><path d="m11 13 5 5"/><path d="m14 10 5 5"/></>,
    chevron: <path d="m9 18 6-6-6-6"/>,
    check: <path d="m5 12 4 4L19 6"/>,
    file: <><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8Z"/><path d="M14 2v6h6M8 13h8M8 17h8"/></>,
    download: <><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><path d="m7 10 5 5 5-5M12 15V3"/></>,
    arrow: <><path d="M7 17 17 7M7 7h10v10"/></>,
    close: <><path d="m18 6-12 12M6 6l12 12"/></>,
    logout: <><path d="M10 17l5-5-5-5"/><path d="M15 12H3"/><path d="M12 3h6a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2h-6"/></>,
    settings: <><circle cx="12" cy="12" r="3"/><path d="m19.4 15 .1.1 1.1.9-1 1.7-1.3-.5a8 8 0 0 1-1.5.9l-.2 1.4h-2l-.3-1.4a8 8 0 0 1-1.6-.6l-1.2.8-1.4-1.4.8-1.2a8 8 0 0 1-.6-1.6L7 13.8v-2l1.4-.3a8 8 0 0 1 .6-1.6l-.8-1.2 1.4-1.4 1.2.8a8 8 0 0 1 1.6-.6l.3-1.4h2l.3 1.4a8 8 0 0 1 1.6.6l1.2-.8 1.4 1.4-.8 1.2a8 8 0 0 1 .6 1.6l1.4.3v2l-1.4.3a8 8 0 0 1-.6 1.6Z"/></>,
    info: <><circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 8h.01"/></>,
    grid: <><rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/></>,
    moon: <path d="M20.9 13A9 9 0 0 1 11 3.1 9 9 0 1 0 20.9 13Z"/>,
    sun: <><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.93 4.93l1.42 1.42m11.3 11.3 1.42 1.42M2 12h2m16 0h2M4.93 19.07l1.42-1.42m11.3-11.3 1.42-1.42"/></>,
  };
  return <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{paths[name] || paths.info}</svg>;
}

function prettyBytes(bytes = 0) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / 1024 / 1024).toFixed(2)} MB`;
}

function errorMessage(data: Json, fallback: string) {
  return data?.detail?.error?.message || data?.error?.message || data?.message || fallback;
}

export default function Home() {
  const router = useRouter();
  const [theme, setTheme] = useState<"light" | "dark">("light");
  const [authStatus, setAuthStatus] = useState<"checking" | "authenticated" | "unavailable">("checking");
  const [authCheckAttempt, setAuthCheckAttempt] = useState(0);
  const [authCheckError, setAuthCheckError] = useState("");
  const [userEmail, setUserEmail] = useState<string | null>(null);
  const [loggingOut, setLoggingOut] = useState(false);
  const [authMessage, setAuthMessage] = useState("");
  const [apiBase, setApiBase] = useState(API_DEFAULT);
  const [apiState, setApiState] = useState<"checking" | "online" | "offline">("checking");
  const [mode, setMode] = useState<Mode>("automatic");
  const [file, setFile] = useState<File | null>(null);
  const [fileId, setFileId] = useState("");
  const [filename, setFilename] = useState("");
  const [analysis, setAnalysis] = useState<Json | null>(null);
  const [plan, setPlan] = useState<Json | null>(null);
  const [report, setReport] = useState<Json | null>(null);
  const [preview, setPreview] = useState<Json | null>(null);
  const [jobId, setJobId] = useState("");
  const [selectedOperations, setSelectedOperations] = useState<Record<string, boolean>>({});
  const [missingChoices, setMissingChoices] = useState<Record<string, string>>({});
  const [numericColumns, setNumericColumns] = useState<string[]>([]);
  const [dateColumns, setDateColumns] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [apiEditor, setApiEditor] = useState(false);
  const [page, setPage] = useState(1);
  const [target, setTarget] = useState("");
  const [features, setFeatures] = useState<string[]>([]);
  const [taskType, setTaskType] = useState("auto");
  const [modelPlan, setModelPlan] = useState<Json | null>(null);
  const [askConfigured, setAskConfigured] = useState(false);
  const [askProvider, setAskProvider] = useState("");
  const [askConsent, setAskConsent] = useState(false);
  const [askMessages, setAskMessages] = useState<AskMessage[]>([]);
  const [askDraft, setAskDraft] = useState("");
  const [askLoading, setAskLoading] = useState(false);
  const [askError, setAskError] = useState("");
  const [sourceWarning, setSourceWarning] = useState<Json | null>(null);
  const [pendingFile, setPendingFile] = useState<File | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  const base = useMemo(() => resolveApiBase(apiBase), [apiBase]);

  useEffect(() => {
    if (!fileId) {
      setAskConfigured(false);
      setAskProvider("");
      return;
    }
    let cancelled = false;
    fetch(`${base}/api/v1/llm/status`, { cache: "no-store" })
      .then(response => response.ok ? response.json() : null)
      .then(result => { if (!cancelled) { setAskConfigured(Boolean(result?.configured)); setAskProvider(result?.provider || ""); } })
      .catch(() => { if (!cancelled) { setAskConfigured(false); setAskProvider(""); } });
    return () => { cancelled = true; };
  }, [base, fileId]);

  const checkApi = useCallback(async (url?: string) => {
    setApiState("checking");
    try {
      const response = await fetch(`${resolveApiBase(url ?? API_DEFAULT)}/api/v1/health`, { cache: "no-store" });
      setApiState(response.ok ? "online" : "offline");
    } catch { setApiState("offline"); }
  }, []);

  useEffect(() => {
    const saved = window.localStorage.getItem("sweep-api-base");
    const configuredApi = saved || API_DEFAULT;
    if (saved) setApiBase(configuredApi);
    const savedTheme = window.localStorage.getItem("sweep-theme");
    if (savedTheme === "dark") {
      setTheme("dark");
      document.documentElement.dataset.theme = "dark";
    }
    void checkApi(configuredApi);
  }, []);

  useEffect(() => {
    let cancelled = false;

    async function loadSession() {
      try {
        let token = window.sessionStorage.getItem("sweep-access-token");
        let response: Response | null = null;
        if (token) {
          response = await fetch(`${base}/api/v1/auth/me`, {
            method: "GET",
            headers: { Authorization: `Bearer ${token}` },
            credentials: "include",
            cache: "no-store",
          });
        }

        if (!response || response.status === 401) {
          const refreshed = await fetch(`${base}/api/v1/auth/refresh`, {
            method: "POST",
            credentials: "include",
            cache: "no-store",
          });
          if (!refreshed.ok) {
            if (refreshed.status !== 401 && refreshed.status !== 403) {
              throw new Error(`Could not restore your session (HTTP ${refreshed.status}).`);
            }
            window.sessionStorage.removeItem("sweep-access-token");
            if (!cancelled) {
              setUserEmail(null);
              router.replace("/login");
            }
            return;
          }
          const refreshBody = await refreshed.json();
          token = refreshBody.access_token;
          if (!token) throw new Error("The backend did not return a refreshed session.");
          window.sessionStorage.setItem("sweep-access-token", token);
          response = await fetch(`${base}/api/v1/auth/me`, {
            method: "GET",
            headers: { Authorization: `Bearer ${token}` },
            credentials: "include",
            cache: "no-store",
          });
        }

        if (!response || !response.ok) {
          if (response && (response.status === 401 || response.status === 403)) {
            window.sessionStorage.removeItem("sweep-access-token");
            if (!cancelled) {
              setUserEmail(null);
              router.replace("/login");
            }
            return;
          }
          throw new Error(`Could not verify your session (HTTP ${response?.status ?? "unknown"}).`);
        }

        const user = await response.json();
        if (!cancelled) {
          setUserEmail(user.email ?? user.user?.email ?? "Signed in");
          setAuthCheckError("");
          setAuthStatus("authenticated");
        }
      } catch (err) {
        if (!cancelled) {
          setAuthCheckError(
            err instanceof Error
              ? err.message
              : "Could not verify your session. Check that the backend is running."
          );
          setAuthStatus("unavailable");
        }
      }
    }

    setAuthStatus("checking");
    void loadSession();
    return () => { cancelled = true; };
  }, [base, authCheckAttempt, router]);

  async function handleLogout() {
    setLoggingOut(true);
    setAuthMessage("");
    let logoutFailed = false;
    try {
      const response = await fetch(`${base}/api/v1/auth/logout`, {
        method: "POST",
        credentials: "include",
      });
      if (!response.ok) {
        const body = await response.json().catch(() => null);
        throw new Error(body?.detail || "Logout failed. Please try again.");
      }
    } catch (err) {
      logoutFailed = true;
    } finally {
      window.sessionStorage.removeItem("sweep-access-token");
      window.sessionStorage.removeItem("sweep-logout-warning");
      if (logoutFailed) {
        window.sessionStorage.setItem("sweep-logout-warning", "The server could not confirm logout. Your local session has been cleared; please try again when the server is available.");
      }
      setUserEmail(null);
      router.replace("/login");
      setLoggingOut(false);
    }
  }

  function toggleTheme() {
    const nextTheme = theme === "light" ? "dark" : "light";
    setTheme(nextTheme);
    document.documentElement.dataset.theme = nextTheme;
    window.localStorage.setItem("sweep-theme", nextTheme);
  }

  async function authenticatedFetch(path: string, init?: RequestInit) {
    const send = (token: string | null) => {
      const headers = new Headers(init?.headers);
      if (token) headers.set("Authorization", `Bearer ${token}`);
      return fetch(`${base}${path}`, { ...init, headers, credentials: "include" });
    };
    let token = window.sessionStorage.getItem("sweep-access-token");
    let response = await send(token);
    if (response.status !== 401) return response;

    const refreshed = await fetch(`${base}/api/v1/auth/refresh`, {
      method: "POST",
      credentials: "include",
      cache: "no-store",
    }).catch(() => null);
    if (!refreshed?.ok) return response;
    const refreshBody = await refreshed.json().catch(() => ({}));
    token = typeof refreshBody.access_token === "string" ? refreshBody.access_token : null;
    if (!token) return response;
    window.sessionStorage.setItem("sweep-access-token", token);
    response = await send(token);
    return response;
  }

  async function api<T = Json>(path: string, init?: RequestInit): Promise<T> {
    const response = await authenticatedFetch(path, init);
    const contentType = response.headers.get("content-type") || "";
    const body = contentType.includes("application/json") ? await response.json() : null;
    if (!response.ok) throw new Error(errorMessage(body, `Request failed (${response.status})`));
    return body as T;
  }

  async function downloadProtected(path: string, filename: string) {
    const response = await authenticatedFetch(path);
    if (!response.ok) {
      const body = await response.json().catch(() => ({}));
      setError(errorMessage(body, `Download failed (${response.status})`));
      return;
    }
    const objectUrl = URL.createObjectURL(await response.blob());
    const link = document.createElement("a");
    link.href = objectUrl;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(objectUrl);
  }

  function resetWorkspace() {
    setSourceWarning(null);
    setPendingFile(null);
    setFile(null); setFileId(""); setFilename(""); setAnalysis(null); setPlan(null); setReport(null);
    setPreview(null); setJobId(""); setSelectedOperations({}); setMissingChoices({});
    setNumericColumns([]); setDateColumns([]); setError(""); setNotice(""); setModelPlan(null); setFeatures([]); setPage(1);
    setAskMessages([]); setAskDraft(""); setAskError(""); setAskLoading(false);
    setAskConsent(false);
    if (inputRef.current) inputRef.current.value = "";
  }

async function acceptFile(nextFile?: File) {
  if (!nextFile) return;

  setError("");
  setNotice("");

  if (!nextFile.name.toLowerCase().endsWith(".csv")) {
    setError("Please choose a CSV file to continue.");
    return;
  }

  if (nextFile.size > 50 * 1024 * 1024) {
    setError("The CSV file exceeds the 50 MB limit. Choose a smaller file.");
    return;
  }

  resetWorkspace();

  setFile(nextFile);
  setFilename(nextFile.name);
  setBusy(true);

  try {
    // ---------------------------------------------
    // STEP 1 — provenance intelligence
    // ---------------------------------------------

    const sourceBody = new FormData();

    sourceBody.append(
      "file",
      nextFile
    );

    const sourceCheck = await api<Json>(
      "/api/v1/source/check",
      {
        method: "POST",
        body: sourceBody,
      }
    );

    const verification =
      sourceCheck.source_verification;

    // ---------------------------------------------
    // STEP 2 — only unverified datasets get popup
    // ---------------------------------------------

    if (
      verification?.status === "unverified"
    ) {
      setPendingFile(nextFile);
      setSourceWarning(verification);
      setBusy(false);
      return;
    }

    // ---------------------------------------------
    // STEP 3 — verified / likely government
    // ---------------------------------------------

    await processApprovedFile(nextFile);

  } catch (err) {
    setError(
      err instanceof Error
        ? err.message
        : "Source verification could not be completed."
    );

    setBusy(false);
  }
}
  async function processApprovedFile(nextFile: File) {
  setBusy(true);
  setError("");

  try {
    const body = new FormData();

    body.append("file", nextFile);
    body.append("mode", mode);

    const uploaded = await api<Json>(
      "/api/v1/files/upload",
      {
        method: "POST",
        body,
      }
    );

    setFileId(uploaded.file_id);
    setFilename(uploaded.filename || nextFile.name);

    setAnalysis(uploaded.analysis);
    setPlan(uploaded.cleaning_plan);

    const operations = Object.fromEntries(
      (uploaded.cleaning_plan?.operations || [])
        .map((item: Json) => [
          item.id,
          item.recommended,
        ])
    );

    const missing = Object.fromEntries(
      (uploaded.cleaning_plan?.missing_values || [])
        .map((item: Json) => [
          item.column,
          item.recommended_strategy,
        ])
    );

    setSelectedOperations(operations);
    setMissingChoices(missing);

    const previewBody = await api<Json>(
      `/api/v1/files/${uploaded.file_id}/preview?page=1&page_size=8`
    );

    setPreview(previewBody);

    setNotice(
      mode === "analysis_only"
        ? "Analysis is ready. Your original file has not been changed."
        : "Your review is ready. Check the proposed actions, then approve the clean when you’re comfortable."
    );

    setPendingFile(null);
    setSourceWarning(null);

  } catch (err) {
    setError(
      err instanceof Error
        ? err.message
        : "Upload could not be completed."
    );
  } finally {
    setBusy(false);
  }
}

function onDrop(
  event: DragEvent<HTMLDivElement>
) {
  event.preventDefault();

  setDragging(false);

  const droppedFile =
    event.dataTransfer.files?.[0];

  if (droppedFile) {
    void acceptFile(droppedFile);
  }
}

  async function runCleaning() {
    if (!fileId) return;
    setBusy(true); setError(""); setNotice("");
    try {
      const response = await api<Json>(`/api/v1/files/${fileId}/clean`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ consent: true, operations: selectedOperations, missing_values: missingChoices, numeric_columns: numericColumns, date_columns: dateColumns }),
      });
      setJobId(response.job_id); setReport(response.report);
      const [fullReport, nextPreview] = await Promise.all([
        api<Json>(`/api/v1/jobs/${response.job_id}/report`),
        api<Json>(`/api/v1/jobs/${response.job_id}/preview?page=1&page_size=8`),
      ]);
      setReport(fullReport); setPreview(nextPreview); setPage(1);
      setNotice("Cleaning complete. Review the report and download your cleaned CSV when ready.");
    } catch (err) { setError(err instanceof Error ? err.message : "The cleaning job could not be completed."); }
    finally { setBusy(false); }
  }

  async function loadPage(nextPage: number) {
    if (!fileId) return;
    setPage(nextPage);
    try {
      const path = jobId ? `/api/v1/jobs/${jobId}/preview?page=${nextPage}&page_size=8` : `/api/v1/files/${fileId}/preview?page=${nextPage}&page_size=8`;
      setPreview(await api<Json>(path));
    } catch (err) { setError(err instanceof Error ? err.message : "Could not load these rows."); }
  }

  async function createModelPlan(event: FormEvent) {
    event.preventDefault(); if (!fileId || !target || features.length === 0) return;
    setBusy(true); setError("");
    try {
      setModelPlan(await api<Json>(`/api/v1/files/${fileId}/model-plan`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ target_column: target, feature_columns: features, task_type: taskType }) }));
    } catch (err) { setError(err instanceof Error ? err.message : "Could not create the model plan."); }
    finally { setBusy(false); }
  }

  async function submitAskQuestion(event: FormEvent) {
    event.preventDefault();
    const question = askDraft.trim();
    if (!fileId || !askConfigured || !askConsent || !question || askLoading) return;
    setAskDraft("");
    setAskError("");
    setAskMessages(current => [...current, { role: "user", content: question }]);
    setAskLoading(true);
    try {
      const result = await api<Json>(`/api/v1/files/${fileId}/ask`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          question,
<<<<<<< HEAD
          history: askMessages.slice(-8).map(({ role, content }) => ({ role, content: content.slice(0, 2000) })),
=======
          history: askMessages.slice(-8).map(({ role, content }) => ({ role, content: content.slice(-2000) })),
>>>>>>> b4abb6a86acae37450323819053de10423ea1772
        }),
      });
      setAskMessages(current => [...current, {
        role: "assistant",
        content: result.answer,
      }]);
    } catch (err) {
      setAskError(err instanceof Error ? err.message : "AskLLM could not answer. Please try again.");
    } finally {
      setAskLoading(false);
    }
  }

  function saveApiBase(event: FormEvent) {
    event.preventDefault();
    const value = apiBase.trim().replace(/\/$/, "");
    setApiBase(value); window.localStorage.setItem("sweep-api-base", value); setApiEditor(false); void checkApi(value);
  }

  const rows = preview?.rows || preview?.comparison_rows?.map((row: Json) => row.after) || [];
  const columns = preview?.columns || Object.keys(rows[0] || {});
  const missingRecs: Json[] = plan?.missing_values || [];
  const quality: Json = analysis?.column_quality || {};
  const predictionIdeas = useMemo(() => {
    const names: string[] = analysis?.column_names || [];
    const numeric = new Set(Object.keys(analysis?.numeric_statistics || {}));
    const identifiers = new Set<string>(analysis?.identifier_candidates || []);
    const constants = new Set<string>(analysis?.constant_columns || []);
    const dates = new Set<string>(analysis?.potential_date_columns || []);
    const eligible = names.filter(column => {
      const columnQuality = analysis?.column_quality?.[column] || {};
      return !identifiers.has(column)
        && !constants.has(column)
        && Number(columnQuality.missing_percent || 0) < 50
        && Number(analysis?.unique_values?.[column] || 0) > 1;
    });
    const numericTarget = eligible.find(column => numeric.has(column));
    const categoryTarget = eligible.find(column => !numeric.has(column) && !dates.has(column));
    const ideas = [];
    if (numericTarget) {
      const unique = Number(analysis?.unique_values?.[numericTarget] || 0);
      ideas.push({
        column: numericTarget,
        task: unique > 12 ? "regression" : "classification",
        title: unique > 12 ? "Estimate a number" : "Predict a numeric group",
        detail: unique > 12
          ? `Explore what may influence ${numericTarget}.`
          : `Use ${numericTarget} as an outcome with a small number of levels.`,
      });
    }
    if (categoryTarget) {
      ideas.push({
        column: categoryTarget,
        task: "classification",
        title: "Predict a category",
        detail: `Explore which columns may help explain ${categoryTarget}.`,
      });
    }
    return ideas;
  }, [analysis]);
  const isCleaned = Boolean(jobId);
<<<<<<< HEAD
  const plannerAvailableInputs = useMemo(
    () => (analysis?.column_names || []).filter((column: string) => column !== target),
    [analysis, target]
  );
  const plannerPreviewTask = useMemo(() => {
    if (taskType === "regression") return "Number prediction (regression)";
    if (taskType === "classification") return "Category prediction (classification)";
    if (!target) return "Auto-detect after you pick Y";
    const isNumeric = Object.prototype.hasOwnProperty.call(analysis?.numeric_statistics || {}, target);
    const uniqueCount = Number(analysis?.unique_values?.[target] || 0);
    if (isNumeric && uniqueCount > 12) return "Likely number prediction";
    if (isNumeric && uniqueCount > 0) return "Likely category or group";
    return "Likely category prediction";
  }, [analysis, target, taskType]);
  const plannerTargetMissing = target ? Number(analysis?.column_quality?.[target]?.missing_percent || 0) : 0;
  const plannerReady = Boolean(target && features.length > 0);
=======
>>>>>>> b4abb6a86acae37450323819053de10423ea1772
  const modeLabels: { id: Mode; title: string; short: string; icon: string; description: string }[] = [
    { id: "automatic", title: "Auto workspace", short: "AUTO", icon: "spark", description: "Profile, understand, then clean with your approval." },
    { id: "clean_only", title: "Clean data", short: "CLEAN", icon: "broom", description: "Focus on fixes, missing values and an audit trail." },
    { id: "analysis_only", title: "Analyze data", short: "ANALYZE", icon: "chart", description: "Explore quality and patterns without changing your file." },
  ];

  if (authStatus !== "authenticated") {
    return (
      <main className="auth-page">
        <section className="auth-card" aria-live="polite">
          <Link href="/login" className="auth-brand">
            The Sweep<span>.</span>
          </Link>
          {authStatus === "checking" ? (
            <>
              <p className="auth-eyebrow">SECURE WORKSPACE</p>
              <h1>Checking your session</h1>
              <p className="auth-description">Please wait while we verify your sign-in.</p>
            </>
          ) : (
            <>
              <p className="auth-eyebrow">SESSION CHECK</p>
              <h1>Can’t verify your sign-in</h1>
              <p className="auth-description" role="alert">
                {authCheckError}
              </p>
              <button type="button" onClick={() => setAuthCheckAttempt((attempt) => attempt + 1)}>
                Try again
              </button>
              <p className="auth-footer">
                <Link href="/login">Return to sign in</Link>
              </p>
            </>
          )}
        </section>
      </main>
    );
  }

  return (
    <main className="app-shell">
      <aside className="sidebar">
        <a className="brand" href="#top" aria-label="The Sweep home"><span className="brand-icon"><Icon name="sweep" size={21} /></span><span>The Sweep<span className="brand-period">.</span></span></a>
        <div className="workspace-label">WORKSPACE</div>
        <button className="side-link active"><span className="side-link-icon"><Icon name="grid" /></span>Data studio<span className="side-current" /></button>
        <div className="sidebar-rule" />
        <div className="workspace-label">YOUR PROCESS</div>
        <div className={`rail-step ${!fileId ? "current" : "complete"}`}><span className="step-marker">{fileId ? <Icon name="check" size={13} /> : "1"}</span><span>Upload a file</span></div>
        <div className={`rail-step ${fileId && !isCleaned ? "current" : isCleaned || mode === "analysis_only" && fileId ? "complete" : ""}`}><span className="step-marker">{isCleaned || mode === "analysis_only" && fileId ? <Icon name="check" size={13} /> : "2"}</span><span>Review & prepare</span></div>
        <div className={`rail-step ${isCleaned ? "complete current" : ""}`}><span className="step-marker">{isCleaned ? <Icon name="check" size={13} /> : "3"}</span><span>Explore results</span></div>
        <div className="sidebar-bottom">
          <div className={`connection-card ${apiState}`}><span className="status-dot" /><div><b>{apiState === "online" ? "Backend connected" : apiState === "checking" ? "Checking backend" : "Backend offline"}</b><small>{apiBase ? apiBase.replace(/^https?:\/\//, "") : "same-origin proxy"}</small></div><button title="Configure backend address" onClick={() => setApiEditor(!apiEditor)}><Icon name="settings" size={16} /></button></div>
          {apiEditor && <form className="api-editor" onSubmit={saveApiBase}><label htmlFor="apiBase">Backend API URL</label><input id="apiBase" value={apiBase} onChange={e => setApiBase(e.target.value)} placeholder="http://localhost:8000"/><button className="mini-save" type="submit">Save & reconnect</button><p>For a hosted website, your backend needs a public, reachable URL.</p></form>}
          <div className="local-note"><Icon name="info" size={15} /> Files are processed by your connected backend.</div>
          <div className="user-chip"><div className="avatar">{userEmail ? userEmail.charAt(0).toUpperCase() : "S"}</div><div><b>{userEmail || "Personal workspace"}</b><small>{userEmail ? "Signed in" : "Local session"}</small></div><span className="tiny-chevron">···</span></div>
        </div>
      </aside>

      <section className="main-area" id="top">
        <header className="topbar">
          <div className="breadcrumb">Workspace <Icon name="chevron" size={14} /><b>Data studio</b>{filename && <><Icon name="chevron" size={14} /><span>{filename}</span></>}</div>
          <div className="topbar-actions">
            <span className="privacy-pill"><span className="privacy-dot"/>Private workspace</span>
            <button className="icon-button theme-toggle" type="button" title={`Switch to ${theme === "light" ? "dark" : "light"} mode`} aria-label={`Switch to ${theme === "light" ? "dark" : "light"} mode`} onClick={toggleTheme}><Icon name={theme === "light" ? "moon" : "sun"} /></button>
            <button className="icon-button" type="button" title="Backend settings" onClick={() => setApiEditor(!apiEditor)}><Icon name="settings" /></button>
            {userEmail ? (
              <div className="auth-account">
                <span className="auth-user-mark" aria-hidden="true">{userEmail.slice(0, 1).toUpperCase()}</span>
                <span className="auth-user-email" title={userEmail}>{userEmail}</span>
                <span className="auth-account-divider" aria-hidden="true"/>
                <button className="auth-logout-button" type="button" onClick={() => void handleLogout()} disabled={loggingOut}>
                  <Icon name="logout" size={14}/><span>{loggingOut ? "Signing out…" : "Sign out"}</span>
                </button>
              </div>
            ) : (
              <>
                <Link className="auth-login-button" href="/login">Log In</Link>
                <Link className="auth-register-button" href="/register">Register</Link>
              </>
            )}
          </div>
        </header>
        {authMessage && <p className="auth-error" role="alert">{authMessage}</p>}

        <div className="content-wrap">
          <div className="page-intro"><div><div className="eyebrow"><span className="eyebrow-line"/> A CALMER WAY TO WORK WITH DATA</div><h1>Make your data<br className="mobile-break"/> <em>make sense.</em></h1><p>Clean up the noise. See what’s really there. Get a dataset you can trust.</p></div><div className="intro-badge"><div className="badge-icon"><Icon name="spark" size={19}/></div><div><strong>Thoughtful by design</strong><span>You stay in control at every step</span></div></div></div>

          <section className="mode-section"><div className="section-heading"><div><span className="overline">CHOOSE YOUR WORKFLOW</span><h2>How would you like to begin?</h2></div><span className="step-caption"><i>01</i> / 03</span></div>
            <div className="mode-grid">{modeLabels.map(item => <button key={item.id} className={`mode-card ${mode === item.id ? "selected" : ""}`} onClick={() => { if (!fileId) setMode(item.id); }} disabled={Boolean(fileId)}><div className="mode-card-top"><span className="mode-icon"><Icon name={item.icon} size={19}/></span><span className="mode-code">{item.short}</span></div><strong>{item.title}</strong><span className="mode-description">{item.description}</span><span className="radio-dot" /></button>)}</div>
          </section>

          <section className="upload-section">
            {!fileId ? (
              <>
                <div className="section-heading upload-heading"><div><span className="overline">YOUR DATA, YOUR CALL</span><h2>Bring a CSV into the workspace</h2></div><span className="secure-caption"><span className="lock-icon">✳</span> Original file stays untouched</span></div>
                <div className={`dropzone ${dragging ? "dragging" : ""} ${busy ? "uploading" : ""}`} onDragOver={e => { e.preventDefault(); setDragging(true); }} onDragLeave={() => setDragging(false)} onDrop={onDrop} onClick={() => !busy && inputRef.current?.click()} role="button" tabIndex={0} onKeyDown={e => { if (e.key === "Enter" || e.key === " ") inputRef.current?.click(); }}>
                  <input ref={inputRef} type="file" accept=".csv,text/csv" hidden onChange={(event: ChangeEvent<HTMLInputElement>) => { const selected = event.target.files?.[0]; event.target.value = ""; void acceptFile(selected); }}/>
                  <div className="upload-art"><span className="art-ring ring-one"/><span className="art-ring ring-two"/><span className="upload-icon"><Icon name={busy ? "spark" : "upload"} size={23}/></span><span className="art-spark">✳</span></div>
                  <div className="drop-copy"><h3>{busy ? "Reading your file…" : "Drop your CSV right here"}</h3><p>{busy ? "A quick look at the structure and data quality." : <>or <span>browse files</span> from your computer</>}</p></div>
                  <div className="drop-meta"><span><i className="file-mark">CSV</i> .csv files</span><span className="meta-divider"/><span>Up to 50 MB</span></div>
                </div>
                <div className="upload-footnote"><Icon name="info" size={15}/> Your original upload is preserved. Nothing is cleaned until you approve the proposed changes.</div>
              </>
            ) : (
              <div className="loaded-file-bar">
                <input ref={inputRef} type="file" accept=".csv,text/csv" hidden onChange={(event: ChangeEvent<HTMLInputElement>) => { const selected = event.target.files?.[0]; event.target.value = ""; void acceptFile(selected); }}/>
                <span className="loaded-file-icon"><Icon name="file" size={16}/></span>
                <span className="loaded-file-name">{filename}</span>
                <span className="loaded-file-size">{prettyBytes(file?.size || 0)}</span>
                <button
                  className="loaded-file-remove"
                  type="button"
                  title="Remove file and upload a new one"
                  aria-label="Remove file and upload a new one"
                  onClick={resetWorkspace}
                >
                  <Icon name="close" size={15}/>
                </button>
              </div>
            )}
          </section>

          {error && <div className="alert error-alert"><span>!</span><div><b>Something needs attention</b><p>{error}</p></div><button onClick={() => setError("")}><Icon name="close" size={16}/></button></div>}
          {notice && fileId && <div className="alert success-alert"><span><Icon name="check" size={15}/></span><p>{notice}</p><button onClick={() => setNotice("")}><Icon name="close" size={16}/></button></div>}

          {fileId && analysis && <>
            <section className="results-section">
              <div className="section-heading results-title"><div><span className="overline">{mode === "analysis_only" ? "YOUR DATA PROFILE" : isCleaned ? "CLEANING COMPLETE" : "FIRST LOOK"}</span><h2>{isCleaned ? "A cleaner dataset, with receipts." : mode === "analysis_only" ? "Here’s what your data is telling us." : "Here’s what we found in your file."}</h2><p className="section-subtitle">{filename} <span className="inline-dot"/> {prettyBytes(file?.size || 0)} <span className="inline-dot"/> {analysis.rows?.toLocaleString()} rows · {analysis.columns?.toLocaleString()} columns</p></div><button className="text-button" onClick={resetWorkspace}><Icon name="close" size={15}/> Start over</button></div>
              <div className="metric-grid">
                <Metric icon="grid" label="Rows" value={analysis.rows} detail={report ? `${report.after?.rows ?? analysis.rows} after cleaning` : "Records in your file"} tone="mint"/>
                <Metric icon="file" label="Columns" value={analysis.columns} detail={report ? `${report.after?.columns ?? analysis.columns} after cleaning` : "Fields to explore"} tone="blue"/>
                <Metric icon="spark" label="Missing values" value={Object.values(analysis.missing_values || {}).reduce((sum: number, value: any) => sum + Number(value || 0), 0)} detail={report ? `${report.after?.missing_values ?? 0} remain` : "Across all columns"} tone="peach"/>
                <Metric icon="broom" label="Duplicate rows" value={analysis.duplicate_rows ?? 0} detail={report ? `${report.changes?.duplicates_removed ?? 0} removed` : "Exact matches found"} tone="lavender"/>
              </div>
              {analysis?.data_intelligence && (
  <section className="intelligence-section">

    <div className="section-heading">
      <div>
        <span className="eyebrow">
          DATA INTELLIGENCE
        </span>

        <h2>
          Dataset health
        </h2>
      </div>

      <span className="quality-grade">
        {analysis.data_intelligence.quality_grade}
      </span>
    </div>

    <div className="intelligence-grid">

      <article className="intelligence-metric">
        <span>Quality score</span>

        <strong>
          {analysis.data_intelligence.quality_score}
        </strong>

        <small>/ 100</small>
      </article>

      <article className="intelligence-metric">
        <span>Completeness</span>

        <strong>
          {analysis.data_intelligence.completeness_score}
        </strong>

        <small>%</small>
      </article>

      <article className="intelligence-metric">
        <span>Duplicate rows</span>

        <strong>
          {analysis.data_intelligence.duplicate_rows}
        </strong>

        <small>
          {analysis.data_intelligence.duplicate_percent}%
        </small>
      </article>

      <article className="intelligence-metric">
        <span>PII signals</span>

        <strong>
          {analysis.data_intelligence.pii_findings?.length || 0}
        </strong>

        <small>columns</small>
      </article>

    </div>

    <div className="intelligence-details">

      <div>
        <h4>Outlier signals</h4>

        <p>
          {analysis.data_intelligence.outliers?.length || 0}
          {" "}
          numeric columns contain potential outliers.
        </p>
      </div>

      <div>
        <h4>Constant columns</h4>

        <p>
          {analysis.data_intelligence.constant_columns?.length || 0}
          {" "}
          columns contain only one unique value.
        </p>
      </div>

      <div>
        <h4>High-cardinality columns</h4>

        <p>
          {analysis.data_intelligence.high_cardinality_columns?.length || 0}
          {" "}
          columns have very high uniqueness.
        </p>
      </div>

    </div>

  </section>
)}

              {mode !== "clean_only" && analysis.data_quality && <div className="quality-card"><div className="quality-copy"><span className="overline">OVERALL DATA COMPLETENESS</span><strong>{analysis.data_quality.completeness_percent}<small>%</small></strong><span className="quality-caption">of cells have a value</span></div><div className="quality-meter-wrap"><div className="quality-meter"><span style={{ width: `${analysis.data_quality.completeness_percent}%` }}/></div><div className="quality-meter-labels"><span>0%</span><span>Looking good</span><span>100%</span></div><div className="quality-note"><span className="quality-note-dot"/>{analysis.data_quality.high_missing_columns?.length ? `${analysis.data_quality.high_missing_columns.length} columns have 50% or more missing values` : "No columns have critically high missingness"}</div></div><div className="quality-decoration">✳</div></div>}
              {analysis?.provenance && (
  <section className="intelligence-card">
    <div className="intelligence-card-header">
      <div>
        <span className="eyebrow">
          DATA PROVENANCE
        </span>

        <h3>
          Government Source Assessment
        </h3>
      </div>

      <span
        className={`provenance-badge ${
          analysis.provenance.status
        }`}
      >
        {analysis.provenance.status ===
        "verified"
          ? "Verified"
          : analysis.provenance.status ===
            "likely_government"
          ? "Likely Government"
          : "Unverified"}
      </span>
    </div>

    <div className="provenance-score">
      <strong>
        {analysis.provenance.confidence ?? 0}%
      </strong>

      <span>
        provenance confidence
      </span>
    </div>

    {analysis.provenance.reasons?.map(
      (reason: string, index: number) => (
        <p
          key={index}
          className="provenance-reason"
        >
          ✓ {reason}
        </p>
      )
    )}

    {analysis.provenance.evidence?.length > 0 && (
      <div className="provenance-evidence">
        <strong>Evidence detected</strong>

        {analysis.provenance.evidence
          .slice(0, 5)
          .map(
            (item: Json, index: number) => (
              <div key={index}>
                <span>
                  {String(item.type)
                    .replaceAll("_", " ")}
                </span>

                <small>
                  {item.strength}
                </small>
              </div>
            )
          )}
      </div>
    )}
  </section>
)}
            </section>

            {analysis?.data_intelligence && <DataQualityAlerts analysis={analysis} />}



            {mode !== "analysis_only" && !isCleaned && plan && <section className="review-panel"><div className="review-heading"><div className="review-heading-icon"><Icon name="broom" size={20}/></div><div><span className="overline">REVIEW BEFORE WE SWEEP</span><h2>{mode === "clean_only" ? "Choose what to clean." : "A cleaning plan, ready for you."}</h2><p>We’ve suggested a few careful improvements. You can change any of them before proceeding.</p></div><span className="consent-required"><span/> YOUR APPROVAL REQUIRED</span></div>
              <div className="review-body"><div className="plan-column"><h3><span className="plan-number">A</span> General tidy-up <span className="plan-count">{plan.operations?.filter((op: Json) => selectedOperations[op.id]).length || 0} selected</span></h3><div className="operation-list">{plan.operations?.map((operation: Json) => <label className="operation-row" key={operation.id}><input type="checkbox" checked={Boolean(selectedOperations[operation.id])} onChange={e => setSelectedOperations(prev => ({ ...prev, [operation.id]: e.target.checked }))}/><span className="custom-check"><Icon name="check" size={13}/></span><span className="operation-text"><b>{operationLabels[operation.id] || operation.id}</b><small>{operation.description}</small></span><span className="affected-count">{Number(operation.affected || 0).toLocaleString()}<small>affected</small></span></label>)}</div></div>
                <div className="plan-column missing-column"><h3><span className="plan-number">B</span> Missing values <span className="plan-count">{missingRecs.length} columns</span></h3>{missingRecs.length ? <div className="missing-list">{missingRecs.map((item: Json) => <div className="missing-row" key={item.column}><div className="missing-col-name"><b title={item.source_column}>{item.column}</b><small>{Number(item.missing_count).toLocaleString()} empty · {item.missing_percent}%</small></div><div className="missing-choice"><select aria-label={`How to handle missing values in ${item.column}`} value={missingChoices[item.column] || item.recommended_strategy} onChange={e => setMissingChoices(prev => ({ ...prev, [item.column]: e.target.value }))}><option value="median">Fill with median</option><option value="mean">Fill with mean</option><option value="mode">Fill with most common</option><option value="keep">Leave empty</option><option value="drop_rows">Remove affected rows</option><option value="fill:">Fill with custom value…</option></select>{missingChoices[item.column] === "fill:" && <input className="custom-value" placeholder="Type a fill value" onBlur={e => setMissingChoices(prev => ({ ...prev, [item.column]: `fill:${e.target.value}` }))} onChange={e => setMissingChoices(prev => ({ ...prev, [item.column]: `fill:${e.target.value}` }))}/>}</div><span className={`risk-tag ${item.risk}`}>{item.risk} risk</span><p className="why-text">{item.why}</p></div>)}</div> : <div className="all-clear"><span><Icon name="check" size={16}/></span> No missing values found. Nothing to fill.</div>}</div>
                {(plan.type_conversions?.numeric_candidates?.length > 0 || plan.type_conversions?.date_candidates?.length > 0) && <div className="plan-column conversion-column"><h3><span className="plan-number">C</span> Possible type fixes <span className="plan-count">Optional</span></h3><p className="conversion-note">Only select these if the values should be treated as a number or date. Unreadable values become missing.</p><div className="conversion-grid">{plan.type_conversions.numeric_candidates.map((item: Json) => <label className="conversion-chip" key={`n-${item.column}`}><input type="checkbox" checked={numericColumns.includes(item.column)} onChange={e => setNumericColumns(prev => e.target.checked ? [...prev, item.column] : prev.filter(v => v !== item.column))}/><span className="custom-check"><Icon name="check" size={13}/></span><span><b>{item.column}</b><small>Convert text to number · {Math.round(item.confidence * 100)}% match</small></span></label>)}{plan.type_conversions.date_candidates.map((item: Json) => <label className="conversion-chip" key={`d-${item.column}`}><input type="checkbox" checked={dateColumns.includes(item.column)} onChange={e => setDateColumns(prev => e.target.checked ? [...prev, item.column] : prev.filter(v => v !== item.column))}/><span className="custom-check"><Icon name="check" size={13}/></span><span><b>{item.column}</b><small>Normalize as date · {Math.round(item.confidence * 100)}% match</small></span></label>)}</div></div>}
              </div>
              <div className="review-footer"><span className="approval-note"><Icon name="info" size={16}/>{plan.confirmation_text}</span><button className="primary-button" onClick={runCleaning} disabled={busy}><Icon name={busy ? "spark" : "broom"} size={17}/>{busy ? "Sweeping your data…" : "Approve & clean data"}<Icon name="chevron" size={16}/></button></div>
            </section>}

            {mode !== "clean_only" && analysis.visualizations?.length > 0 && <section className="charts-section"><div className="section-heading"><div><span className="overline">A LITTLE MORE CONTEXT</span><h2>Patterns worth a closer look.</h2></div><span className="chart-count">{analysis.visualizations.length} VISUALS</span></div><div className="chart-grid">{analysis.visualizations.map((chart: Json) => <article className={`chart-card ${chart.id === "column-completeness" || chart.id === "missing-values" ? "wide-chart" : ""}`} key={chart.id}><div className="chart-card-heading"><div><span className="chart-kicker">{chart.kind === "histogram" ? "DISTRIBUTION" : chart.id === "missing-values" ? "DATA GAPS" : "COMPLETENESS"}</span><h3>{chart.title}</h3></div><span className="chart-menu">···</span></div><img className="chart-image" alt={chart.title} src={`data:image/svg+xml;charset=utf-8,${encodeURIComponent(chart.svg)}`}/></article>)}</div></section>}

            <section className="insights-section" aria-labelledby="insights-title">
              <div className="insights-section-heading">
                <span className="overline">YOUR NEXT STEP</span>
                <h2 id="insights-title">Ask a question or plan a prediction</h2>
                <p>Explore your dataset or map out a practical prediction plan.</p>
              </div>
              <div className={`insights-grid ${mode === "clean_only" ? "single-insight" : ""}`}>
            <section className="askllm-card" aria-labelledby="askllm-title">
              <div className="askllm-heading">
                <div className="askllm-icon"><Icon name="spark" size={19}/></div>
                <div><span className="overline">YOUR CSV, IN CONTEXT</span><h2 id="askllm-title">AskLLM</h2><p>Ask questions about the data in {filename}.</p></div>
              </div>
              <p className="askllm-privacy">AskLLM sends your prompt and a compact summary of the CSV structure and aggregate statistics to {askProvider || "Groq"}. CSV rows and cell values are not sent.</p>
              <p className="askllm-privacy">Note: RAG support is planned for a future version of AskLLM.</p>
              <label className="askllm-consent"><input type="checkbox" checked={askConsent} onChange={event => setAskConsent(event.target.checked)} disabled={!askConfigured}/> I understand that my prompt and CSV summary are sent to Groq to generate answers.</label>
              {!askConfigured && <div className="askllm-setup" role="status">AskLLM is waiting for the Groq API key. Add <code>GROQ_API_KEY</code> to <code>backend/.env</code> and restart the backend to enable it.</div>}
<<<<<<< HEAD
              {askMessages.length > 0 && <div className="askllm-messages" aria-live="polite">{askMessages.map((message, index) => <article className={`askllm-message ${message.role}`} key={`${index}-${message.role}`}><b>{message.role === "user" ? "You" : "AskLLM"}</b>{message.role === "assistant" ? <MarkdownMessage content={message.content} /> : <p className="askllm-user-text">{message.content}</p>}</article>)}{askLoading && <div className="askllm-loading" role="status">Preparing an answer from the CSV summary…</div>}</div>}
=======
              {askMessages.length > 0 && <div className="askllm-messages" aria-live="polite">{askMessages.map((message, index) => <article className={`askllm-message ${message.role}`} key={`${index}-${message.role}`}><b>{message.role === "user" ? "You" : "AskLLM"}</b><p>{message.content}</p></article>)}{askLoading && <div className="askllm-loading" role="status">Preparing an answer from the CSV summary…</div>}</div>}
>>>>>>> b4abb6a86acae37450323819053de10423ea1772
              {askError && <p className="askllm-error" role="alert">{askError}</p>}
              <form className="askllm-form" onSubmit={submitAskQuestion}><input aria-label="Ask a question about your CSV" value={askDraft} onChange={event => setAskDraft(event.target.value)} placeholder="For example: What patterns do you notice?" maxLength={1000} disabled={!askConfigured || askLoading}/><button type="submit" disabled={!askConfigured || !askConsent || askLoading || !askDraft.trim()}>{askLoading ? "Thinking…" : "Ask"}<Icon name="arrow" size={15}/></button></form>
            </section>

<<<<<<< HEAD
            {mode !== "clean_only" && !modelPlan && (
              <section className="model-card" aria-labelledby="prediction-planner-title">
                <div className="model-card-heading">
                  <div className="model-symbol"><Icon name="spark" size={18}/></div>
                  <div>
                    <span className="overline">PREDICTION PLANNER</span>
                    <h2 id="prediction-planner-title">Plan a prediction</h2>
                    <p>Pick what to predict and which columns help explain it.</p>
                  </div>
                </div>

                <div className="prediction-ideas">
                  <div className="prediction-ideas-heading">
                    <span className="overline">QUICK START</span>
                    <span>{predictionIdeas.length ? "SUGGESTED TARGETS" : "TIP"}</span>
                  </div>
                  {predictionIdeas.length ? predictionIdeas.map((idea: Json) => {
                    const isSelected = target === idea.column;
                    return (
                      <div className={`prediction-idea ${isSelected ? "active" : ""}`} key={idea.column}>
                        <div className="prediction-idea-copy">
                          <b>{idea.title}</b>
                          <p><code className="planner-col-code">{idea.column}</code> · {idea.task === "regression" ? "number" : "category"}</p>
                        </div>
                        <button
                          type="button"
                          className={isSelected ? "selected" : ""}
                          onClick={() => {
                            setTarget(idea.column);
                            setFeatures(current => current.filter(column => column !== idea.column));
                            setTaskType(idea.task);
                          }}
                        >
                          {isSelected ? <><Icon name="check" size={13}/> Using</> : "Use"}
                        </button>
                      </div>
                    );
                  }) : (
                    <p className="prediction-ideas-empty">Pick a column representing an amount, time, or category you want to predict.</p>
                  )}
                </div>

                <form className="model-form" onSubmit={createModelPlan}>
                  <div className="planner-field">
                    <label htmlFor="planner-target">
                      <span className="planner-step">1</span>
                      Outcome to predict
                      <span className="planner-badge">Y</span>
                    </label>
                    <select
                      id="planner-target"
                      value={target}
                      onChange={e => {
                        const nextTarget = e.target.value;
                        setTarget(nextTarget);
                        setFeatures(current => current.filter(column => column !== nextTarget));
                      }}
                    >
                      <option value="">Choose a target column…</option>
                      {analysis.column_names?.map((column: string) => <option key={column}>{column}</option>)}
                    </select>
                  </div>

                  <div className="planner-field planner-field-grow">
                    <div className="planner-field-row">
                      <span className="planner-label">
                        <span className="planner-step">2</span>
                        Input columns
                        <span className="planner-badge">X</span>
                      </span>
                      <div className="planner-quick-actions">
                        <span className="planner-count">{features.length} selected</span>
                        {plannerAvailableInputs.length > 0 && (
                          <button
                            type="button"
                            className="planner-link-btn"
                            onClick={() => setFeatures(features.length === plannerAvailableInputs.length ? [] : plannerAvailableInputs)}
                          >
                            {features.length === plannerAvailableInputs.length ? "Clear" : "Select all"}
                          </button>
                        )}
                      </div>
                    </div>
                    <div className="planner-chip-box" role="group" aria-label="Input columns">
                      {plannerAvailableInputs.length ? (
                        plannerAvailableInputs.map((column: string) => {
                          const checked = features.includes(column);
                          return (
                            <button
                              key={column}
                              type="button"
                              className={`planner-chip ${checked ? "checked" : ""}`}
                              aria-pressed={checked}
                              onClick={() => setFeatures(current => checked ? current.filter(item => item !== column) : [...current, column])}
                              title={column}
                            >
                              <span className="planner-chip-check" aria-hidden="true">{checked ? <Icon name="check" size={11}/> : null}</span>
                              <span>{column}</span>
                            </button>
                          );
                        })
                      ) : (
                        <span className="planner-chip-empty">No other columns available.</span>
                      )}
                    </div>
                  </div>

                  <div className="planner-field">
                    <label htmlFor="planner-task">
                      <span className="planner-step">3</span>
                      Prediction type
                    </label>
                    <select id="planner-task" value={taskType} onChange={e => setTaskType(e.target.value)}>
                      <option value="auto">Auto-detect (recommended)</option>
                      <option value="classification">Category (classification)</option>
                      <option value="regression">Number (regression)</option>
                    </select>
                  </div>

                  <div className={`planner-summary ${plannerReady ? "ready" : ""}`} aria-live="polite">
                    <div className="planner-summary-top">
                      <span className="planner-summary-label">LIVE PREVIEW</span>
                      <span className={`planner-status-pill ${plannerReady ? "ready" : ""}`}>
                        {plannerReady ? "Ready" : !target ? "Pick target Y" : "Pick inputs X"}
                      </span>
                    </div>
                    <p className="planner-equation">
                      <span className="planner-eq-pill y">{target || "Target (Y)"}</span>
                      <span className="planner-eq-arrow" aria-hidden="true">←</span>
                      <span className="planner-eq-inputs">
                        {features.length
                          ? features.slice(0, 3).join(", ") + (features.length > 3 ? ` +${features.length - 3} more` : "")
                          : "Choose 1+ inputs (X)"}
                      </span>
                    </p>
                    <div className="planner-summary-meta">
                      <span>{plannerPreviewTask}</span>
                      {target && plannerTargetMissing > 0 && (
                        <span className="planner-summary-warn">{plannerTargetMissing}% missing in Y</span>
                      )}
                    </div>
                  </div>

                  <button className="planner-submit" type="submit" disabled={busy || !plannerReady}>
                    {busy ? "Building plan…" : "Build my model plan"}
                    <Icon name="arrow" size={15}/>
                  </button>
                </form>
              </section>
            )}
            {mode !== "clean_only" && modelPlan && (
              <section className="model-card model-result" aria-labelledby="prediction-result-title">
                <div className="model-result-top">
                  <div>
                    <span className="overline">STARTING PLAN · {modelPlan.task_type?.toUpperCase()}</span>
                    <h2 id="prediction-result-title">
                      {modelPlan.target?.column}
                      <span className="role-pill">Y · outcome</span>
                    </h2>
                  </div>
                  <button type="button" className="planner-edit-btn" onClick={() => setModelPlan(null)}>Edit</button>
                </div>

                <div className="model-result-group">
                  <h3>Input columns ({modelPlan.features?.length || 0})</h3>
                  <div className="model-features">
                    {modelPlan.features?.map((feature: Json) => (
                      <span key={feature.column}>{feature.column} <small>X</small></span>
                    ))}
                  </div>
                </div>

                <div className="model-result-group">
                  <h3>Suggested baseline models</h3>
                  <div className="algorithm-list">
                    {modelPlan.suggested_baseline_algorithms?.map((algo: string) => (
                      <span key={algo}>{algo}</span>
                    ))}
                  </div>
                </div>

                {modelPlan.warnings?.length > 0 && (
                  <div className="model-warnings">
                    {modelPlan.warnings.map((warning: Json, index: number) => (
                      <div className="model-warning" key={index}>
                        <Icon name="info" size={15}/>
                        <span>{warning.message}</span>
                      </div>
                    ))}
                  </div>
                )}

                <div className="planner-next-steps">
                  <h3>Recommended next steps</h3>
                  <ol>
                    <li>Handle missing values before training.</li>
                    <li>Split rows into training and test sets.</li>
                    <li>Compare the baseline models listed above.</li>
                  </ol>
                </div>

                <p className="model-disclaimer">{modelPlan.notice}</p>
              </section>
            )}
=======
            {mode !== "clean_only" && !modelPlan && <section className="model-card"><div className="model-card-heading"><div className="model-symbol"><Icon name="spark" size={20}/></div><div><span className="overline">PREDICTION PLANNER</span><h2>Thinking about a prediction?</h2><p>Choose an outcome and useful inputs. We’ll suggest a sensible starting plan.</p></div></div><div className="prediction-ideas"><div className="prediction-ideas-heading"><span className="overline">IDEAS FROM YOUR COLUMNS</span><span>START HERE</span></div>{predictionIdeas.length ? predictionIdeas.map((idea: Json, index: number) => <article className="prediction-idea" key={idea.column}><span className="prediction-idea-number">0{index + 1}</span><div className="prediction-idea-copy"><b>{idea.title}</b><p>{idea.detail}</p></div><button type="button" onClick={() => { setTarget(idea.column); setFeatures(current => current.filter(column => column !== idea.column)); setTaskType(idea.task); }}>Use outcome</button></article>) : <p className="prediction-ideas-empty">Try an outcome you want to estimate, such as an amount or a delivery time, or a category you want to predict, such as a status.</p>}<p className="prediction-ideas-tip">Choose an outcome first, then select inputs that would be available before that outcome is known.</p></div><form className="model-form" onSubmit={createModelPlan}><label>Outcome to predict <span>Y</span><select value={target} onChange={e => { const nextTarget = e.target.value; setTarget(nextTarget); setFeatures(current => current.filter(column => column !== nextTarget)); }}><option value="">Select a target column</option>{analysis.column_names?.map((column: string) => <option key={column}>{column}</option>)}</select></label><label>What might help predict it? <span>X</span><select multiple value={features} onChange={e => setFeatures(Array.from(e.target.selectedOptions).map(option => option.value))}>{analysis.column_names?.filter((column: string) => column !== target).map((column: string) => <option key={column}>{column}</option>)}</select><small>Use Ctrl / ⌘ to select more than one.</small></label><label>Question type<select value={taskType} onChange={e => setTaskType(e.target.value)}><option value="auto">Help me infer this</option><option value="classification">Classification — predict a category</option><option value="regression">Regression — predict a number</option></select></label><button className="secondary-button" type="submit" disabled={busy || !target || !features.length}>{busy ? "Building plan…" : "Build my model plan"}<Icon name="arrow" size={16}/></button></form></section>}
            {mode !== "clean_only" && modelPlan && <section className="model-card model-result"><span className="overline">YOUR STARTING PLAN · {modelPlan.task_type?.toUpperCase()}</span><h2>Outcome: {modelPlan.target?.column} <span className="role-pill">Y · dependent</span></h2><div className="model-features">{modelPlan.features?.map((feature: Json) => <span key={feature.column}>{feature.column} <small>X</small></span>)}</div><h3>Suggested baselines</h3><div className="algorithm-list">{modelPlan.suggested_baseline_algorithms?.map((algo: string) => <span key={algo}>{algo}</span>)}</div><p className="model-disclaimer">{modelPlan.notice}</p>{modelPlan.warnings?.map((warning: Json, index: number) => <div className="model-warning" key={index}><Icon name="info" size={15}/>{warning.message}</div>)}</section>}
>>>>>>> b4abb6a86acae37450323819053de10423ea1772
              </div>
            </section>

            <section className="table-section"><div className="table-heading"><div><span className="overline">{isCleaned ? "CLEANED DATA PREVIEW" : "A GLIMPSE INSIDE"}</span><h2>{isCleaned ? "Your rows, after the sweep." : "A few rows from your file."}</h2><p>{isCleaned ? "Your original remains untouched; this is the cleaned output." : "This is a preview, not the full dataset."}</p></div>{jobId && <div className="download-actions"><a className="download-button" href={`${base}/api/v1/jobs/${jobId}/download`} onClick={event => { event.preventDefault(); void downloadProtected(`/api/v1/jobs/${jobId}/download`, `cleaned-${filename || "file.csv"}`); }}><Icon name="download" size={16}/> Cleaned CSV</a><a className="report-link" href={`${base}/api/v1/jobs/${jobId}/report/download`} onClick={event => { event.preventDefault(); void downloadProtected(`/api/v1/jobs/${jobId}/report/download`, `the-sweep-report-${jobId}.pdf`); }}>Download report <Icon name="arrow" size={13}/></a></div>}</div>
              {report && <div className="report-strip"><span className="report-check"><Icon name="check" size={14}/></span><span><b>Cleaning report ready</b><small>{report.changes?.missing_values_filled ?? 0} values filled · {report.changes?.rows_removed ?? 0} empty rows removed · {report.changes?.duplicates_removed ?? 0} duplicates removed</small></span><a href="#report-detail">View report <Icon name="chevron" size={13}/></a></div>}
              <div className="data-table-wrap">{rows.length ? <table className="data-table"><thead><tr><th className="row-number">#</th>{columns.map((column: string) => <th key={column}>{column}<span className="column-type">{typeof rows[0]?.[column] === "number" ? "123" : "Aa"}</span></th>)}</tr></thead><tbody>{rows.map((row: Json, rowIndex: number) => <tr key={rowIndex}><td className="row-number">{preview?.comparison_rows?.[rowIndex]?.source_row != null ? Number(preview.comparison_rows[rowIndex].source_row) + 1 : (page - 1) * 8 + rowIndex + 1}</td>{columns.map((column: string) => { const value = row[column]; const missing = value == null || value === ""; return <td key={column}>{missing ? <span className="missing-value">— empty —</span> : String(value)}</td>; })}</tr>)}</tbody></table> : <div className="empty-table">No preview rows to show.</div>}</div>
              <div className="table-footer"><span>Showing {rows.length ? `${(page - 1) * 8 + 1}–${(page - 1) * 8 + rows.length}` : 0} of {Number(preview?.total_rows ?? analysis.rows).toLocaleString()} rows</span><div className="pagination"><button onClick={() => void loadPage(Math.max(1, page - 1))} disabled={page <= 1 || busy}>‹</button><span>Page {page}</span><button onClick={() => void loadPage(page + 1)} disabled={!preview || (page * 8 >= Number(preview.total_rows)) || busy}>›</button></div></div>
            </section>

            {report && <section id="report-detail" className="report-detail"><div className="report-detail-heading"><div><span className="overline">THE SWEEP REPORT</span><h2>What changed — and why.</h2><p>A clear record of what the backend did to your copy.</p></div><span className="report-ready"><Icon name="check" size={14}/> VALIDATED</span></div><div className="report-stats">{[["Rows removed", report.changes?.rows_removed ?? 0], ["Columns removed", report.changes?.columns_removed ?? 0], ["Whitespace trimmed", report.changes?.values_trimmed ?? 0], ["Formula cells protected", report.changes?.formula_cells_protected ?? 0], ["Numeric values converted", Object.values(report.changes?.numeric_values_converted || {}).reduce((sum: number, n: any) => sum + Number(n), 0)], ["Date values normalized", Object.values(report.changes?.dates_normalized || {}).reduce((sum: number, n: any) => sum + Number(n), 0)]].map(([label, value]) => <div className="report-stat" key={String(label)}><span>{label}</span><b>{Number(value).toLocaleString()}</b></div>)}</div>{report.changes?.missing_values_handling && <div className="fill-audit"><h3>Missing value decisions</h3>{Object.entries(report.changes.missing_values_handling).map(([column, item]: [string, any]) => <div className="fill-audit-row" key={column}><b>{column}</b><span>{item.strategy.replaceAll("_", " ")}</span><span>{item.values_filled || 0} filled</span>{item.fill_value != null && <small>with {String(item.fill_value)}</small>}</div>)}</div>}{report.warnings?.length > 0 && <div className="warnings-list"><b>Notes from the cleaning process</b>{report.warnings.map((warning: string, index: number) => <p key={index}><Icon name="info" size={14}/>{warning}</p>)}</div>}{report.changes?.audit_events_truncated > 0 && <p className="audit-note">Audit detail is capped at 500 events. {report.changes.audit_events_truncated} additional events are summarized in the report totals.</p>}</section>}

            {report && <QualityScoreCard report={report} />}
          </>}

          <footer className="footer"><a className="footer-brand" href="#top"><Icon name="sweep" size={16}/> The Sweep<span>.</span></a><span>Clear data. Confident decisions.</span><span>Built for careful work with real data.</span></footer>
        </div>
      </section>
      {sourceWarning && pendingFile && (
  <div className="source-modal-backdrop">
    <div
      className="source-modal"
      role="dialog"
      aria-modal="true"
      aria-labelledby="source-warning-title"
    >
      <button
        className="source-modal-close"
        type="button"
        aria-label="Close"
        onClick={() => {
          setSourceWarning(null);
          setPendingFile(null);
          setFile(null);
          setFilename("");
          setBusy(false);
        }}
      >
        <Icon name="close" size={18} />
      </button>

      <div className="source-modal-icon">
        <Icon name="info" size={25} />
      </div>

      <span className="overline">
        SOURCE CHECK
      </span>

      <h2 id="source-warning-title">
        Dataset provenance could not be verified
      </h2>
      <p>
      The Sweep could not establish a strong government
      provenance signal from this CSV.
    </p>

    <div className="source-confidence-card">
      <div>
        <span>Provenance confidence</span>
        <strong>
          {sourceWarning?.confidence ?? 0}%
        </strong>
      </div>

      <small>
        {sourceWarning?.reasons?.[0] ||
          "No reliable government provenance evidence was found."}
      </small>
    </div>

      <p>
        The CSV does not contain verifiable government-source
        information such as a recognized government-domain URL.
      </p>

      <div className="source-modal-file">
        <Icon name="file" size={18} />
        <div>
          <b>{pendingFile.name}</b>
          <small>
            This does not mean the dataset is unsafe or unusable.
          </small>
        </div>
      </div>

      <div className="source-modal-note">
        <Icon name="info" size={16} />
        <span>
          You can still continue. The Sweep will process the
          dataset normally after your confirmation.
        </span>
      </div>

      <div className="source-modal-actions">
        <button
          className="secondary-button"
          type="button"
          onClick={() => {
            setSourceWarning(null);
            setPendingFile(null);
            setFile(null);
            setFilename("");
            setBusy(false);

            if (inputRef.current) {
              inputRef.current.value = "";
            }
          }}
        >
          Cancel
        </button>

        <button
          className="primary-button"
          type="button"
          onClick={() => {
            const fileToProcess = pendingFile;

            setSourceWarning(null);
            setPendingFile(null);

            if (fileToProcess) {
              void processApprovedFile(fileToProcess);
            }
          }}
        >
          Continue Anyway
          <Icon name="arrow" size={16} />
        </button>
      </div>
    </div>
  </div>
)}
    </main>
  );
}

function DataQualityAlerts({ analysis }: { analysis: Json }) {
  const di = analysis.data_intelligence;
  const totalRows = Math.max(1, analysis.rows ?? 1);

  type AlertItem = { level: "warn" | "critical" | "ok"; key: string; title: string; detail: string };
  const alerts: AlertItem[] = [];

  // ── High missingness (per-column, from column_quality) ──────────────
  const colQuality: Record<string, Json> = analysis.column_quality || {};
  const highMissCols = Object.entries(colQuality)
    .filter(([, q]) => (q.missing_percent ?? 0) >= 20)
    .sort(([, a], [, b]) => b.missing_percent - a.missing_percent);

  for (const [col, q] of highMissCols) {
    const pct: number = q.missing_percent;
    alerts.push({
      level: pct >= 50 ? "critical" : "warn",
      key: `miss-${col}`,
      title: "High missingness",
      detail: `"${col}" contains ${pct}% missing values.`,
    });
  }

  // ── PII signals ──────────────────────────────────────────────────────
  const piiFindings: Json[] = di.pii_findings ?? [];
  for (const p of piiFindings) {
    alerts.push({
      level: p.risk === "high" ? "critical" : "warn",
      key: `pii-${p.column}`,
      title: "Potential PII",
      detail: `"${p.column}" may contain ${p.type.replaceAll("_", " ")} (${p.risk} risk).`,
    });
  }

  // ── Outliers ─────────────────────────────────────────────────────────
  const outliers: Json[] = di.outliers ?? [];
  if (outliers.length > 0) {
    const names = outliers.map((o: Json) => `"${o.column}"`).join(", ");
    alerts.push({
      level: "warn",
      key: "outliers",
      title: "Potential outliers",
      detail: `${names} contain${outliers.length === 1 ? "s" : ""} statistically unusual observations (IQR method).`,
    });
  }

  // ── Duplicate rows ───────────────────────────────────────────────────
  const dupRows: number = analysis.duplicate_rows ?? 0;
  if (dupRows > 0) {
    const pct = ((dupRows / totalRows) * 100).toFixed(1);
    alerts.push({
      level: "warn",
      key: "duplicates",
      title: "Duplicate rows",
      detail: `${dupRows.toLocaleString()} duplicate row${dupRows !== 1 ? "s" : ""} found (${pct}% of dataset).`,
    });
  } else {
    alerts.push({ level: "ok", key: "no-duplicates", title: "No duplicate rows detected", detail: "" });
  }

  // ── Constant columns ─────────────────────────────────────────────────
  const constCols: string[] = di.constant_columns ?? [];
  if (constCols.length > 0) {
    alerts.push({
      level: "warn",
      key: "constant",
      title: "Constant columns",
      detail: `${constCols.map(c => `"${c}"`).join(", ")} contain${constCols.length === 1 ? "s" : ""} only one unique value and may not be useful for analysis.`,
    });
  }

  // ── High-cardinality columns ─────────────────────────────────────────
  const highCard: string[] = di.high_cardinality_columns ?? [];
  if (highCard.length > 0) {
    alerts.push({
      level: "warn",
      key: "cardinality",
      title: "High-cardinality columns",
      detail: `${highCard.map(c => `"${c}"`).join(", ")} ${highCard.length === 1 ? "has" : "have"} near-unique values — likely identifiers, not features.`,
    });
  }

  // ── Formula-like cells ───────────────────────────────────────────────
  const formulaCells: number = di.formula_like_cells ?? 0;
  if (formulaCells > 0) {
    alerts.push({
      level: "warn",
      key: "formula",
      title: "Formula-like cells",
      detail: `${formulaCells.toLocaleString()} cell${formulaCells !== 1 ? "s" : ""} start with =, +, - or @ and may inject formulas into spreadsheet tools.`,
    });
  }

  // ── All clear (no warnings at all) ───────────────────────────────────
  const warnCount = alerts.filter(a => a.level !== "ok").length;
  if (warnCount === 0) {
    alerts.push({ level: "ok", key: "all-clear", title: "No data quality issues detected", detail: "" });
  }

  const iconMap = { warn: "!", critical: "!!", ok: "✓" };
  const labelMap = { warn: "Warning", critical: "Critical", ok: "Passed" };

  return (
    <section className="dqa-card">
      <div className="dqa-header">
        <span className="overline">DATA QUALITY ALERTS</span>
        <h2>Things worth your attention</h2>
        {warnCount > 0 && (
          <p>{warnCount} issue{warnCount !== 1 ? "s" : ""} found — review before cleaning or modeling.</p>
        )}
      </div>
      <ul className="dqa-list">
        {alerts.map(({ level, key, title, detail }) => (
          <li key={key} className={`dqa-item dqa-item-${level}`}>
            <span className="dqa-icon" aria-label={labelMap[level]}>{iconMap[level]}</span>
            <span className="dqa-body">
              <b>{title}</b>
              {detail && <span>{detail}</span>}
            </span>
          </li>
        ))}
      </ul>
    </section>
  );
}

function QualityScoreCard({ report }: { report: Json }) {
  const afterRows    = Math.max(1, report.after?.rows    ?? 1);
  const afterCols    = Math.max(1, report.after?.columns ?? 1);
  const afterMissing = report.after?.missing_values ?? 0;
  const afterDups    = report.after?.duplicates      ?? 0;
  const trimmed      = report.changes?.values_trimmed           ?? 0;
  const formulaFixed = report.changes?.formula_cells_protected  ?? 0;
  const totalCells   = afterRows * afterCols;

  // Completeness: fraction of cells that have a value after cleaning
  const completeness = Math.round(100 * (1 - afterMissing / totalCells));

  // Duplicates: fraction of rows that are NOT duplicates
  const duplicates = Math.round(100 * (1 - afterDups / afterRows));

  // Validity: penalise formula-injected cells; reward clean rows
  const validityRaw = 100 - Math.min(50, Math.round(100 * formulaFixed / totalCells)) - Math.min(30, Math.round(100 * (report.before?.empty_rows ?? 0) / afterRows));
  const validity = Math.max(0, Math.min(100, validityRaw));

  // Consistency: penalise whitespace noise relative to total cells
  const consistencyRaw = 100 - Math.min(40, Math.round(100 * trimmed / totalCells));
  const consistency = Math.max(0, Math.min(100, consistencyRaw));

  const overall = Math.round((completeness + validity + duplicates + consistency) / 4);

  const dims: { label: string; score: number; tone: string }[] = [
    { label: "Completeness", score: completeness, tone: completeness >= 90 ? "good" : completeness >= 70 ? "warn" : "bad" },
    { label: "Validity",     score: validity,     tone: validity     >= 90 ? "good" : validity     >= 70 ? "warn" : "bad" },
    { label: "Duplicates",   score: duplicates,   tone: duplicates   >= 90 ? "good" : duplicates   >= 70 ? "warn" : "bad" },
    { label: "Consistency",  score: consistency,  tone: consistency  >= 90 ? "good" : consistency  >= 70 ? "warn" : "bad" },
  ];

  return (
    <section className="qs-card">
      <div className="qs-header">
        <div>
          <span className="overline">QUALITY SCORE</span>
          <h2>How clean is your data now?</h2>
        </div>
        <div className={`qs-badge qs-badge-${overall >= 90 ? "good" : overall >= 70 ? "warn" : "bad"}`}>
          <span>{overall}</span>
          <small>/ 100</small>
        </div>
      </div>

      <div className="qs-dims">
        {dims.map(({ label, score, tone }) => {
          return (
            <div className="qs-row" key={label}>
              <span className="qs-label">{label}</span>
              <div className="qs-bar-wrap" aria-label={`${score} out of 100`}>
                <div className="qs-bar">
                  <div className={`qs-fill qs-fill-${tone}`} style={{ width: `${score}%` }} />
                </div>
                <span className={`qs-score qs-score-${tone}`}>{score}</span>
              </div>
            </div>
          );
        })}
      </div>

      <div className="qs-overall">
        <span className={`qs-overall-num qs-overall-${overall >= 90 ? "good" : overall >= 70 ? "warn" : "bad"}`}>{overall}</span>
        <span className="qs-overall-denom">/ 100</span>
        <span className="qs-overall-label">overall quality</span>
      </div>
    </section>
  );
}

function Metric({ icon, label, value, detail, tone }: { icon: string; label: string; value: any; detail: string; tone: string }) {
  return <article className="metric-card"><div className={`metric-icon ${tone}`}><Icon name={icon} size={17}/></div><span className="metric-label">{label}</span><strong>{Number(value || 0).toLocaleString()}</strong><small>{detail}</small><span className="metric-spark">⌁</span></article>;
}

