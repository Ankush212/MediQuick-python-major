import { useEffect, useMemo, useState } from 'react';
import toast from 'react-hot-toast';
import { Eye, Plus, Trash2 } from 'lucide-react';
import {
  customersApi, medicinesApi, ordersApi, prescriptionsApi,
} from '../services/api';
import Modal from '../components/Modal';
import Pagination from '../components/Pagination';
import { EmptyState, ErrorState, LoadingRows } from '../components/States';
import { apiErrorMessage, formatDate, formatINR, statusColor } from '../utils/format';

const STATUSES = ['Pending', 'Confirmed', 'Processing', 'Packed', 'Shipped', 'Delivered', 'Cancelled'];

export default function OrdersPage() {
  const [items, setItems] = useState([]);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');
  const [customerFilter, setCustomerFilter] = useState('');
  const [customers, setCustomers] = useState([]);
  const [medicines, setMedicines] = useState([]);
  const [prescriptions, setPrescriptions] = useState([]);
  const [createOpen, setCreateOpen] = useState(false);
  const [viewing, setViewing] = useState(null);
  const [busy, setBusy] = useState(false);

  // create-order form state
  const [formCustomer, setFormCustomer] = useState('');
  const [formPrescription, setFormPrescription] = useState('');
  const [lines, setLines] = useState([{ medicine_id: '', quantity: 1 }]);

  const load = async () => {
    setLoading(true); setError('');
    try {
      const params = { page, page_size: 20 };
      if (search) params.search = search;
      if (statusFilter) params.status = statusFilter;
      if (customerFilter) params.customer = customerFilter;
      if (dateFrom) params.date_from = dateFrom;
      if (dateTo) params.date_to = dateTo;
      const { data } = await ordersApi.list(params);
      setItems(data.results || data);
      setTotalPages(Math.ceil((data.count || 0) / 20) || 1);
    } catch (err) {
      setError(apiErrorMessage(err, 'Could not load orders.'));
    } finally { setLoading(false); }
  };

  useEffect(() => { load(); }, [page, search, statusFilter, customerFilter, dateFrom, dateTo]); // eslint-disable-line
  useEffect(() => {
    customersApi.list({ page_size: 200 }).then(({ data }) => setCustomers(data.results || [])).catch(() => {});
    medicinesApi.list({ page_size: 200, status: 'Active' }).then(({ data }) => setMedicines(data.results || [])).catch(() => {});
  }, []);

  useEffect(() => {
    if (!formCustomer) { setPrescriptions([]); return; }
    prescriptionsApi.list({ customer: formCustomer, status: 'Verified', page_size: 50 })
      .then(({ data }) => setPrescriptions(data.results || []))
      .catch(() => setPrescriptions([]));
  }, [formCustomer]);

  const selectedMedicines = useMemo(
    () => lines.map((l) => medicines.find((m) => String(m.id) === String(l.medicine_id))),
    [lines, medicines],
  );
  const needsPrescription = selectedMedicines.some((m) => m?.prescription_required);

  const estimatedTotal = lines.reduce((sum, line, i) => {
    const med = selectedMedicines[i];
    return sum + (med ? Number(med.unit_price) * Number(line.quantity || 0) : 0);
  }, 0);

  const submitOrder = async (e) => {
    e.preventDefault();
    if (!formCustomer) { toast.error('Select a customer.'); return; }
    if (lines.some((l) => !l.medicine_id || Number(l.quantity) < 1)) {
      toast.error('Every line needs a medicine and quantity ≥ 1.'); return;
    }
    setBusy(true);
    try {
      const { data } = await ordersApi.create({
        customer: Number(formCustomer),
        prescription: formPrescription ? Number(formPrescription) : null,
        items: lines.map((l) => ({ medicine_id: Number(l.medicine_id), quantity: Number(l.quantity) })),
      });
      toast.success(`Order ${data.order_number} created (FEFO batches allocated).`);
      setCreateOpen(false);
      setFormCustomer(''); setFormPrescription('');
      setLines([{ medicine_id: '', quantity: 1 }]);
      load();
    } catch (err) {
      toast.error(apiErrorMessage(err, 'Order rejected and rolled back — no stock was deducted.'));
    } finally { setBusy(false); }
  };

  const changeStatus = async (order, status) => {
    setBusy(true);
    try {
      const { data } = await ordersApi.setStatus(order.id, status);
      toast.success(`Order ${data.order_number} → ${status}${status === 'Cancelled' ? ' (stock restored)' : ''}.`);
      if (viewing && viewing.id === order.id) setViewing(data);
      load();
    } catch (err) {
      toast.error(apiErrorMessage(err, 'Status update failed.'));
    } finally { setBusy(false); }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Order Management</h1>
          <p className="text-sm text-slate-500">Transactional creation: FEFO batches, prescription checks, no overselling.</p>
        </div>
        <button className="btn-primary" onClick={() => setCreateOpen(true)}><Plus size={18} /> Create order</button>
      </div>

      <div className="card p-4 flex flex-wrap gap-3">
        <input className="input max-w-xs" placeholder="Search order #, customer…"
          value={search} onChange={(e) => { setSearch(e.target.value); setPage(1); }} />
        <select className="input max-w-[200px]" value={statusFilter} onChange={(e) => { setStatusFilter(e.target.value); setPage(1); }}>
          <option value="">All statuses</option>
          {STATUSES.map((s) => <option key={s}>{s}</option>)}
        </select>
        <select className="input max-w-[220px]" value={customerFilter} onChange={(e) => { setCustomerFilter(e.target.value); setPage(1); }}>
          <option value="">All customers</option>
          {customers.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
        </select>
        <label className="text-sm text-slate-600">From <input type="date" className="input !w-auto inline-block ml-1" value={dateFrom} onChange={(e) => setDateFrom(e.target.value)} /></label>
        <label className="text-sm text-slate-600">To <input type="date" className="input !w-auto inline-block ml-1" value={dateTo} onChange={(e) => setDateTo(e.target.value)} /></label>
      </div>

      <div className="card overflow-x-auto">
        {loading ? <LoadingRows /> : error ? <ErrorState message={error} /> : items.length === 0 ? (
          <EmptyState message="No orders match these filters." />
        ) : (
          <>
            <table className="w-full min-w-[820px]">
              <thead className="border-b border-slate-200 bg-slate-50"><tr>
                <th className="th">Order</th><th className="th">Customer</th><th className="th">Date</th>
                <th className="th">Items</th><th className="th">Total</th><th className="th">Status</th><th className="th">Action</th>
              </tr></thead>
              <tbody>
                {items.map((o) => (
                  <tr key={o.id} className="border-b border-slate-100 hover:bg-emerald-50/40">
                    <td className="td font-mono text-xs">{o.order_number}</td>
                    <td className="td">{o.customer_name}</td>
                    <td className="td">{formatDate(o.placed_at)}</td>
                    <td className="td">{o.items?.length || 0}</td>
                    <td className="td font-medium">{formatINR(o.total)}</td>
                    <td className="td"><span className={`badge ${statusColor(o.status)}`}>{o.status}</span></td>
                    <td className="td">
                      <button className="btn-ghost !px-2 !py-1" onClick={() => setViewing(o)}><Eye size={16} /> Details</button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            <Pagination page={page} totalPages={totalPages} onChange={setPage} />
          </>
        )}
      </div>

      {createOpen && (
        <Modal title="Create order (atomic — all-or-nothing)" onClose={() => setCreateOpen(false)} wide>
          <form onSubmit={submitOrder} className="space-y-4">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div><label className="label">Customer *</label>
                <select className="input" value={formCustomer} onChange={(e) => { setFormCustomer(e.target.value); setFormPrescription(''); }}>
                  <option value="">Select customer…</option>
                  {customers.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
                </select></div>
              <div><label className="label">Prescription (verified, belongs to customer)</label>
                <select className="input" value={formPrescription} onChange={(e) => setFormPrescription(e.target.value)} disabled={!formCustomer}>
                  <option value="">None</option>
                  {prescriptions.map((p) => (
                    <option key={p.id} value={p.id}>{p.prescription_number} — exp {formatDate(p.expiry_date)}</option>
                  ))}
                </select>
                {needsPrescription && !formPrescription && (
                  <p className="text-amber-700 text-xs mt-1">A prescription-only medicine is in this order — a verified prescription is required or the backend will reject it.</p>
                )}</div>
            </div>

            <div className="space-y-2">
              {lines.map((line, i) => (
                <div key={i} className="flex flex-wrap items-end gap-2">
                  <div className="flex-1 min-w-[220px]"><label className="label">Medicine</label>
                    <select className="input" value={line.medicine_id}
                      onChange={(e) => setLines(lines.map((l, j) => (j === i ? { ...l, medicine_id: e.target.value } : l)))}>
                      <option value="">Select medicine…</option>
                      {medicines.map((m) => (
                        <option key={m.id} value={m.id}>
                          {m.name} — {formatINR(m.unit_price)} (stock {m.current_stock}){m.prescription_required ? ' [Rx]' : ''}
                        </option>
                      ))}
                    </select></div>
                  <div className="w-24"><label className="label">Qty</label>
                    <input type="number" min="1" className="input" value={line.quantity}
                      onChange={(e) => setLines(lines.map((l, j) => (j === i ? { ...l, quantity: e.target.value } : l)))} /></div>
                  <button type="button" className="btn-ghost !px-2 text-red-600" disabled={lines.length === 1}
                    onClick={() => setLines(lines.filter((_, j) => j !== i))} aria-label="Remove line"><Trash2 size={16} /></button>
                </div>
              ))}
              <button type="button" className="btn-ghost" onClick={() => setLines([...lines, { medicine_id: '', quantity: 1 }])}>
                <Plus size={16} /> Add line
              </button>
            </div>

            <div className="flex items-center justify-between bg-emerald-50 rounded-lg px-4 py-3">
              <span className="text-sm text-emerald-900">Estimated total (backend calculates the authoritative total)</span>
              <span className="font-bold text-emerald-900">{formatINR(estimatedTotal)}</span>
            </div>
            <p className="text-xs text-slate-500">
              The backend validates the customer, prescription (regex, verified, unexpired, same customer),
              batch expiry and stock; allocates earliest-expiring batches first (FEFO); and rolls back
              everything if any line fails.
            </p>
            <div className="flex justify-end gap-2">
              <button type="button" className="btn-ghost" onClick={() => setCreateOpen(false)}>Cancel</button>
              <button className="btn-primary" disabled={busy}>{busy ? 'Creating…' : 'Create order'}</button>
            </div>
          </form>
        </Modal>
      )}

      {viewing && (
        <Modal title={`Order ${viewing.order_number}`} onClose={() => setViewing(null)} wide>
          <div className="flex flex-wrap items-center gap-3 mb-4 text-sm">
            <span>Customer: <strong>{viewing.customer_name}</strong></span>
            <span>Placed: {formatDate(viewing.placed_at)}</span>
            <span className={`badge ${statusColor(viewing.status)}`}>{viewing.status}</span>
            <span>Prescription: <strong>{viewing.prescription_number || '—'}</strong></span>
          </div>
          <table className="w-full text-sm mb-4">
            <thead><tr className="border-b border-slate-200">
              <th className="th">Medicine</th><th className="th">Batch (FEFO)</th><th className="th">Qty</th><th className="th">Unit</th><th className="th">Line total</th>
            </tr></thead>
            <tbody>
              {(viewing.items || []).map((it) => (
                <tr key={it.id} className="border-b border-slate-100">
                  <td className="td">{it.medicine_name}</td>
                  <td className="td font-mono text-xs">{it.batch_number || '—'}</td>
                  <td className="td">{it.quantity}</td>
                  <td className="td">{formatINR(it.unit_price)}</td>
                  <td className="td">{formatINR(it.total_price)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="font-semibold mb-4">Total: {formatINR(viewing.total)}</p>
          <div className="flex flex-wrap items-center gap-2">
            <label className="text-sm text-slate-600">Update status:</label>
            <select className="input !w-auto" id="order-status-select" defaultValue={viewing.status}>
              {STATUSES.map((s) => <option key={s}>{s}</option>)}
            </select>
            <button className="btn-primary" disabled={busy}
              onClick={() => changeStatus(viewing, document.getElementById('order-status-select').value)}>
              Apply
            </button>
            {viewing.status !== 'Cancelled' && viewing.status !== 'Delivered' && (
              <button className="btn-danger" disabled={busy} onClick={() => changeStatus(viewing, 'Cancelled')}>
                Cancel order (restore stock)
              </button>
            )}
          </div>
          {viewing.delivery && (
            <p className="text-sm text-slate-600 mt-4">
              Delivery: {viewing.delivery.courier} · Tracking {viewing.delivery.tracking_number} ·
              planned {formatDate(viewing.delivery.planned_delivery_date)} ·
              actual {formatDate(viewing.delivery.actual_delivery_date)}
            </p>
          )}
        </Modal>
      )}
    </div>
  );
}
