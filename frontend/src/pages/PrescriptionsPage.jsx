import { useEffect, useState } from 'react';
import { useForm } from 'react-hook-form';
import toast from 'react-hot-toast';
import { CheckCircle2, Pencil, Plus, Trash2, XCircle } from 'lucide-react';
import { customersApi, prescriptionsApi } from '../services/api';
import Modal from '../components/Modal';
import Pagination from '../components/Pagination';
import { ConfirmDialog, EmptyState, ErrorState, LoadingRows } from '../components/States';
import { apiErrorMessage, formatDate, statusColor } from '../utils/format';

const RX_PATTERN = /^RX-PUN-\d{4}-\d{6}$/;
const emptyForm = {
  customer: '', prescription_number: '', doctor_name: '',
  issue_date: '', expiry_date: '', status: 'Pending', notes: '',
};

export default function PrescriptionsPage() {
  const [items, setItems] = useState([]);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [customers, setCustomers] = useState([]);
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState(null);
  const [confirmDelete, setConfirmDelete] = useState(null);
  const [busy, setBusy] = useState(false);
  const { register, handleSubmit, reset, watch, formState: { errors } } = useForm({ defaultValues: emptyForm });

  const rxNumber = watch('prescription_number');
  const rxLooksValid = !rxNumber || RX_PATTERN.test(rxNumber);

  const load = async () => {
    setLoading(true); setError('');
    try {
      const params = { page, page_size: 20 };
      if (search) params.search = search;
      if (statusFilter) params.status = statusFilter;
      const { data } = await prescriptionsApi.list(params);
      setItems(data.results || data);
      setTotalPages(Math.ceil((data.count || 0) / 20) || 1);
    } catch (err) {
      setError(apiErrorMessage(err, 'Could not load prescriptions.'));
    } finally { setLoading(false); }
  };

  useEffect(() => { load(); }, [page, search, statusFilter]); // eslint-disable-line
  useEffect(() => {
    customersApi.list({ page_size: 200 }).then(({ data }) => setCustomers(data.results || [])).catch(() => {});
  }, []);

  const openCreate = () => { setEditing(null); reset(emptyForm); setModalOpen(true); };
  const openEdit = (rx) => { setEditing(rx); reset({ ...rx, customer: rx.customer }); setModalOpen(true); };

  const onSubmit = async (values) => {
    if (!RX_PATTERN.test(values.prescription_number)) {
      toast.error('Invalid prescription number. Expected RX-PUN-YYYY-NNNNNN (e.g. RX-PUN-2026-000123).');
      return;
    }
    setBusy(true);
    const payload = { ...values, customer: Number(values.customer) };
    try {
      if (editing) { await prescriptionsApi.update(editing.id, payload); toast.success('Prescription updated.'); }
      else { await prescriptionsApi.create(payload); toast.success('Prescription recorded (Pending verification).'); }
      setModalOpen(false); load();
    } catch (err) {
      toast.error(apiErrorMessage(err, 'Could not save prescription (number must be unique).'));
    } finally { setBusy(false); }
  };

  const act = async (rx, action) => {
    setBusy(true);
    try {
      if (action === 'verify') await prescriptionsApi.verify(rx.id);
      else await prescriptionsApi.reject(rx.id);
      toast.success(`Prescription ${action === 'verify' ? 'verified' : 'rejected'}.`);
      load();
    } catch (err) {
      toast.error(apiErrorMessage(err, 'Action failed.'));
    } finally { setBusy(false); }
  };

  const doDelete = async () => {
    setBusy(true);
    try {
      await prescriptionsApi.remove(confirmDelete.id);
      toast.success('Prescription deleted.'); setConfirmDelete(null); load();
    } catch (err) {
      toast.error(apiErrorMessage(err, 'Could not delete prescription.'));
    } finally { setBusy(false); }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Prescription Management</h1>
          <p className="text-sm text-slate-500">Numbers must match <code>RX-PUN-YYYY-NNNNNN</code> and be unique.</p>
        </div>
        <button className="btn-primary" onClick={openCreate}><Plus size={18} /> Add prescription</button>
      </div>

      <div className="card p-4 flex flex-wrap gap-3">
        <input className="input max-w-xs" placeholder="Search prescription number, doctor, customer…"
          value={search} onChange={(e) => { setSearch(e.target.value); setPage(1); }} />
        <select className="input max-w-[200px]" value={statusFilter} onChange={(e) => { setStatusFilter(e.target.value); setPage(1); }}>
          <option value="">All statuses</option>
          <option>Pending</option><option>Verified</option><option>Rejected</option>
        </select>
      </div>

      <div className="card overflow-x-auto">
        {loading ? <LoadingRows /> : error ? <ErrorState message={error} /> : items.length === 0 ? (
          <EmptyState message="No prescriptions found." />
        ) : (
          <>
            <table className="w-full min-w-[860px]">
              <thead className="border-b border-slate-200 bg-slate-50"><tr>
                <th className="th">Number</th><th className="th">Customer</th><th className="th">Doctor</th>
                <th className="th">Issue → Expiry</th><th className="th">Status</th><th className="th">Actions</th>
              </tr></thead>
              <tbody>
                {items.map((rx) => (
                  <tr key={rx.id} className="border-b border-slate-100 hover:bg-emerald-50/40">
                    <td className="td font-mono text-xs">{rx.prescription_number}</td>
                    <td className="td">{rx.customer_name}</td>
                    <td className="td">{rx.doctor_name}</td>
                    <td className="td">{formatDate(rx.issue_date)} → {formatDate(rx.expiry_date)}
                      {rx.is_expired && <span className="block text-xs text-red-600 font-medium">Expired</span>}</td>
                    <td className="td"><span className={`badge ${statusColor(rx.status)}`}>{rx.status}</span></td>
                    <td className="td">
                      <div className="flex flex-wrap gap-1">
                        <button className="btn-ghost !px-2 !py-1 text-emerald-700" disabled={busy} onClick={() => act(rx, 'verify')} title="Verify"><CheckCircle2 size={16} /> Verify</button>
                        <button className="btn-ghost !px-2 !py-1 text-red-600" disabled={busy} onClick={() => act(rx, 'reject')} title="Reject"><XCircle size={16} /> Reject</button>
                        <button className="btn-ghost !px-2 !py-1" onClick={() => openEdit(rx)}><Pencil size={16} /></button>
                        <button className="btn-ghost !px-2 !py-1 text-red-600" onClick={() => setConfirmDelete(rx)}><Trash2 size={16} /></button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            <Pagination page={page} totalPages={totalPages} onChange={setPage} />
          </>
        )}
      </div>

      {modalOpen && (
        <Modal title={editing ? 'Edit prescription' : 'Add prescription'} onClose={() => setModalOpen(false)}>
          <form onSubmit={handleSubmit(onSubmit)} className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div><label className="label">Customer *</label>
              <select className="input" {...register('customer', { required: 'Required' })}>
                <option value="">Select customer…</option>
                {customers.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
              </select>{errors.customer && <p className="text-red-600 text-xs mt-1">{errors.customer.message}</p>}</div>
            <div><label className="label">Prescription number *</label>
              <input className="input font-mono" placeholder="RX-PUN-2026-000123"
                {...register('prescription_number', { required: 'Required', pattern: RX_PATTERN })} />
              {!rxLooksValid && <p className="text-red-600 text-xs mt-1">Format must be RX-PUN-YYYY-NNNNNN</p>}
              {errors.prescription_number?.type === 'pattern' && <p className="text-red-600 text-xs mt-1">Invalid format</p>}</div>
            <div><label className="label">Doctor name *</label><input className="input" {...register('doctor_name', { required: 'Required' })} /></div>
            <div><label className="label">Verification status</label>
              <select className="input" {...register('status')}>
                <option>Pending</option><option>Verified</option><option>Rejected</option>
              </select></div>
            <div><label className="label">Issue date *</label><input type="date" className="input" {...register('issue_date', { required: 'Required' })} /></div>
            <div><label className="label">Expiry date *</label><input type="date" className="input" {...register('expiry_date', { required: 'Required' })} /></div>
            <div className="sm:col-span-2"><label className="label">Notes</label>
              <textarea className="input" rows={2} {...register('notes')} placeholder="Synthetic record — no real patient data" /></div>
            <div className="sm:col-span-2 flex justify-end gap-2">
              <button type="button" className="btn-ghost" onClick={() => setModalOpen(false)}>Cancel</button>
              <button className="btn-primary" disabled={busy}>{busy ? 'Saving…' : 'Save prescription'}</button>
            </div>
          </form>
        </Modal>
      )}

      {confirmDelete && (
        <ConfirmDialog title="Delete prescription"
          message={`Delete ${confirmDelete.prescription_number}? Orders referencing it will lose the link.`}
          onConfirm={doDelete} onCancel={() => setConfirmDelete(null)} busy={busy} />
      )}
    </div>
  );
}
