/**
 * Typed client for the TenderSathi FastAPI backend (src/tendersathi/api).
 *
 * Kept as one module so every route this frontend calls has its shape
 * declared in exactly one place, mirroring src/tendersathi/api/schemas.py
 * field-for-field. `apiUrl()` reads NEXT_PUBLIC_API_URL at call time (not
 * module load time) so it works the same in the browser and in tests.
 */

export function apiUrl(): string {
  return process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
}

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${apiUrl()}${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...init?.headers },
  });
  if (!response.ok) {
    const body = await response.text();
    throw new ApiError(response.status, body || response.statusText);
  }
  return response.json() as Promise<T>;
}

export interface Company {
  id: string;
  name: string;
  sector: string | null;
  annual_turnover: number | null;
  licence_class: string | null;
  districts: string[];
}

/**
 * Demo companies (from `scripts/seed_demo.py`) are named with a "Demo "
 * prefix on purpose, so the frontend can flag them without a schema change.
 */
export function isDemoCompany(name: string): boolean {
  return name.startsWith("Demo ");
}

export interface CompanyCreate {
  name: string;
  sector?: string | null;
  annual_turnover?: number | null;
  licence_class?: string | null;
  districts?: string[];
}

export interface Tender {
  id: string;
  source: string;
  title: string | null;
  procuring_entity: string | null;
  category: string | null;
  district: string | null;
  estimated_cost: number | null;
  submission_deadline: string | null;
  status: string;
  eligibility_requirements: string[];
}

export interface Match {
  id: string;
  tender_id: string;
  company_id: string;
  score: number;
  reasoning: string | null;
}

export interface PipelineRun {
  thread_id: string;
  status: "pending_approval" | "completed";
  question?: string | null;
  document_checklist?: string[] | null;
  cover_letter?: string | null;
  approved?: boolean | null;
}

export const api = {
  listCompanies: () => request<Company[]>("/companies"),
  createCompany: (body: CompanyCreate) =>
    request<Company>("/companies", { method: "POST", body: JSON.stringify(body) }),

  listTenders: (status?: string) =>
    request<Tender[]>(status ? `/tenders?status=${encodeURIComponent(status)}` : "/tenders"),
  getTender: (tenderId: string) => request<Tender>(`/tenders/${tenderId}`),
  listTenderMatches: (tenderId: string) => request<Match[]>(`/tenders/${tenderId}/matches`),

  startPipelineRun: (tenderId: string, companyId: string) =>
    request<PipelineRun>("/pipeline/runs", {
      method: "POST",
      body: JSON.stringify({ tender_id: tenderId, company_id: companyId }),
    }),
  submitPipelineDecision: (threadId: string, approved: boolean) =>
    request<PipelineRun>(`/pipeline/runs/${threadId}/decision`, {
      method: "POST",
      body: JSON.stringify({ approved }),
    }),
};
