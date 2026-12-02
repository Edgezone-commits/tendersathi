"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { api, ApiError, isDemoCompany, type Company, type Match, type Tender } from "@/lib/api";
import { DemoBadge, ErrorBanner } from "@/components/ui";

export default function TenderDetailPage() {
  const { id } = useParams<{ id: string }>();
  const [tender, setTender] = useState<Tender | null>(null);
  const [matches, setMatches] = useState<Match[] | null>(null);
  const [companies, setCompanies] = useState<Company[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([api.getTender(id), api.listTenderMatches(id), api.listCompanies()])
      .then(([tenderResult, matchesResult, companiesResult]) => {
        setTender(tenderResult);
        setMatches(matchesResult);
        setCompanies(companiesResult);
      })
      .catch((err) => setError(err instanceof ApiError ? err.message : "Failed to load tender."));
  }, [id]);

  const companyName = (companyId: string) =>
    companies.find((c) => c.id === companyId)?.name ?? companyId;

  if (error) return <ErrorBanner message={error} />;
  if (!tender) return <p className="text-slate-500">Loading...</p>;

  return (
    <div className="space-y-6">
      <div>
        <Link href="/tenders" className="text-sm text-slate-500 hover:underline">
          &larr; All tenders
        </Link>
        <h1 className="mt-1 text-xl font-semibold">{tender.title ?? "(untitled)"}</h1>
        <dl className="mt-3 grid grid-cols-2 gap-2 text-sm sm:grid-cols-3">
          <Detail label="Procuring entity" value={tender.procuring_entity} />
          <Detail label="Category" value={tender.category} />
          <Detail label="District" value={tender.district} />
          <Detail
            label="Estimated cost"
            value={tender.estimated_cost?.toLocaleString() ?? null}
          />
          <Detail
            label="Deadline"
            value={
              tender.submission_deadline
                ? new Date(tender.submission_deadline).toLocaleDateString()
                : null
            }
          />
          <Detail label="Status" value={tender.status} />
        </dl>
      </div>

      {tender.eligibility_requirements.length > 0 && (
        <div className="rounded-lg border border-slate-200 bg-white p-4">
          <h2 className="font-medium">Eligibility requirements</h2>
          <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-slate-700">
            {tender.eligibility_requirements.map((requirement, i) => (
              <li key={i}>{requirement}</li>
            ))}
          </ul>
        </div>
      )}

      <div>
        <h2 className="font-medium">Matches</h2>
        <div className="mt-2 overflow-hidden rounded-lg border border-slate-200 bg-white">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50 text-slate-600">
              <tr>
                <th className="px-4 py-2">Company</th>
                <th className="px-4 py-2">Score</th>
                <th className="px-4 py-2">Reasoning</th>
                <th className="px-4 py-2" />
              </tr>
            </thead>
            <tbody>
              {matches?.length === 0 && (
                <tr>
                  <td className="px-4 py-3 text-slate-500" colSpan={4}>
                    No matches scored for this tender yet.
                  </td>
                </tr>
              )}
              {matches?.map((match) => (
                <tr key={match.id} className="border-b border-slate-100 last:border-0">
                  <td className="px-4 py-2 font-medium">
                    {companyName(match.company_id)}
                    {isDemoCompany(companyName(match.company_id)) && <DemoBadge />}
                  </td>
                  <td className="px-4 py-2">{match.score.toFixed(2)}</td>
                  <td className="px-4 py-2 text-slate-600">{match.reasoning ?? "--"}</td>
                  <td className="px-4 py-2">
                    <Link
                      href={`/pipeline/new?tenderId=${tender.id}&companyId=${match.company_id}`}
                      className="text-slate-900 hover:underline"
                    >
                      Start pipeline run &rarr;
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

function Detail({ label, value }: { label: string; value: string | null | undefined }) {
  return (
    <div>
      <dt className="text-slate-500">{label}</dt>
      <dd className="font-medium">{value ?? "--"}</dd>
    </div>
  );
}
