"use client";

import { useEffect, useState, type FormEvent } from "react";
import { api, ApiError, isDemoCompany, type Company } from "@/lib/api";
import { Button, DemoBadge, ErrorBanner, Field, Input, LoadingRow } from "@/components/ui";
import { useSlowLoading } from "@/lib/useSlowLoading";

const EMPTY_FORM = {
  name: "",
  sector: "",
  annual_turnover: "",
  licence_class: "",
  districts: "",
};

export default function CompaniesPage() {
  const [companies, setCompanies] = useState<Company[] | null>(null);
  const [form, setForm] = useState(EMPTY_FORM);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const slowLoading = useSlowLoading(companies === null);

  async function refresh() {
    try {
      setCompanies(await api.listCompanies());
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load companies.");
    }
  }

  useEffect(() => {
    refresh();
  }, []);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await api.createCompany({
        name: form.name,
        sector: form.sector || null,
        annual_turnover: form.annual_turnover ? Number(form.annual_turnover) : null,
        licence_class: form.licence_class || null,
        districts: form.districts
          .split(",")
          .map((d) => d.trim())
          .filter(Boolean),
      });
      setForm(EMPTY_FORM);
      await refresh();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to create company.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-xl font-semibold">Companies</h1>
        <p className="text-sm text-slate-600">
          Company profiles the Matcher agent scores tenders against.
        </p>
      </div>

      {error && <ErrorBanner message={error} />}

      <form onSubmit={handleSubmit} className="grid gap-4 rounded-lg border border-slate-200 bg-white p-4 sm:grid-cols-2">
        <Field label="Name">
          <Input
            required
            value={form.name}
            onChange={(e) => setForm({ ...form, name: e.target.value })}
          />
        </Field>
        <Field label="Sector">
          <Input
            value={form.sector}
            onChange={(e) => setForm({ ...form, sector: e.target.value })}
            placeholder="e.g. construction, IT services"
          />
        </Field>
        <Field label="Annual turnover (NPR)">
          <Input
            type="number"
            value={form.annual_turnover}
            onChange={(e) => setForm({ ...form, annual_turnover: e.target.value })}
          />
        </Field>
        <Field label="Licence class">
          <Input
            value={form.licence_class}
            onChange={(e) => setForm({ ...form, licence_class: e.target.value })}
            placeholder="e.g. Class A"
          />
        </Field>
        <Field label="Districts (comma-separated)">
          <Input
            value={form.districts}
            onChange={(e) => setForm({ ...form, districts: e.target.value })}
            placeholder="Kathmandu, Lalitpur"
          />
        </Field>
        <div className="flex items-end">
          <Button type="submit" disabled={submitting}>
            {submitting ? "Creating..." : "Create company"}
          </Button>
        </div>
      </form>

      <div className="overflow-hidden rounded-lg border border-slate-200 bg-white">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-slate-200 bg-slate-50 text-slate-600">
            <tr>
              <th className="px-4 py-2">Name</th>
              <th className="px-4 py-2">Sector</th>
              <th className="px-4 py-2">Turnover</th>
              <th className="px-4 py-2">Licence</th>
              <th className="px-4 py-2">Districts</th>
            </tr>
          </thead>
          <tbody>
            {companies === null && <LoadingRow colSpan={5} slow={slowLoading} />}
            {companies?.length === 0 && (
              <tr>
                <td className="px-4 py-3 text-slate-500" colSpan={5}>
                  No companies yet.
                </td>
              </tr>
            )}
            {companies?.map((company) => (
              <tr key={company.id} className="border-b border-slate-100 last:border-0">
                <td className="px-4 py-2 font-medium">
                  {company.name}
                  {isDemoCompany(company.name) && <DemoBadge />}
                </td>
                <td className="px-4 py-2">{company.sector ?? "--"}</td>
                <td className="px-4 py-2">
                  {company.annual_turnover?.toLocaleString() ?? "--"}
                </td>
                <td className="px-4 py-2">{company.licence_class ?? "--"}</td>
                <td className="px-4 py-2">{company.districts.join(", ") || "--"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
