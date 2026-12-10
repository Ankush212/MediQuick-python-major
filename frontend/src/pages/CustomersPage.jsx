import { useEffect, useState } from 'react';
import { useForm } from 'react-hook-form';
import toast from 'react-hot-toast';
import { Eye, Pencil, Plus, Trash2 } from 'lucide-react';
import { customersApi, ordersApi } from '../services/api';
import Modal from '../components/Modal';
import Pagination from '../components/Pagination';
import { ConfirmDialog, EmptyState, ErrorState, LoadingRows } from '../components/States';
import { apiErrorMessage, formatDate, formatINR, statusColor } from '../utils/format';

const emptyForm = { name: '', email: '', phone: '', address: '', city: 'Pune', postal_code: '' };

export default function CustomersPage() {
  const [items, setItems] = useState([]);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [search, setSearch] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState(null);
  const [viewing, setViewing] = useState(null);
  const [history, setHistory] = useState([]);
  const [confirmDelete, setConfirmDelete] = useState(null);
  const [busy, setBusy] = useState(false);
  const { register, handleSubmit, reset, formState: { errors } } = useForm({ defaultValues: emptyForm });

  const load = async () => {
    setLoading(true); setError('');
    try {
      const params = { page, page_size: 20 };
      if (search) params.search = search;
      const { data } = await customersApi.list(params);
      setItems(data.results || data);
      setTotalPages(Math.ceil((data.count || 0) / 20) || 1);
    } catch (err) {
      setError(apiErrorMessage(err, 'Could not load customers.'));
    } finally { setLoading(false); }
  };

  useEffect(() => { load(); }, [page, search]); // eslint-disable-line

  const openCreate = () => { setEditing(null); reset(emptyForm); setModalOpen(true); };
  const openEdit = (c) => { setEditing(c); reset(c); setModalOpen(true); };
  const openView = async (c) => {
    setViewing(c); setHistory([]);
    try {
      const { data } = await ordersApi.list({ customer: c.id, page_size: 20 });
      setHistory(data.results || data);
    } catch { setHistory([]); }
  };

  const onSubmit = async (values) => {
    setBusy(true);
    try {
      if (editing) { await customersApi.update(editing.id, values); toast.success('Customer updated.'); }
      else { await customersApi.create(values); toast.success('Customer added.'); }
      setModalOpen(false); load();
    } catch (err) {
      toast.error(apiErrorMessage(err, 'Could not save customer.'));
    } finally { setBusy(false); }
  };

  const doDelete = async () => {
    setBusy(true);
    try {
      await customersApi.remove(confirmDelete.id);
      toast.success('Customer deleted.'); setConfirmDelete(null); load();
    } catch (err) {
      toast.error(apiErrorMessage(err, 'Could not delete customer (existing orders protect it).'));
    } finally { setBusy(false); }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Customer Management</h1>
          <p className="text-sm text-slate-500">Synthetic Pune customers only.</p>
        </div>
        <button className="btn-primary" onClick={openCreate}><Plus size={18} /> Add customer</button>
      </div>

      <div className="card p-4">
        <input className="input max-w-sm" placeholder="Search name, email, phone, city…"
          value={search} onChange={(e) => { setSearch(e.target.value); setPage(1); }} />
      </div>

      <div className="card overflow-x-auto">
        {loading ? <LoadingRows /> : error ? <ErrorState message={error} /> : items.length === 0 ? (
          <EmptyState message="No customers found." />
        ) : (
          <>
            <table className="w-full min-w-[760px]">
              <thead className="border-b border-slate-200 bg-slate-50"><tr>
                <th className="th">Customer</th><th className="th">Contact</th><th className="th">City</th>
                <th className="th">Orders</th><th className="th">Since</th><th className="th">Actions</th>
              </tr></thead>
              <tbody>
                {items.map((c) => (
                  <tr key={c.id} className="border-b border-slate-100 hover:bg-emerald-50/40">
                    <td className="td font-medium text-slate-900">{c.name}</td>
                    <td className="td">{c.email}<span className="block text-xs text-slate-500">{c.phone}</span></td>
                    <td className="td">{c.city}</td>
                    <td className="td">{c.orders_count}</td>
                    <td className="td">{formatDate(c.created_at)}</td>
                    <td className="td"><div className="flex gap-1">
                      <button className="btn-ghost !px-2 !py-1" onClick={() => openView(c)} title="View + order history"><Eye size={16} /></button>
                      <button className="btn-ghost !px-2 !py-1" onClick={() => openEdit(c)}><Pencil size={16} /></button>
                      <button className="btn-ghost !px-2 !py-1 text-red-600" onClick={() => setConfirmDelete(c)}><Trash2 size={16} /></button>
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
        <Modal title={editing ? 'Edit customer' : 'Add customer'} onClose={() => setModalOpen(false)}>
          <form onSubmit={handleSubmit(onSubmit)} className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div className="sm:col-span-2"><label className="label">Name *</label>
              <input className="input" {...register('name', { required: 'Required' })} />
              {errors.name && <p className="text-red-600 text-xs mt-1">{errors.name.message}</p>}</div>
            <div><label className="label">Email *</label>
              <input type="email" className="input" {...register('email', { required: 'Required' })} /></div>
            <div><label className="label">Phone</label><input className="input" {...register('phone')} /></div>
            <div className="sm:col-span-2"><label className="label">Address</label>
              <textarea className="input" rows={2} {...register('address')} /></div>
            <div><label className="label">City</label><input className="input" {...register('city')} /></div>
            <div><label className="label">Postal code</label><input className="input" {...register('postal_code')} /></div>
            <div className="sm:col-span-2 flex justify-end gap-2">
              <button type="button" className="btn-ghost" onClick={() => setModalOpen(false)}>Cancel</button>
              <button className="btn-primary" disabled={busy}>{busy ? 'Saving…' : 'Save customer'}</button>
            </div>
          </form>
        </Modal>
      )}

      {viewing && (
        <Modal title="Customer details" onClose={() => setViewing(null)} wide>
          <dl className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-sm mb-5">
            <div><dt className="text-slate-500">Name</dt><dd className="font-medium">{viewing.name}</dd></div>
            <div><dt className="text-slate-500">Email</dt><dd>{viewing.email}</dd></div>
            <div><dt className="text-slate-500">Phone</dt><dd>{viewing.phone || '—'}</dd></div>
            <div><dt className="text-slate-500">City / Postal</dt><dd>{viewing.city} {viewing.postal_code}</dd></div>
            <div className="sm:col-span-2"><dt className="text-slate-500">Address</dt><dd>{viewing.address || '—'}</dd></div>
          </dl>
          <h4 className="font-semibold mb-2">Order history</h4>
          {history.length === 0 ? <p className="text-sm text-slate-500">No orders yet.</p> : (
            <table className="w-full text-sm">
              <thead><tr className="border-b border-slate-200"><th className="th">Order</th><th className="th">Date</th><th className="th">Status</th><th className="th">Total</th></tr></thead>
              <tbody>{history.map((o) => (
                <tr key={o.id} className="border-b border-slate-100">
                  <td className="td">{o.order_number}</td><td className="td">{formatDate(o.placed_at)}</td>
                  <td className="td"><span className={`badge ${statusColor(o.status)}`}>{o.status}</span></td>
                  <td className="td">{formatINR(o.total)}</td>
                </tr>))}</tbody>
            </table>
          )}
        </Modal>
      )}

      {confirmDelete && (
        <ConfirmDialog title="Delete customer"
          message={`Delete ${confirmDelete.name}? Customers with orders are protected by referential integrity.`}
          onConfirm={doDelete} onCancel={() => setConfirmDelete(null)} busy={busy} />
      )}
    </div>
  );
}
