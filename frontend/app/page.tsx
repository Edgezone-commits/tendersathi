import Link from "next/link";

const STAGES = [
  {
    href: "/companies",
    title: "1. Company profiles",
    body: "Register a company's sector, turnover, licence class and districts so tenders can be matched against it.",
  },
  {
    href: "/tenders",
    title: "2. Tenders & matches",
    body: "Browse ingested tenders and see which companies the Matcher agent scored them against.",
  },
  {
    href: "/pipeline/new",
    title: "3. Run the pipeline",
    body: "Start the Eligibility + Drafter agents for a tender/company pair, then approve or reject the draft.",
  },
];

export default function Home() {
  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-semibold">TenderSathi</h1>
        <p className="mt-2 max-w-2xl text-slate-600">
          Matches Nepali SMEs to government tenders on bolpatra.gov.np, checks eligibility
          against the bid document, and drafts the document checklist and cover letter --
          with a human approval step before anything is finalised.
        </p>
      </div>
      <div className="grid gap-4 sm:grid-cols-3">
        {STAGES.map((stage) => (
          <Link
            key={stage.href}
            href={stage.href}
            className="rounded-lg border border-slate-200 bg-white p-4 transition-colors hover:border-slate-400"
          >
            <h2 className="font-medium">{stage.title}</h2>
            <p className="mt-1 text-sm text-slate-600">{stage.body}</p>
          </Link>
        ))}
      </div>
    </div>
  );
}
