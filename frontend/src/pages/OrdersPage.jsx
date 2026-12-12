import { useEffect, useMemo, useState } from 'react';
import toast from 'react-hot-toast';
import { CheckCircle2, Eye, FilePlus2, Plus, Trash2, UserPlus } from 'lucide-react';
import {
  customersApi, medicinesApi, ordersApi, prescriptionsApi,
} from '../services/api';
import Modal from '../components/Modal';
import Pagination from '../components/Pagination';
import { EmptyState, ErrorState, LoadingRows } from '../components/States';
import { apiErrorMessage, formatDate, formatINR, statusColor } from '../utils/format';

const STATUSES = ['Pending', 'Confirmed', 'Processing', 'Packed', 'Shipped', 'Delivered', 'Cancelled'];
const EMPTY_CUSTOMER_FORM = { name: '', email: '', phone: '', address: '', city: 'Pune', postal_code: '' };
const RX_PATTERN = /^RX-PUN-\d{4}-\d{6}$/;

function isoDateOffset(days = 0) {
  const d = new Date();
  d.setDate(d.getDate() + days);
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  return `${y}-${m}-${day}`;
}

function generateRxNumber() {
  const year = new Date().getFullYear();
  const seq = String(Math.floor(100000 + Math.random() * 900000));
  return `RX-PUN-${year}-${seq}`;
}

function emptyRxForm() {
  return {
    prescription_number: generateRxNumber(),
    doctor_name: '',
    issue_date: isoDateOffset(0),
    expiry_date: isoDateOffset(180),
    status: 'Verified',
    notes: '',
  };
}

