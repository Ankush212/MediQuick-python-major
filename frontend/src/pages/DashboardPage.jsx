import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Legend,
  Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts';
import {
  AlertTriangle, Boxes, CalendarClock, ClipboardList, IndianRupee,
  Pill, ShieldCheck, TrendingDown, Users,
} from 'lucide-react';
import { analyticsApi } from '../services/api';
import { ErrorState, LoadingRows } from '../components/States';
import { apiErrorMessage, formatDate, formatINR, statusColor } from '../utils/format';

const PIE_COLORS = ['#059669', '#0ea5e9', '#f59e0b', '#8b5cf6', '#ef4444', '#14b8a6', '#f97316', '#64748b'];

function StatCard({ title, value, icon: Icon, accent }) {
  return (
    <div className="card p-5 flex items-start justify-between">
      <div>
        <p className="text-sm text-slate-500">{title}</p>
        <p className="text-2xl font-bold text-slate-900 mt-1">{value}</p>
      </div>
      <span className={`rounded-xl p-3 ${accent || 'bg-emerald-50 text-emerald-700'}`}><Icon size={22} /></span>
    </div>
  );
}

export default function DashboardPage() {
  const [data, setData] = useState(null);
  const [error, setError] = useState('');

  useEffect(() => {
    analyticsApi.dashboard()
      .then(({ data: d }) => setData(d))
      .catch((err) => setError(apiErrorMessage(err, 'Could not load dashboard.')));
  }, []);

  if (error) return <ErrorState message={error} />;
  if (!data) return <div className="card"><LoadingRows rows={8} /></div>;

  const statusData = Object.entries(data.orders_by_status || {}).map(([name, value]) => ({ name, value }));
  const stockData = [
    { name: 'In stock', value: data.stock_availability?.in_stock || 0 },
    { name: 'Out of stock', value: data.stock_availability?.out_of_stock || 0 },
  ];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Dashboard</h1>
        <p className="text-sm text-slate-500">Live pharmacy operations — every figure comes from the MediQuick API.</p>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <StatCard title="Total medicines" value={data.total_medicines} icon={Pill} />
        <StatCard title="Total batches" value={data.total_batches} icon={Boxes} />
        <StatCard title="Total customers" value={data.total_customers} icon={Users} />
        <StatCard title="Total orders" value={data.total_orders} icon={ClipboardList} />
        <StatCard title="Monthly revenue" value={formatINR(data.monthly_revenue)} icon={IndianRupee} accent="bg-amber-50 text-amber-700" />
        <StatCard title="Pending orders" value={data.pending_orders} icon={CalendarClock} accent="bg-sky-50 text-sky-700" />
        <StatCard title="Low-stock medicines" value={data.low_stock_medicines} icon={TrendingDown} accent="bg-orange-50 text-orange-700" />
        <StatCard title="Expired batches" value={data.expired_batches} icon={AlertTriangle} accent="bg-red-50 text-red-700" />
      </div>

      <div className="card px-5 py-4 flex flex-wrap items-center gap-4">
        <span className="inline-flex items-center gap-2 text-emerald-800 font-medium"><ShieldCheck className="text-emerald-600" size={20} /> Prescription verification</span>
        {Object.entries(data.prescription_stats || {}).map(([k, v]) => (
          <span key={k} className={`badge ${statusColor(k)}`}>{k}: {v}</span>
        ))}
        <span className="inline-flex items-center gap-2 text-amber-800 font-medium ml-auto">
          <AlertTriangle size={18} className="text-amber-600" />
          Expiring within 30 days (batches): {data.expiring_medicines}
        </span>
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
        <div className="card p-5">
          <h2 className="font-semibold mb-3">Monthly sales revenue</h2>
          <ResponsiveContainer width="100%" height={260}>
            <AreaChart data={data.monthly_sales}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="month" />
              <YAxis />
              <Tooltip formatter={(v) => formatINR(v)} />
              <Area type="monotone" dataKey="revenue" stroke="#059669" fill="#a7f3d0" name="Revenue (₹)" />
            </AreaChart>
          </ResponsiveContainer>
        </div>
        <div className="card p-5">
          <h2 className="font-semibold mb-3">Monthly order trends</h2>
          <ResponsiveContainer width="100%" height={260}>
            <BarChart data={data.monthly_sales}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="month" />
              <YAxis />
              <Tooltip />
              <Legend />
              <Bar dataKey="orders" fill="#10b981" name="Orders" radius={[6, 6, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
        <div className="card p-5">
          <h2 className="font-semibold mb-3">Orders by status</h2>
          <ResponsiveContainer width="100%" height={260}>
            <PieChart>
              <Pie data={statusData} dataKey="value" nameKey="name" outerRadius={90} label>
                {statusData.map((entry, i) => <Cell key={entry.name} fill={PIE_COLORS[i % PIE_COLORS.length]} />)}
              </Pie>
              <Tooltip />
              <Legend />
            </PieChart>
          </ResponsiveContainer>
        </div>
        <div className="card p-5">
          <h2 className="font-semibold mb-3">Medicine category distribution</h2>
          <ResponsiveContainer width="100%" height={260}>
            <BarChart data={data.category_distribution} layout="vertical">
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis type="number" />
              <YAxis type="category" dataKey="category__name" width={120} />
              <Tooltip />
              <Bar dataKey="count" fill="#0ea5e9" name="Medicines" radius={[0, 6, 6, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-3 gap-4">
        <div className="card p-5">
          <h2 className="font-semibold mb-3">Stock availability</h2>
          <ResponsiveContainer width="100%" height={200}>
            <PieChart>
              <Pie data={stockData} dataKey="value" nameKey="name" outerRadius={75} label>
                {stockData.map((entry, i) => <Cell key={entry.name} fill={i === 0 ? '#059669' : '#f87171'} />)}
              </Pie>
              <Tooltip /><Legend />
            </PieChart>
          </ResponsiveContainer>
        </div>

        <div className="card p-5">
          <div className="flex justify-between items-center mb-3">
            <h2 className="font-semibold">Recent orders</h2>
            <Link className="text-emerald-700 text-sm font-medium" to="/orders">View all</Link>
          </div>
          <ul className="space-y-2">
            {data.recent_orders.map((o) => (
              <li key={o.id} className="flex items-center justify-between gap-2 text-sm border-b border-slate-100 pb-2">
                <span><span className="font-medium">{o.order_number}</span><span className="text-slate-500"> · {o.customer}</span></span>
                <span className={`badge ${statusColor(o.status)}`}>{o.status}</span>
              </li>
            ))}
          </ul>
        </div>

        <div className="card p-5">
          <div className="flex justify-between items-center mb-3">
            <h2 className="font-semibold">Recent expiry alerts</h2>
            <Link className="text-emerald-700 text-sm font-medium" to="/batches">Batches</Link>
          </div>
          <ul className="space-y-2">
            {data.recent_expiry_alerts.map((b) => (
              <li key={b.id} className="text-sm border-b border-slate-100 pb-2">
                <span className="font-medium">{b.medicine}</span>
                <span className="text-slate-500"> · {b.batch_number} · expires {formatDate(b.expiry_date)}</span>
                <span className="block"><span className={`badge ${b.expiry_status === 'Expired' ? 'bg-red-100 text-red-800' : 'bg-amber-100 text-amber-800'}`}>{b.expiry_status}</span></span>
              </li>
            ))}
            {data.recent_expiry_alerts.length === 0 && <li className="text-sm text-slate-500">No upcoming expiries.</li>}
          </ul>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div className="card p-5">
          <h2 className="font-semibold mb-3">Recently added customers</h2>
          <ul className="space-y-2 text-sm">
            {data.recent_customers.map((c) => (
              <li key={c.id} className="flex justify-between border-b border-slate-100 pb-2">
                <span className="font-medium">{c.name}</span><span className="text-slate-500">{c.city} · {formatDate(c.created_at)}</span>
              </li>
            ))}
          </ul>
        </div>
        <div className="card p-5">
          <h2 className="font-semibold mb-3">Recently added medicines</h2>
          <ul className="space-y-2 text-sm">
            {data.recent_medicines.map((m) => (
              <li key={m.id} className="flex justify-between border-b border-slate-100 pb-2">
                <span className="font-medium">{m.name}</span><span className="badge bg-emerald-50 text-emerald-700">{m.category}</span>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </div>
  );
}
