import { useEffect, useState } from 'react';
import { useForm } from 'react-hook-form';
import { useSearchParams } from 'react-router-dom';
import toast from 'react-hot-toast';
import { Pencil, Plus, Trash2 } from 'lucide-react';
import { batchesApi, medicinesApi } from '../services/api';
import Modal from '../components/Modal';
import Pagination from '../components/Pagination';
import { ConfirmDialog, EmptyState, ErrorState, LoadingRows } from '../components/States';
import { apiErrorMessage, formatDate, formatINR } from '../utils/format';

const emptyForm = {
  medicine: '', supplier: '', batch_number: '', manufacturing_date: '',
  expiry_date: '', quantity: '', purchase_price: '', selling_price: '',
};

export default function BatchesPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [items, setItems] = useState([]);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [medicines, setMedicines] = useState([]);
  const [suppliers, setSuppliers] = useState([]);
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState(null);
  const [confirmDelete, setConfirmDelete] = useState(null);
  const [busy, setBusy] = useState(false);
  const { register, handleSubmit, reset, formState: { errors } } = useForm({ defaultValues: emptyForm });

  const alert = searchParams.get('alert') || '';

  const load = async () => {
    setLoading(true); setError('');
    try {
      const params = { page, page_size: 20 };
      if (alert) params.alert = alert;
      if (searchParams.get('search')) params.search = searchParams.get('search');
      const { data } = await batchesApi.list(params);
      setItems(data.results || data);
      setTotalPages(Math.ceil((data.count || 0) / 20) || 1);
    } catch (err) {
      setError(apiErrorMessage(err, 'Could not load batches.'));
    } finally { setLoading(false); }
  };

  useEffect(() => { load(); }, [page, alert, searchParams.toString()]); // eslint-disable-line
  useEffect(() => {
    medicinesApi.list({ page_size: 200 }).then(({ data }) => setMedicines(data.results || [])).catch(() => {});
    batchesApi.suppliers().then(({ data }) => setSuppliers(data.results || data)).catch(() => {});
  }, []);

  const openCreate = () => { setEditing(null); reset(emptyForm); setModalOpen(true); };
  const openEdit = (b) => { setEditing(b); reset({ ...b, supplier: b.supplier || '' }); setModalOpen(true); };

  const onSubmit = async (values) => {
    setBusy(true);
    const payload = {
      ...values,
      medicine: Number(values.medicine),
      supplier: values.supplier ? Number(values.supplier) : null,
      manufacturing_date: values.manufacturing_date || null,
      expiry_date: values.expiry_date || null,
      quantity: Number(values.quantity),
      purchase_price: Number(values.purchase_price || 0),
      selling_price: Number(values.selling_price),
    };
    try {
      if (editing) { await batchesApi.update(editing.id, payload); toast.success('Batch updated.'); }
      else { await batchesApi.create(payload); toast.success('Batch added.'); }
      setModalOpen(false); load();
    } catch (err) {
      toast.error(apiErrorMessage(err, 'Could not save batch.'));
    } finally { setBusy(false); }
  };

  const doDelete = async () => {
    setBusy(true);
    try {
      await batchesApi.remove(confirmDelete.id);
      toast.success('Batch deleted.'); setConfirmDelete(null); load();
    } catch (err) {
      toast.error(apiErrorMessage(err, 'Could not delete batch (it may be referenced by orders).'));
    } finally { setBusy(false); }
  };

  const alertBadge = (b) => {
    if (b.expiry_status === 'Expired') return <span className="badge bg-red-100 text-red-800">Expired — never dispatch</span>;
    if (b.expiry_status === 'Unknown (quarantined)') return <span className="badge bg-slate-200 text-slate-700">Unknown expiry (quarantined)</span>;
    if (b.days_to_expiry !== null && b.days_to_expiry <= 30) return <span className="badge bg-red-100 text-red-800">Expiring ≤30d</span>;
    if (b.days_to_expiry !== null && b.days_to_expiry <= 60) return <span className="badge bg-amber-100 text-amber-800">Expiring ≤60d</span>;
    if (b.quantity <= 10 && b.quantity > 0) return <span className="badge bg-amber-100 text-amber-800">Low stock</span>;
    return <span className="badge bg-emerald-100 text-emerald-800">OK</span>;
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Batch Management</h1>
          <p className="text-sm text-slate-500">Stock lots with FEFO allocation on orders. Expired batches are never dispatched.</p>
        </div>
        <button className="btn-primary" onClick={openCreate}><Plus size={18} /> Add batch</button>
      </div>

      <div className="flex flex-wrap gap-2">
        {[['', 'All batches'], ['expired', 'Expired'], ['expiring30', 'Expiring ≤30 days'], ['expiring60', 'Expiring in 31–60 days'], ['low_stock', 'Low stock']].map(([value, label]) => (
          <button key={label} onClick={() => { setSearchParams(value ? { alert: value } : {}); setPage(1); }}
            className={alert === value ? 'btn-primary' : 'btn-ghost'}>{label}</button>
        ))}
      </div>

      <div className="card overflow-x-auto">
        {loading ? <LoadingRows /> : error ? <ErrorState message={error} /> : items.length === 0 ? (
          <EmptyState message="No batches match this filter." />
        ) : (
          <>
            <table className="w-full min-w-[900px]">
              <thead className="border-b border-slate-200 bg-slate-50"><tr>
                <th className="th">Batch</th><th className="th">Medicine</th><th className="th">Supplier</th>
                <th className="th">Expiry</th><th className="th">Qty</th><th className="th">Prices</th>
                <th className="th">Alert</th><th className="th">Actions</th>
              </tr></thead>
              <tbody>
                {items.map((b) => (
                  <tr key={b.id} className="border-b border-slate-100 hover:bg-emerald-50/40">
                    <td className="td font-medium">{b.batch_number}</td>
                    <td className="td">{b.medicine_name}</td>
                    <td className="td">{b.supplier_name || '—'}</td>
                    <td className="td">{formatDate(b.expiry_date)}</td>
                    <td className="td">{b.quantity}</td>
                    <td className="td">Buy {formatINR(b.purchase_price)}<span className="block text-xs text-slate-500">Sell {formatINR(b.selling_price)}</span></td>
                    <td className="td">{alertBadge(b)}</td>
                    <td className="td"><div className="flex gap-1">
                      <button className="btn-ghost !px-2 !py-1" onClick={() => openEdit(b)}><Pencil size={16} /></button>
                      <button className="btn-ghost !px-2 !py-1 text-red-600" onClick={() => setConfirmDelete(b)}><Trash2 size={16} /></button>
                    </div></td>
                  </tr>
                ))}
              </tbody>
            </table>
            <Pagination page={page} totalPages={totalPages} onChange={setPage} />
          </>
        )}
      </div>

      {modalOpen && (
        <Modal title={editing ? 'Edit batch' : 'Add batch'} onClose={() => setModalOpen(false)}>
          <form onSubmit={handleSubmit(onSubmit)} className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div><label className="label">Medicine *</label>
              <select className="input" {...register('medicine', { required: 'Required' })}>
                <option value="">Select medicine…</option>
                {medicines.map((m) => <option key={m.id} value={m.id}>{m.name}</option>)}
              </select>{errors.medicine && <p className="text-red-600 text-xs mt-1">{errors.medicine.message}</p>}</div>
            <div><label className="label">Supplier</label>
              <select className="input" {...register('supplier')}>
                <option value="">None</option>
                {suppliers.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
              </select></div>
            <div><label className="label">Batch number *</label><input className="input" {...register('batch_number', { required: 'Required' })} /></div>
            <div><label className="label">Quantity *</label><input type="number" className="input" {...register('quantity', { required: 'Required', min: 0 })} /></div>
            <div><label className="label">Manufacturing date</label><input type="date" className="input" {...register('manufacturing_date')} /></div>
            <div><label className="label">Expiry date</label><input type="date" className="input" {...register('expiry_date')} />
              <p className="text-xs text-slate-400 mt-1">Leave blank only for quarantined stock — such batches are never sold.</p></div>
            <div><label className="label">Purchase price (₹)</label><input type="number" step="0.01" className="input" {...register('purchase_price')} /></div>
            <div><label className="label">Selling price (₹) *</label><input type="number" step="0.01" className="input" {...register('selling_price', { required: 'Required' })} /></div>
            <div className="sm:col-span-2 flex justify-end gap-2">
              <button type="button" className="btn-ghost" onClick={() => setModalOpen(false)}>Cancel</button>
              <button className="btn-primary" disabled={busy}>{busy ? 'Saving…' : 'Save batch'}</button>
            </div>
          </form>
        </Modal>
      )}

      {confirmDelete && (
        <ConfirmDialog title="Delete batch"
          message={`Delete batch ${confirmDelete.batch_number}? Orders already referencing it will keep their history.`}
          onConfirm={doDelete} onCancel={() => setConfirmDelete(null)} busy={busy} />
      )}
    </div>
  );
}
