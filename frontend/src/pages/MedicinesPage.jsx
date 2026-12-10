import { useEffect, useState } from 'react';
import { useForm } from 'react-hook-form';
import { useSearchParams } from 'react-router-dom';
import toast from 'react-hot-toast';
import { Eye, Pencil, Plus, Trash2 } from 'lucide-react';
import { medicinesApi } from '../services/api';
import Modal from '../components/Modal';
import Pagination from '../components/Pagination';
import { ConfirmDialog, EmptyState, ErrorState, LoadingRows } from '../components/States';
import { apiErrorMessage, formatINR, statusColor } from '../utils/format';

const emptyForm = {
  name: '', generic_name: '', brand: '', category: '', description: '',
  manufacturer: '', prescription_required: false, unit_price: '',
  min_stock_level: 10, status: 'Active', sku: '',
};

export default function MedicinesPage() {
  const [params, setParams] = useSearchParams();
  const [items, setItems] = useState([]);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [categories, setCategories] = useState([]);
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState(null);
  const [viewing, setViewing] = useState(null);
  const [confirmDelete, setConfirmDelete] = useState(null);
  const [busy, setBusy] = useState(false);
  const {
    register, handleSubmit, reset,
    formState: { errors },
  } = useForm({ defaultValues: emptyForm });

  const search = params.get('search') || '';

  const load = async () => {
    setLoading(true); setError('');
    try {
      const requestParams = { page, page_size: 20 };
      if (search) requestParams.search = search;
      if (params.get('category')) requestParams.category = params.get('category');
      if (params.get('prescription_required')) requestParams.prescription_required = params.get('prescription_required');
      if (params.get('stock_status')) requestParams.stock_status = params.get('stock_status');
      const { data } = await medicinesApi.list(requestParams);
      setItems(data.results || data);
      setTotalPages(Math.ceil((data.count || (data.results || []).length) / 20) || 1);
    } catch (err) {
      setError(apiErrorMessage(err, 'Could not load medicines.'));
    } finally { setLoading(false); }
  };

  useEffect(() => { load(); }, [page, search, params.toString()]); // eslint-disable-line
  useEffect(() => {
    medicinesApi.categories().then(({ data }) => setCategories(data.results || data)).catch(() => {});
  }, []);

  const setFilter = (key, value) => {
    const next = new URLSearchParams(params);
    if (value) next.set(key, value); else next.delete(key);
    setParams(next); setPage(1);
  };

  const openCreate = () => { setEditing(null); reset(emptyForm); setModalOpen(true); };
  const openEdit = (med) => {
    setEditing(med);
    reset({ ...med, category: med.category, prescription_required: med.prescription_required });
    setModalOpen(true);
  };

  const onSubmit = async (values) => {
    setBusy(true);
    const payload = {
      ...values,
      category: Number(values.category),
      unit_price: Number(values.unit_price),
      min_stock_level: Number(values.min_stock_level),
      prescription_required: Boolean(values.prescription_required),
    };
    try {
      if (editing) {
        await medicinesApi.update(editing.id, payload);
        toast.success('Medicine updated.');
      } else {
        await medicinesApi.create(payload);
        toast.success('Medicine added.');
      }
      setModalOpen(false); load();
    } catch (err) {
      toast.error(apiErrorMessage(err, 'Could not save medicine.'));
    } finally { setBusy(false); }
  };

  const doDelete = async () => {
    setBusy(true);
    try {
      await medicinesApi.remove(confirmDelete.id);
      toast.success('Medicine deleted.');
      setConfirmDelete(null); load();
    } catch (err) {
      toast.error(apiErrorMessage(err, 'Could not delete medicine.'));
    } finally { setBusy(false); }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Medicine Management</h1>
          <p className="text-sm text-slate-500">Catalogue, pricing and stock thresholds.</p>
        </div>
        <button className="btn-primary" onClick={openCreate}><Plus size={18} /> Add medicine</button>
      </div>

      <div className="card p-4 flex flex-wrap gap-3">
        <input className="input max-w-xs" placeholder="Search name, generic, brand…"
          defaultValue={search} onChange={(e) => setFilter('search', e.target.value)} />
        <select className="input max-w-[220px]" value={params.get('category') || ''}
          onChange={(e) => setFilter('category', e.target.value)}>
          <option value="">All categories</option>
          {categories.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
        </select>
        <select className="input max-w-[220px]" value={params.get('prescription_required') || ''}
          onChange={(e) => setFilter('prescription_required', e.target.value)}>
          <option value="">Prescription: any</option>
          <option value="true">Prescription required</option>
          <option value="false">OTC</option>
        </select>
        <select className="input max-w-[220px]" value={params.get('stock_status') || ''}
          onChange={(e) => setFilter('stock_status', e.target.value)}>
          <option value="">Stock: any</option>
          <option value="in_stock">In stock</option>
          <option value="low">Low stock</option>
          <option value="out">Out of stock</option>
        </select>
      </div>

      <div className="card overflow-x-auto">
        {loading ? <LoadingRows /> : error ? <ErrorState message={error} /> : items.length === 0 ? (
          <EmptyState message="No medicines match these filters." />
        ) : (
          <>
            <table className="w-full min-w-[820px]">
              <thead className="border-b border-slate-200 bg-slate-50"><tr>
                <th className="th">Medicine</th><th className="th">Category</th>
                <th className="th">Rx required</th><th className="th">Unit price</th>
                <th className="th">Stock</th><th className="th">Status</th><th className="th">Actions</th>
              </tr></thead>
              <tbody>
                {items.map((m) => (
                  <tr key={m.id} className="border-b border-slate-100 hover:bg-emerald-50/40">
                    <td className="td"><span className="font-medium text-slate-900">{m.name}</span>
                      <span className="block text-xs text-slate-500">{m.generic_name} · {m.brand}</span></td>
                    <td className="td">{m.category_name}</td>
                    <td className="td">{m.prescription_required
                      ? <span className="badge bg-amber-100 text-amber-800">Rx</span>
                      : <span className="badge bg-slate-100 text-slate-700">OTC</span>}</td>
                    <td className="td">{formatINR(m.unit_price)}</td>
                    <td className="td">
                      <span className={m.is_low_stock ? 'text-red-600 font-semibold' : ''}>{m.current_stock}</span>
                      {m.is_low_stock && <span className="block text-xs text-red-500">min {m.min_stock_level}</span>}
                    </td>
                    <td className="td"><span className={`badge ${statusColor(m.status)}`}>{m.status}</span></td>
                    <td className="td">
                      <div className="flex gap-1">
                        <button className="btn-ghost !px-2 !py-1" onClick={() => setViewing(m)} title="View"><Eye size={16} /></button>
                        <button className="btn-ghost !px-2 !py-1" onClick={() => openEdit(m)} title="Edit"><Pencil size={16} /></button>
                        <button className="btn-ghost !px-2 !py-1 text-red-600" onClick={() => setConfirmDelete(m)} title="Delete"><Trash2 size={16} /></button>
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
        <Modal title={editing ? 'Edit medicine' : 'Add medicine'} onClose={() => setModalOpen(false)}>
          <form onSubmit={handleSubmit(onSubmit)} className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div className="sm:col-span-2"><label className="label">Name *</label>
              <input className="input" {...register('name', { required: 'Required' })} />
              {errors.name && <p className="text-red-600 text-xs mt-1">{errors.name.message}</p>}</div>
            <div><label className="label">Generic name</label><input className="input" {...register('generic_name')} /></div>
            <div><label className="label">Brand</label><input className="input" {...register('brand')} /></div>
            <div><label className="label">Category *</label>
              <select className="input" {...register('category', { required: 'Required' })}>
                <option value="">Select…</option>
                {categories.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
              </select>{errors.category && <p className="text-red-600 text-xs mt-1">{errors.category.message}</p>}</div>
            <div><label className="label">Manufacturer</label><input className="input" {...register('manufacturer')} /></div>
            <div><label className="label">Unit price (₹) *</label><input type="number" step="0.01" className="input" {...register('unit_price', { required: 'Required', min: 0.01 })} /></div>
            <div><label className="label">Minimum stock level</label><input type="number" className="input" {...register('min_stock_level')} /></div>
            <div><label className="label">SKU</label><input className="input" {...register('sku')} /></div>
            <div><label className="label">Status</label>
              <select className="input" {...register('status')}>
                <option>Active</option><option>Inactive</option><option>Discontinued</option>
              </select></div>
            <label className="flex items-center gap-2 sm:col-span-2 text-sm">
              <input type="checkbox" {...register('prescription_required')} /> Prescription required
            </label>
            <div className="sm:col-span-2"><label className="label">Description</label>
              <textarea className="input" rows={3} {...register('description')} /></div>
            <div className="sm:col-span-2 flex justify-end gap-2">
              <button type="button" className="btn-ghost" onClick={() => setModalOpen(false)}>Cancel</button>
              <button className="btn-primary" disabled={busy}>{busy ? 'Saving…' : 'Save medicine'}</button>
            </div>
          </form>
        </Modal>
      )}

      {viewing && (
        <Modal title="Medicine details" onClose={() => setViewing(null)}>
          <dl className="space-y-2 text-sm">
            <div className="flex justify-between"><dt className="text-slate-500">Name</dt><dd className="font-medium">{viewing.name}</dd></div>
            <div className="flex justify-between"><dt className="text-slate-500">Generic</dt><dd>{viewing.generic_name || '—'}</dd></div>
            <div className="flex justify-between"><dt className="text-slate-500">Brand</dt><dd>{viewing.brand || '—'}</dd></div>
            <div className="flex justify-between"><dt className="text-slate-500">Category</dt><dd>{viewing.category_name}</dd></div>
            <div className="flex justify-between"><dt className="text-slate-500">Manufacturer</dt><dd>{viewing.manufacturer || '—'}</dd></div>
            <div className="flex justify-between"><dt className="text-slate-500">Unit price</dt><dd>{formatINR(viewing.unit_price)}</dd></div>
            <div className="flex justify-between"><dt className="text-slate-500">Current stock</dt><dd>{viewing.current_stock} (min {viewing.min_stock_level})</dd></div>
            <div className="flex justify-between"><dt className="text-slate-500">Prescription</dt><dd>{viewing.prescription_required ? 'Required' : 'OTC'}</dd></div>
            <p className="text-slate-600 pt-2">{viewing.description || 'No description.'}</p>
          </dl>
        </Modal>
      )}

      {confirmDelete && (
        <ConfirmDialog title="Delete medicine"
          message={`Delete “${confirmDelete.name}”? This cannot be undone and may fail if batches/orders reference it.`}
          onConfirm={doDelete} onCancel={() => setConfirmDelete(null)} busy={busy} />
      )}
    </div>
  );
}
