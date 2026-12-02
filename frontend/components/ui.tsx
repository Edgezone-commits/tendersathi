import type { InputHTMLAttributes, LabelHTMLAttributes, ButtonHTMLAttributes } from "react";

export function Field({
  label,
  children,
}: {
  label: string;
  children: React.ReactNode;
} & LabelHTMLAttributes<HTMLLabelElement>) {
  return (
    <label className="block text-sm">
      <span className="mb-1 block font-medium text-slate-700">{label}</span>
      {children}
    </label>
  );
}

export function Input(props: InputHTMLAttributes<HTMLInputElement>) {
  return (
    <input
      {...props}
      className={`w-full rounded border border-slate-300 px-3 py-1.5 text-sm focus:border-slate-500 focus:outline-none ${props.className ?? ""}`}
    />
  );
}

export function Button(props: ButtonHTMLAttributes<HTMLButtonElement>) {
  return (
    <button
      {...props}
      className={`rounded bg-slate-900 px-4 py-1.5 text-sm font-medium text-white disabled:opacity-50 ${props.className ?? ""}`}
    />
  );
}

export function ErrorBanner({ message }: { message: string }) {
  return (
    <div className="rounded border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
      {message}
    </div>
  );
}

export function DemoBadge() {
  return (
    <span className="ml-2 rounded-full bg-amber-100 px-2 py-0.5 text-xs font-medium text-amber-800">
      Demo data
    </span>
  );
}

/** A table row showing either a cold-start message (once `slow` is true) or a plain "Loading...". */
export function LoadingRow({ colSpan, slow }: { colSpan: number; slow: boolean }) {
  return (
    <tr>
      <td className="px-4 py-3 text-slate-500" colSpan={colSpan}>
        {slow ? "Waking up the server, ~1 minute..." : "Loading..."}
      </td>
    </tr>
  );
}
