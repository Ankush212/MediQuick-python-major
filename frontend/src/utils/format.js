export function formatINR(value) {
  const n = Number(value || 0);
  return `₹${n.toLocaleString('en-IN', { maximumFractionDigits: 2, minimumFractionDigits: 2 })}`;
}

export function formatDate(value) {
  if (!value) return '—';
  const d = new Date(value);
  return Number.isNaN(d.getTime()) ? String(value) : d.toLocaleDateString('en-IN');
}

export function statusColor(status) {
  const map = {
    Pending: 'bg-amber-100 text-amber-800',
    Confirmed: 'bg-sky-100 text-sky-800',
    Processing: 'bg-indigo-100 text-indigo-800',
    Packed: 'bg-violet-100 text-violet-800',
    Shipped: 'bg-blue-100 text-blue-800',
    Delivered: 'bg-emerald-100 text-emerald-800',
    Cancelled: 'bg-red-100 text-red-800',
    Verified: 'bg-emerald-100 text-emerald-800',
    Rejected: 'bg-red-100 text-red-800',
    Active: 'bg-emerald-100 text-emerald-800',
    Inactive: 'bg-slate-200 text-slate-700',
    Expired: 'bg-red-100 text-red-800',
  };
  return map[status] || 'bg-slate-100 text-slate-700';
}

export function apiErrorMessage(error, fallback = 'Something went wrong.') {
  const data = error?.response?.data;
  if (!data) return fallback;
  if (typeof data === 'string') return data;
  return data.detail || Object.values(data).flat().join(' ') || fallback;
}