async function fetchAllPages(fetchPage, params) {
  const results = [];
  let page = 1;
  while (page <= 15) {
    const { data } = await fetchPage({ ...params, page, page_size: 200 });
    const batch = data.results || data || [];
    results.push(...batch);
    if (!data.next || batch.length === 0) break;
    page += 1;
  }
  return results;
}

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
  const [addingCustomer, setAddingCustomer] = useState(false);
  const [savingCustomer, setSavingCustomer] = useState(false);
  const [newCustomer, setNewCustomer] = useState(EMPTY_CUSTOMER_FORM);
  const [rxLoading, setRxLoading] = useState(false);
  const [addingRx, setAddingRx] = useState(false);
  const [savingRx, setSavingRx] = useState(false);
  const [newRx, setNewRx] = useState(emptyRxForm);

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
    fetchAllPages(customersApi.list, {}).then(setCustomers).catch(() => {});
    fetchAllPages(medicinesApi.list, { status: 'Active' }).then(setMedicines).catch(() => {});
  }, []);

  useEffect(() => {
    if (!formCustomer) {
      setPrescriptions([]);
      setAddingRx(false);
      return;
    }
    let active = true;
    setRxLoading(true);
    prescriptionsApi.list({ customer: formCustomer, page_size: 100 })
      .then(({ data }) => {
        if (!active) return;
        const list = data.results || [];
        setPrescriptions(list);
        const firstValid = list.find((p) => p.status === 'Verified' && !p.is_expired);
        setFormPrescription(firstValid ? String(firstValid.id) : '');
      })
      .catch(() => {
        if (!active) return;
        setPrescriptions([]);
      })
      .finally(() => {
        if (active) setRxLoading(false);
      });
    return () => { active = false; };
  }, [formCustomer]);

  const validPrescriptions = useMemo(
    () => prescriptions.filter((p) => p.status === 'Verified' && !p.is_expired),
    [prescriptions],
  );
  const otherPrescriptions = useMemo(
    () => prescriptions.filter((p) => p.status !== 'Verified' || p.is_expired),
    [prescriptions],
  );
  const pendingPrescriptions = useMemo(
    () => prescriptions.filter((p) => p.status === 'Pending' && !p.is_expired),
    [prescriptions],
  );

  const selectedMedicines = useMemo(
    () => lines.map((l) => medicines.find((m) => String(m.id) === String(l.medicine_id))),
    [lines, medicines],
  );
  const needsPrescription = selectedMedicines.some((m) => m?.prescription_required);

  const estimatedTotal = lines.reduce((sum, line, i) => {
    const med = selectedMedicines[i];
    return sum + (med ? Number(med.unit_price) * Number(line.quantity || 0) : 0);
  }, 0);

  const closeCreateModal = () => {
    setCreateOpen(false);
    setAddingCustomer(false);
    setNewCustomer(EMPTY_CUSTOMER_FORM);
    setAddingRx(false);
    setNewRx(emptyRxForm());
  };

  const updateNewCustomer = (field, value) => {
    setNewCustomer((prev) => ({ ...prev, [field]: value }));
  };

  const updateNewRx = (field, value) => {
    setNewRx((prev) => ({ ...prev, [field]: value }));
  };

  const createPrescription = async () => {
    if (!formCustomer) {
      toast.error('Select a customer first.');
      return;
    }
    const rxNum = newRx.prescription_number.trim().toUpperCase();
    if (!RX_PATTERN.test(rxNum)) {
      toast.error('Invalid prescription number. Expected RX-PUN-YYYY-NNNNNN (e.g. RX-PUN-2026-000123).');
      return;
    }
    if (!newRx.doctor_name.trim()) {
      toast.error('Doctor name is required.');
      return;
    }
    if (!newRx.issue_date || !newRx.expiry_date) {
      toast.error('Issue date and expiry date are required.');
      return;
    }
    if (newRx.expiry_date < newRx.issue_date) {
      toast.error('Expiry date cannot be earlier than issue date.');
      return;
    }
    setSavingRx(true);
    try {
      const { data } = await prescriptionsApi.create({
        ...newRx,
        customer: Number(formCustomer),
        prescription_number: rxNum,
        doctor_name: newRx.doctor_name.trim(),
      });
      setPrescriptions((prev) => [data, ...prev.filter((p) => p.id !== data.id)]);
      if (data.status === 'Verified' && !data.is_expired) {
        setFormPrescription(String(data.id));
        toast.success(`Prescription ${data.prescription_number} added and selected.`);
      } else {
        toast.success(`Prescription ${data.prescription_number} recorded (${data.status}).`);
      }
      setNewRx(emptyRxForm());
      setAddingRx(false);
    } catch (err) {
      toast.error(apiErrorMessage(err, 'Could not save prescription (number must be unique).'));
    } finally {
      setSavingRx(false);
    }
  };

  const verifyPendingPrescription = async (rx) => {
    setSavingRx(true);
    try {
      const { data } = await prescriptionsApi.verify(rx.id);
      setPrescriptions((prev) => prev.map((p) => (p.id === data.id ? data : p)));
      if (!data.is_expired) {
        setFormPrescription(String(data.id));
      }
      toast.success(`Prescription ${data.prescription_number} verified and selected.`);
    } catch (err) {
      toast.error(apiErrorMessage(err, 'Could not verify prescription.'));
    } finally {
      setSavingRx(false);
    }
  };

  const createCustomer = async () => {
    if (!newCustomer.name.trim() || !newCustomer.email.trim()) {
      toast.error('Customer name and email are required.');
      return;
    }
    setSavingCustomer(true);
    try {
      const { data } = await customersApi.create({
        ...newCustomer,
        name: newCustomer.name.trim(),
        email: newCustomer.email.trim(),
      });
      setCustomers((prev) =>
        [...prev.filter((c) => c.id !== data.id), data].sort((a, b) =>
          a.name.localeCompare(b.name),
        ),
      );
      setFormCustomer(String(data.id));
      setFormPrescription('');
      setNewCustomer(EMPTY_CUSTOMER_FORM);
      setAddingCustomer(false);
      toast.success(`Customer ${data.name} added and selected.`);
    } catch (err) {
      toast.error(apiErrorMessage(err, 'Could not add customer.'));
    } finally {
      setSavingCustomer(false);
    }
  };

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
      closeCreateModal();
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
        <Modal title="Create order (atomic — all-or-nothing)" onClose={closeCreateModal} wide>
          <form onSubmit={submitOrder} className="space-y-4">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <div className="flex items-center justify-between mb-1">
                  <label className="label !mb-0">Customer *</label>
                  <button
                    type="button"
                    className="inline-flex items-center gap-1 text-xs font-medium text-emerald-700 hover:text-emerald-800"
                    onClick={() => setAddingCustomer((v) => !v)}
                  >
                    <UserPlus size={14} /> {addingCustomer ? 'Close' : 'Add new customer'}
                  </button>
                </div>
                <select className="input" value={formCustomer} onChange={(e) => { setFormCustomer(e.target.value); setFormPrescription(''); }}>
                  <option value="">Select customer…</option>
                  {customers.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
                </select>
              </div>
              <div>
                <div className="flex items-center justify-between mb-1">
                  <label className="label !mb-0">Prescription (verified, belongs to customer)</label>
                  <button
                    type="button"
                    className="inline-flex items-center gap-1 text-xs font-medium text-emerald-700 hover:text-emerald-800 disabled:opacity-40"
                    disabled={!formCustomer}
                    onClick={() => {
                      if (!addingRx) setNewRx(emptyRxForm());
                      setAddingRx((v) => !v);
                    }}
                  >
                    <FilePlus2 size={14} /> {addingRx ? 'Close' : 'Add prescription'}
                  </button>
                </div>
                <select
                  className="input"
                  value={formPrescription}
                  onChange={(e) => setFormPrescription(e.target.value)}
                  disabled={!formCustomer || rxLoading}
                >
                  <option value="">
                    {!formCustomer
                      ? 'Select customer first…'
                      : rxLoading
                        ? 'Loading prescriptions…'
                        : validPrescriptions.length > 0
                          ? 'None (OTC medicines only)'
                          : 'None (no active verified prescription)'}
                  </option>
                  {validPrescriptions.length > 0 && (
                    <optgroup label="Verified & active">
                      {validPrescriptions.map((p) => (
                        <option key={p.id} value={p.id}>
                          {p.prescription_number} — {p.doctor_name} (exp {formatDate(p.expiry_date)})
                        </option>
                      ))}
                    </optgroup>
                  )}
                  {otherPrescriptions.length > 0 && (
                    <optgroup label="Pending / Expired / Rejected (verify or renew first)">
                      {otherPrescriptions.map((p) => (
                        <option key={p.id} value={p.id} disabled>
                          {p.prescription_number} — {p.is_expired ? 'Expired' : p.status} (exp {formatDate(p.expiry_date)})
                        </option>
                      ))}
                    </optgroup>
                  )}
                </select>
                {formCustomer && !rxLoading && pendingPrescriptions.length > 0 && (
                  <div className="mt-1.5 flex flex-wrap items-center gap-2 text-xs text-slate-600">
                    <span>
                      Pending on file: <strong className="font-mono">{pendingPrescriptions[0].prescription_number}</strong>
                    </span>
                    <button
                      type="button"
                      className="inline-flex items-center gap-1 font-medium text-emerald-700 hover:text-emerald-800 disabled:opacity-50"
                      disabled={savingRx}
                      onClick={() => verifyPendingPrescription(pendingPrescriptions[0])}
                    >
                      <CheckCircle2 size={13} /> Verify & select
                    </button>
                  </div>
                )}
                {formCustomer && !rxLoading && validPrescriptions.length === 0 && pendingPrescriptions.length === 0 && (
                  <p className="text-slate-500 text-xs mt-1">
                    No active verified prescription for this customer. Use <strong>Add prescription</strong> above if ordering [Rx] medicines.
                  </p>
                )}
                {needsPrescription && !formPrescription && (
                  <p className="text-amber-700 text-xs mt-1">A prescription-only medicine is in this order — a verified, unexpired prescription is required or the backend will reject it.</p>
                )}</div>
            </div>

            {addingCustomer && (
              <div
                className="rounded-xl border border-emerald-200 bg-emerald-50/50 p-4 space-y-3"
                onKeyDown={(e) => {
                  if (e.key === 'Enter' && e.target.tagName !== 'TEXTAREA') {
                    e.preventDefault();
                    createCustomer();
                  }
                }}
              >
                <div className="flex items-center justify-between">
                  <h4 className="text-sm font-semibold text-slate-900">New customer</h4>
                  <span className="text-xs text-slate-500">Saved immediately and selected for this order</span>
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <div>
                    <label className="label">Name *</label>
                    <input
                      className="input"
                      placeholder="Full name"
                      value={newCustomer.name}
                      onChange={(e) => updateNewCustomer('name', e.target.value)}
                    />
                  </div>
                  <div>
                    <label className="label">Email *</label>
                    <input
                      type="email"
                      className="input"
                      placeholder="customer@example.in"
                      value={newCustomer.email}
                      onChange={(e) => updateNewCustomer('email', e.target.value)}
                    />
                  </div>
                  <div>
                    <label className="label">Phone</label>
                    <input
                      className="input"
                      placeholder="Phone number"
                      value={newCustomer.phone}
                      onChange={(e) => updateNewCustomer('phone', e.target.value)}
                    />
                  </div>
                  <div className="grid grid-cols-2 gap-2">
                    <div>
                      <label className="label">City</label>
                      <input
                        className="input"
                        value={newCustomer.city}
                        onChange={(e) => updateNewCustomer('city', e.target.value)}
                      />
                    </div>
                    <div>
                      <label className="label">Postal code</label>
                      <input
                        className="input"
                        value={newCustomer.postal_code}
                        onChange={(e) => updateNewCustomer('postal_code', e.target.value)}
                      />
                    </div>
                  </div>
                  <div className="sm:col-span-2">
                    <label className="label">Address</label>
                    <textarea
                      className="input"
                      rows={2}
                      placeholder="Street / area"
                      value={newCustomer.address}
                      onChange={(e) => updateNewCustomer('address', e.target.value)}
                    />
                  </div>
                </div>
                <div className="flex justify-end gap-2">
                  <button
                    type="button"
                    className="btn-ghost"
                    disabled={savingCustomer}
                    onClick={() => { setAddingCustomer(false); setNewCustomer(EMPTY_CUSTOMER_FORM); }}
                  >
                    Cancel
                  </button>
                  <button
                    type="button"
                    className="btn-primary"
                    disabled={savingCustomer}
                    onClick={createCustomer}
                  >
                    {savingCustomer ? 'Saving…' : 'Save & select customer'}
                  </button>
                </div>
              </div>
            )}

            {addingRx && formCustomer && (
              <div
                className="rounded-xl border border-emerald-200 bg-emerald-50/50 p-4 space-y-3"
                onKeyDown={(e) => {
                  if (e.key === 'Enter' && e.target.tagName !== 'TEXTAREA') {
                    e.preventDefault();
                    createPrescription();
                  }
                }}
              >
                <div className="flex items-center justify-between">
                  <h4 className="text-sm font-semibold text-slate-900">New prescription</h4>
                  <span className="text-xs text-slate-500">Format: <code>RX-PUN-YYYY-NNNNNN</code></span>
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <div>
                    <div className="flex items-center justify-between mb-1">
                      <label className="label !mb-0">Prescription number *</label>
                      <button
                        type="button"
                        className="text-xs font-medium text-emerald-700 hover:text-emerald-800"
                        onClick={() => updateNewRx('prescription_number', generateRxNumber())}
                      >
                        Regenerate
                      </button>
                    </div>
                    <input
                      className="input font-mono"
                      placeholder="RX-PUN-2026-000123"
                      value={newRx.prescription_number}
                      onChange={(e) => updateNewRx('prescription_number', e.target.value)}
                    />
                  </div>
                  <div>
                    <label className="label">Doctor name *</label>
                    <input
                      className="input"
                      placeholder="Dr. Priya Sharma"
                      value={newRx.doctor_name}
                      onChange={(e) => updateNewRx('doctor_name', e.target.value)}
                    />
                  </div>
                  <div>
                    <label className="label">Issue date *</label>
                    <input
                      type="date"
                      className="input"
                      value={newRx.issue_date}
                      onChange={(e) => updateNewRx('issue_date', e.target.value)}
                    />
                  </div>
                  <div>
                    <label className="label">Expiry date *</label>
                    <input
                      type="date"
                      className="input"
                      value={newRx.expiry_date}
                      onChange={(e) => updateNewRx('expiry_date', e.target.value)}
                    />
                  </div>
                  <div>
                    <label className="label">Status</label>
                    <select
                      className="input"
                      value={newRx.status}
                      onChange={(e) => updateNewRx('status', e.target.value)}
                    >
                      <option value="Verified">Verified</option>
                      <option value="Pending">Pending</option>
                    </select>
                  </div>
                  <div>
                    <label className="label">Notes</label>
                    <input
                      className="input"
                      placeholder="Optional notes"
                      value={newRx.notes}
                      onChange={(e) => updateNewRx('notes', e.target.value)}
                    />
                  </div>
                </div>
                <div className="flex justify-end gap-2">
                  <button
                    type="button"
                    className="btn-ghost"
                    disabled={savingRx}
                    onClick={() => { setAddingRx(false); setNewRx(emptyRxForm()); }}
                  >
                    Cancel
                  </button>
                  <button
                    type="button"
                    className="btn-primary"
                    disabled={savingRx}
                    onClick={createPrescription}
                  >
                    {savingRx ? 'Saving…' : 'Save & select prescription'}
                  </button>
                </div>
              </div>
            )}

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
              <button type="button" className="btn-ghost" onClick={closeCreateModal}>Cancel</button>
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
