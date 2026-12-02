"use client";

import { Suspense, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { api, ApiError, type Company, type PipelineRun, type Tender } from "@/lib/api";
import { Button, ErrorBanner, Field, Input } from "@/components/ui";

export default function PipelineNewPage() {
  return (
    <Suspense fallback={<p className="text-slate-500">Loading...</p>}>
      <PipelineRunForm />
    </Suspense>
  );
}

function PipelineRunForm() {
  const searchParams = useSearchParams();
  const [tenders, setTenders] = useState<Tender[]>([]);
  const [companies, setCompanies] = useState<Company[]>([]);
  const [tenderId, setTenderId] = useState(searchParams.get("tenderId") ?? "");
  const [companyId, setCompanyId] = useState(searchParams.get("companyId") ?? "");
  const [run, setRun] = useState<PipelineRun | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    Promise.all([api.listTenders(), api.listCompanies()])
      .then(([tenderResults, companyResults]) => {
        setTenders(tenderResults);
        setCompanies(companyResults);
      })
      .catch((err) => setError(err instanceof ApiError ? err.message : "Failed to load options."));
  }, []);

  async function handleStart() {
    setError(null);
    setBusy(true);
    try {
      setRun(await api.startPipelineRun(tenderId, companyId));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to start pipeline run.");
    } finally {
      setBusy(false);
    }
  }

  async function handleDecision(approved: boolean) {
    if (!run) return;
    setError(null);
    setBusy(true);
    try {
      setRun(await api.submitPipelineDecision(run.thread_id, approved));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to submit decision.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold">Start a pipeline run</h1>
        <p className="text-sm text-slate-600">
          Runs the Eligibility and Drafter agents for a tender/company pair. The draft is
          paused for your approval before anything is finalised.
        </p>
      </div>

      {error && <ErrorBanner message={error} />}

      {!run && (
        <div className="grid gap-4 rounded-lg border border-slate-200 bg-white p-4 sm:grid-cols-2">
          <Field label="Tender">
            <Input
              list="tender-options"
              value={tenderId}
              onChange={(e) => setTenderId(e.target.value)}
              placeholder="Tender ID"
            />
            <datalist id="tender-options">
              {tenders.map((tender) => (
                <option key={tender.id} value={tender.id}>
                  {tender.title ?? tender.id}
                </option>
              ))}
            </datalist>
          </Field>
          <Field label="Company">
            <Input
              list="company-options"
              value={companyId}
              onChange={(e) => setCompanyId(e.target.value)}
              placeholder="Company ID"
            />
            <datalist id="company-options">
              {companies.map((company) => (
                <option key={company.id} value={company.id}>
                  {company.name}
                </option>
              ))}
            </datalist>
          </Field>
          <div className="flex items-end">
            <Button onClick={handleStart} disabled={busy || !tenderId || !companyId}>
              {busy ? "Starting..." : "Start run"}
            </Button>
          </div>
        </div>
      )}

      {run?.status === "pending_approval" && (
        <div className="space-y-4 rounded-lg border border-amber-200 bg-amber-50 p-4">
          <p className="font-medium text-amber-900">{run.question ?? "Awaiting approval"}</p>

          <div>
            <h2 className="text-sm font-medium text-slate-700">Document checklist</h2>
            <ul className="mt-1 list-disc space-y-1 pl-5 text-sm text-slate-700">
              {run.document_checklist?.map((item, i) => <li key={i}>{item}</li>)}
            </ul>
          </div>

          <div>
            <h2 className="text-sm font-medium text-slate-700">Cover letter draft</h2>
            <pre className="mt-1 whitespace-pre-wrap rounded border border-slate-200 bg-white p-3 text-sm">
              {run.cover_letter}
            </pre>
          </div>

          <div className="flex gap-2">
            <Button onClick={() => handleDecision(true)} disabled={busy}>
              Approve
            </Button>
            <Button
              onClick={() => handleDecision(false)}
              disabled={busy}
              className="bg-white text-slate-900 border border-slate-300"
            >
              Reject
            </Button>
          </div>
        </div>
      )}

      {run?.status === "completed" && (
        <div className="rounded-lg border border-slate-200 bg-white p-4">
          <p className="font-medium">
            Run finished -- draft {run.approved ? "approved" : "rejected"}.
          </p>
          <Button
            onClick={() => {
              setRun(null);
            }}
            className="mt-3 bg-white text-slate-900 border border-slate-300"
          >
            Start another run
          </Button>
        </div>
      )}
    </div>
  );
}
