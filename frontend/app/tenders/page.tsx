"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { api, ApiError, type Tender } from "@/lib/api";
import { ErrorBanner } from "@/components/ui";

const STATUS_FILTERS = ["all", "new", "matched", "eligibility_checked"] as const;

export default function TendersPage() {
  const [tenders, setTenders] = useState<Tender[] | null>(null);
  const [status, setStatus] = useState<(typeof STATUS_FILTERS)[number]>("all");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setTenders(null);
    api
      .listTenders(status === "all" ? undefined : status)
      .then(setTenders)
      .catch((err) => setError(err instanceof ApiError ? err.message : "Failed to load tenders."));
  }, [status]);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold">Tenders</h1>
        <p className="text-sm text-slate-600">Tenders ingested by the Scout agent.</p>
      </div>

      {error && <ErrorBanner message={error} />}

      <div className="flex gap-2">
        {STATUS_FILTERS.map((option) => (
          <button
            key={option}
            onClick={() => setStatus(option)}
            className={`rounded px-3 py-1 text-sm ${
              status === option ? "bg-slate-900 text-white" : "bg-white text-slate-600 border border-slate-200"
            }`}
          >
            {option}
          </button>
        ))}
      </div>

      <div className="overflow-hidden rounded-lg border border-slate-200 bg-white">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-slate-200 bg-slate-50 text-slate-600">
            <tr>
              <th className="px-4 py-2">Title</th>
              <th className="px-4 py-2">Procuring entity</th>
              <th className="px-4 py-2">District</th>
              <th className="px-4 py-2">Deadline</th>
              <th className="px-4 py-2">Status</th>
            </tr>
          </thead>
          <tbody>
            {tenders === null && (
              <tr>
                <td className="px-4 py-3 text-slate-500" colSpan={5}>
                  Loading...
                </td>
              </tr>
            )}
            {tenders?.length === 0 && (
              <tr>
                <td className="px-4 py-3 text-slate-500" colSpan={5}>
                  No tenders yet.
                </td>
              </tr>
            )}
            {tenders?.map((tender) => (
              <tr key={tender.id} className="border-b border-slate-100 last:border-0">
                <td className="px-4 py-2">
                  <Link href={`/tenders/${tender.id}`} className="font-medium text-slate-900 hover:underline">
                    {tender.title ?? "(untitled)"}
                  </Link>
                </td>
                <td className="px-4 py-2">{tender.procuring_entity ?? "--"}</td>
                <td className="px-4 py-2">{tender.district ?? "--"}</td>
                <td className="px-4 py-2">
                  {tender.submission_deadline
                    ? new Date(tender.submission_deadline).toLocaleDateString()
                    : "--"}
                </td>
                <td className="px-4 py-2">{tender.status}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
