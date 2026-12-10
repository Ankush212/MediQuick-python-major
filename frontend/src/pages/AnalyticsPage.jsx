import { useEffect, useState } from 'react';
import {
  Bar, BarChart, CartesianGrid, Cell, Legend, Pie, PieChart,
  ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts';
import toast from 'react-hot-toast';
import { Download, ShieldAlert, ShieldCheck } from 'lucide-react';
import { analyticsApi } from '../services/api';
import { ErrorState, LoadingRows } from '../components/States';
import { apiErrorMessage, formatDate, formatINR, statusColor } from '../utils/format';

const COLORS = ['#059669', '#0ea5e9', '#f59e0b', '#8b5cf6', '#ef4444', '#14b8a6', '#f97316', '#64748b', '#84cc16', '#ec4899'];

function downloadCsv(filename, rows) {
  const content = rows.map((r) => r.map((c) => `"${String(c ?? '').replaceAll('"', '""')}"`).join(',')).join('\n');
  const url = URL.createObjectURL(new Blob([content], { type: 'text/csv' }));
  const a = document.createElement('a');
  a.href = url; a.download = filename; a.click();
  URL.revokeObjectURL(url);
}

export default function AnalyticsPage() {
  const [sales, setSales] = useState(null);
  const [inventory, setInventory] = useState(null);
  const [expiry, setExpiry] = useState(null);
  const [compliance, setCompliance] = useState(null);
  const [holidays, setHolidays] = useState(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');
  const [windowDays, setWindowDays] = useState(2);

  const load = async () => {
    setLoading(true); setError('');
    try {
      const params = {};
      if (dateFrom) params.date_from = dateFrom;
      if (dateTo) params.date_to = dateTo;
      const [s, i, e, c, h] = await Promise.all([
        analyticsApi.sales(params),
        analyticsApi.inventory(),
        analyticsApi.expiry(),
        analyticsApi.compliance(),
        analyticsApi.holidays({ window_days: windowDays }),
      ]);
      setSales(s.data); setInventory(i.data); setExpiry(e.data);
      setCompliance(c.data); setHolidays(h.data);
    } catch (err) {
      setError(apiErrorMessage(err, 'Could not load analytics.'));
    } finally { setLoading(false); }
  };

  useEffect(() => { load(); }, []); // eslint-disable-line

  const exportSalesCsv = () => {
    downloadCsv('mediquick-sales.csv', [
      ['month', 'revenue_inr', 'orders'],
      ...(sales?.monthly_sales || []).map((m) => [m.month, m.revenue, m.orders]),
    ]);
    toast.success('Sales CSV exported.');
  };

  const exportComplianceCsv = () => {
    downloadCsv('mediquick-compliance-violations.csv', [
      ['order_id', 'order_date', 'customer_name', 'medicine_name', 'prescription_number', 'prescription_status', 'violation_reason'],
      ...(compliance?.violations || []).map((v) => [
        v.order_id, v.order_date, v.customer_name, v.medicine_name,
        v.prescription_number || '', v.prescription_status || '', v.violation_reason,
      ]),
    ]);
    toast.success('Compliance CSV exported.');
  };

  if (error) return <ErrorState message={error} />;
  if (loading || !sales) return <div className="card"><LoadingRows rows={10} /></div>;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Analytics</h1>
          <p className="text-sm text-slate-500">Sales, inventory, expiry, holiday impact and prescription compliance — all from live APIs.</p>
        </div>
        <div className="flex flex-wrap gap-2 items-center">
          <input type="date" className="input !w-auto" value={dateFrom} onChange={(e) => setDateFrom(e.target.value)} />
          <input type="date" className="input !w-auto" value={dateTo} onChange={(e) => setDateTo(e.target.value)} />
          <button className="btn-ghost" onClick={load}>Apply dates</button>
          <button className="btn-primary" onClick={exportSalesCsv}><Download size={16} /> Export sales CSV</button>
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <div className="card p-5"><p className="text-sm text-slate-500">Total revenue (filtered)</p><p className="text-2xl font-bold mt-1">{formatINR(sales.total_revenue)}</p></div>
        <div className="card p-5"><p className="text-sm text-slate-500">Orders (filtered)</p><p className="text-2xl font-bold mt-1">{sales.total_orders}</p></div>
        <div className="card p-5"><p className="text-sm text-slate-500">Stock value (selling)</p><p className="text-2xl font-bold mt-1">{formatINR(inventory.stock_value_at_selling_price)}</p></div>
        <div className="card p-5"><p className="text-sm text-slate-500">Stock value (purchase)</p><p className="text-2xl font-bold mt-1">{formatINR(inventory.stock_value_at_purchase_price)}</p></div>
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
        <div className="card p-5">
          <h2 className="font-semibold mb-3">Monthly revenue & orders</h2>
          <ResponsiveContainer width="100%" height={280}>
            <BarChart data={sales.monthly_sales}>
              <CartesianGrid strokeDasharray="3 3" /><XAxis dataKey="month" /><YAxis />
              <Tooltip formatter={(v, name) => (name === 'Revenue' ? formatINR(v) : v)} />
              <Legend />
              <Bar dataKey="revenue" fill="#059669" name="Revenue" radius={[6, 6, 0, 0]} />
              <Bar dataKey="orders" fill="#0ea5e9" name="Orders" radius={[6, 6, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
        <div className="card p-5">
          <h2 className="font-semibold mb-3">Revenue by category</h2>
          <ResponsiveContainer width="100%" height={280}>
            <PieChart>
              <Pie data={sales.revenue_by_category} dataKey="revenue" nameKey="category" outerRadius={95} label>
                {sales.revenue_by_category.map((r, i) => <Cell key={r.category} fill={COLORS[i % COLORS.length]} />)}
              </Pie>
              <Tooltip formatter={(v) => formatINR(v)} /><Legend />
            </PieChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
        <div className="card p-5 overflow-x-auto">
          <h2 className="font-semibold mb-3">Top-selling medicines</h2>
          <table className="w-full text-sm">
            <thead><tr className="border-b border-slate-200"><th className="th">#</th><th className="th">Medicine</th><th className="th">Units</th><th className="th">Revenue</th></tr></thead>
            <tbody>
              {sales.top_medicines.map((t, i) => (
                <tr key={t.name} className="border-b border-slate-100">
                  <td className="td">{i + 1}</td><td className="td font-medium">{t.name}</td>
                  <td className="td">{t.qty}</td><td className="td">{formatINR(t.revenue)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="card p-5">
          <h2 className="font-semibold mb-3">Expiry analysis</h2>
          <div className="flex flex-wrap gap-2 mb-4">
            <span className="badge bg-red-100 text-red-800">Expired batches: {expiry.buckets.expired}</span>
            <span className="badge bg-amber-100 text-amber-800">Within 30 days: {expiry.buckets.within30}</span>
            <span className="badge bg-yellow-100 text-yellow-800">31–60 days: {expiry.buckets.within60}</span>
            <span className="badge bg-slate-200 text-slate-700">Unknown/quarantined: {expiry.buckets.unknown_quarantined}</span>
          </div>
          <ul className="space-y-1 text-sm max-h-56 overflow-y-auto">
            {expiry.upcoming.map((b) => (
              <li key={b.id} className="flex justify-between border-b border-slate-100 pb-1">
                <span>{b.medicine} · {b.batch_number}</span>
                <span className="text-slate-500">{formatDate(b.expiry_date)} ({b.days_to_expiry}d)</span>
              </li>
            ))}
            {expiry.upcoming.length === 0 && <li className="text-slate-500">Nothing expiring in the next 60 days.</li>}
          </ul>
        </div>
      </div>

      <div className="card p-5 border-l-4 !border-l-emerald-600">
        <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
          <h2 className="font-semibold inline-flex items-center gap-2">
            {compliance.sold_without_valid_prescription > 0
              ? <ShieldAlert className="text-red-600" size={20} />
              : <ShieldCheck className="text-emerald-600" size={20} />}
            Prescription compliance — business question
          </h2>
          <button className="btn-ghost" onClick={exportComplianceCsv}><Download size={16} /> Export violations CSV</button>
        </div>
        <p className="text-sm text-slate-600 mb-4">
          “Which prescription-only medicines were sold without a valid prescription record?”
          Computed by the SQL view <code>prescription_compliance_violations</code> (cross-checked with Pandas —
          see <code>reports/compliance_crosscheck.txt</code>).
        </p>
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mb-4 text-center">
          <div className="bg-slate-50 rounded-lg p-3"><p className="text-xs text-slate-500">Rx-only items sold</p><p className="text-xl font-bold">{compliance.total_prescription_only_sold}</p></div>
          <div className="bg-emerald-50 rounded-lg p-3"><p className="text-xs text-slate-500">With valid prescription</p><p className="text-xl font-bold text-emerald-700">{compliance.sold_with_valid_prescription}</p></div>
          <div className="bg-red-50 rounded-lg p-3"><p className="text-xs text-slate-500">Without valid prescription</p><p className="text-xl font-bold text-red-700">{compliance.sold_without_valid_prescription}</p></div>
          <div className="bg-sky-50 rounded-lg p-3"><p className="text-xs text-slate-500">Compliance</p><p className="text-xl font-bold text-sky-700">{compliance.compliance_percentage}%</p></div>
        </div>
        <div className="flex flex-wrap gap-2 mb-3">
          {Object.entries(compliance.violations_by_reason || {}).map(([reason, count]) => (
            <span key={reason} className="badge bg-red-100 text-red-800">{reason}: {count}</span>
          ))}
        </div>
        <div className="overflow-x-auto max-h-80 overflow-y-auto">
          <table className="w-full text-sm min-w-[760px]">
            <thead><tr className="border-b border-slate-200 bg-slate-50">
              <th className="th">Order</th><th className="th">Date</th><th className="th">Customer</th>
              <th className="th">Medicine</th><th className="th">Prescription</th><th className="th">Reason</th>
            </tr></thead>
            <tbody>
              {compliance.violations.map((v, i) => (
                <tr key={`${v.order_id}-${i}`} className="border-b border-slate-100">
                  <td className="td">#{v.order_id}</td><td className="td">{formatDate(v.order_date)}</td>
                  <td className="td">{v.customer_name}</td><td className="td font-medium">{v.medicine_name}</td>
                  <td className="td font-mono text-xs">{v.prescription_number || '—'} <span className={`badge ${statusColor(v.prescription_status)}`}>{v.prescription_status || 'none'}</span></td>
                  <td className="td text-red-700">{v.violation_reason}</td>
                </tr>
              ))}
              {compliance.violations.length === 0 && (
                <tr><td className="td text-emerald-700" colSpan={6}>No violations detected in current data.</td></tr>
              )}
            </tbody>
          </table>
        </div>
        <p className="text-xs text-slate-400 mt-3">
          Historical violation rows are clearly labelled synthetic test scenarios in order notes;
          new orders through the API cannot create violations (backend validation blocks dispatch).
        </p>
      </div>

      <div className="card p-5">
        <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
          <h2 className="font-semibold">Holiday delivery analysis (observational)</h2>
          <label className="text-sm text-slate-600">Window ±
            <select className="input !w-auto inline-block ml-2" value={windowDays}
              onChange={(e) => setWindowDays(Number(e.target.value))}>
              {[0, 1, 2, 3, 5, 7].map((d) => <option key={d} value={d}>{d} day(s)</option>)}
            </select>
            <button className="btn-ghost ml-2" onClick={load}>Recalculate</button>
          </label>
        </div>
        <p className="text-sm text-slate-600 mb-4">{holidays.note} Holidays loaded: {holidays.holidays_count}.</p>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3 mb-4">
          {[['Ordered on a public holiday', holidays.on_holiday],
            [`Ordered within ±${holidays.window_days} day(s) of a holiday (not on it)`, holidays.near_holiday],
            ['Ordinary days', holidays.ordinary]].map(([label, stats]) => (
            <div key={label} className="bg-slate-50 rounded-xl p-4">
              <p className="text-sm font-medium text-slate-700 mb-2">{label}</p>
              <p className="text-sm">Delivered orders: <strong>{stats.count}</strong></p>
              <p className="text-sm">Avg delivery days: <strong>{stats.avg_delay_days ?? '—'}</strong></p>
              <p className="text-sm">Delayed (&gt;3 days): <strong>{stats.delayed_gt3}</strong></p>
            </div>
          ))}
        </div>
        <div className="flex flex-wrap gap-1.5 max-h-40 overflow-y-auto">
          {holidays.holidays.slice(0, 60).map((h) => (
            <span key={`${h.date}-${h.name}`} className="badge bg-emerald-50 text-emerald-800 border border-emerald-200">
              {formatDate(h.date)} · {h.name}
            </span>
          ))}
        </div>
      </div>

      <div className="card p-5">
        <h2 className="font-semibold mb-2">Inventory snapshot</h2>
        <p className="text-sm text-slate-600">
          Batches: <strong>{inventory.total_batches}</strong> · Units in stock: <strong>{inventory.total_units}</strong> ·
          Low-stock medicines: <strong>{inventory.low_stock_count}</strong> · Expired batches: <strong>{inventory.expired_batches}</strong>
        </p>
        <ul className="mt-3 space-y-1 text-sm max-h-48 overflow-y-auto">
          {inventory.low_stock_medicines.slice(0, 20).map((m) => (
            <li key={m.id} className="flex justify-between border-b border-slate-100 pb-1">
              <span>{m.name}</span><span className="text-red-600">stock {m.stock} / min {m.min_stock_level}</span>
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}
