import React, { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { Plus, Receipt, SlidersHorizontal, Layers, History, Search } from 'lucide-react';
import { apiFetch } from '../api';
import { useAuth } from '../AuthContext';
import { StatusBadge } from '../components/Badges';
import { MedicineCatalogItem, MedicineInventoryItem } from '../types';

export const InventoryPage: React.FC = () => {
  const { user, refreshUnreadCount } = useAuth();
  const [searchParams] = useSearchParams();
  const [items, setItems] = useState<MedicineInventoryItem[]>([]);
  const [catalog, setCatalog] = useState<MedicineCatalogItem[]>([]);
  const [transactions, setTransactions] = useState<any[]>([]);
  const [search, setSearch] = useState(searchParams.get('search') || '');
  const [statusFilter, setStatusFilter] = useState('ALL');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const [expandedMed, setExpandedMed] = useState<number | null>(null);
  const [activeModal, setActiveModal] = useState<null | 'sale' | 'consumption' | 'batch' | 'medicine' | 'safety' | 'history'>(null);

  // Forms
  const [saleForm, setSaleForm] = useState({ medicine_id: '', batch_id: '', quantity: '5', unit_price: '', notes: '' });
  const [batchForm, setBatchForm] = useState({
    medicine_id: '',
    batch_number: '',
    initial_quantity: '50',
    expiry_date: '',
    unit_cost: '120',
  });
  const [medForm, setMedForm] = useState({
    name: '',
    generic_name: '',
    category: 'Antibiotics',
    strength: '',
    dosage_form: 'Injection Vial',
    unit: 'Vials',
    standard_lead_time_days: '5',
    minimum_safety_stock: '60',
  });
  const [safetyForm, setSafetyForm] = useState({ medicine_id: '', minimum_safety_stock: '', lead_time_days: '5' });

  const loadData = async () => {
    setLoading(true);
    try {
      const qs = new URLSearchParams();
      if (search) qs.set('search', search);
      if (statusFilter !== 'ALL') qs.set('status', statusFilter);
      const [invRes, catRes, txRes] = await Promise.all([
        apiFetch<{ items: MedicineInventoryItem[] }>(`/api/inventory?${qs.toString()}`),
        apiFetch<{ medicines: MedicineCatalogItem[] }>('/api/inventory/medicines'),
        apiFetch<{ transactions: any[] }>('/api/inventory/transactions?limit=40'),
      ]);
      setItems(invRes.items);
      setCatalog(catRes.medicines);
      setTransactions(txRes.transactions);
      if (invRes.items.length > 0 && !saleForm.medicine_id) {
        setSaleForm((f) => ({ ...f, medicine_id: String(invRes.items[0].medicine_id) }));
      }
      if (catRes.medicines.length > 0 && !batchForm.medicine_id) {
        setBatchForm((f) => ({ ...f, medicine_id: String(catRes.medicines[0].id) }));
      }
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, [statusFilter]);

  const selectedMedForSale = items.find((i) => String(i.medicine_id) === saleForm.medicine_id);

  const handleRecordSaleOrConsumption = async (e: React.FormEvent, type: 'sales' | 'consumption') => {
    e.preventDefault();
    setError('');
    setSuccess('');
    try {
      const res = await apiFetch<{ message: string }>(`/api/inventory/${type}`, {
        method: 'POST',
        body: JSON.stringify({
          medicine_id: Number(saleForm.medicine_id),
          batch_id: saleForm.batch_id ? Number(saleForm.batch_id) : null,
          quantity: Number(saleForm.quantity),
          unit_price: saleForm.unit_price ? Number(saleForm.unit_price) : 0,
          notes: saleForm.notes || undefined,
        }),
      });
      setSuccess(res.message);
      setActiveModal(null);
      await loadData();
      await refreshUnreadCount();
    } catch (err: any) {
      setError(err.message);
    }
  };

  const handleAddBatch = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setSuccess('');
    try {
      const res = await apiFetch<{ message: string }>('/api/inventory/batches', {
        method: 'POST',
        body: JSON.stringify({
          medicine_id: Number(batchForm.medicine_id),
          batch_number: batchForm.batch_number,
          initial_quantity: Number(batchForm.initial_quantity),
          expiry_date: batchForm.expiry_date,
          unit_cost: Number(batchForm.unit_cost),
        }),
      });
      setSuccess(res.message);
      setActiveModal(null);
      await loadData();
    } catch (err: any) {
      setError(err.message);
    }
  };

  const handleAddMedicine = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setSuccess('');
    try {
      await apiFetch('/api/inventory/medicines', {
        method: 'POST',
        body: JSON.stringify({
          ...medForm,
          standard_lead_time_days: Number(medForm.standard_lead_time_days),
          minimum_safety_stock: Number(medForm.minimum_safety_stock),
        }),
      });
      setSuccess(`Added ${medForm.name} to catalog and hospital formulary.`);
      setActiveModal(null);
      await loadData();
    } catch (err: any) {
      setError(err.message);
    }
  };

  const handleUpdateSafety = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setSuccess('');
    try {
      const res = await apiFetch<{ message: string }>('/api/inventory/safety-stock', {
        method: 'PUT',
        body: JSON.stringify({
          medicine_id: Number(safetyForm.medicine_id),
          minimum_safety_stock: Number(safetyForm.minimum_safety_stock),
          lead_time_days: Number(safetyForm.lead_time_days),
        }),
      });
      setSuccess(res.message);
      setActiveModal(null);
      await loadData();
    } catch (err: any) {
      setError(err.message);
    }
  };

  const canManageCatalog = user?.role === 'Inventory Manager' || user?.role === 'Hospital Admin';

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-slate-900">Medicine & Batch Inventory</h2>
          <p className="text-xs text-slate-500">
            FEFO batch tracking, sales & consumption registration, expiry-adjusted usable stock & safety thresholds
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            onClick={() => setActiveModal('sale')}
            className="px-3 py-1.5 rounded-lg bg-teal-600 hover:bg-teal-700 text-white text-xs font-semibold flex items-center gap-1.5"
          >
            <Receipt className="w-3.5 h-3.5" /> Record Sale
          </button>
          <button
            onClick={() => setActiveModal('consumption')}
            className="px-3 py-1.5 rounded-lg bg-cyan-600 hover:bg-cyan-700 text-white text-xs font-semibold flex items-center gap-1.5"
          >
            <Layers className="w-3.5 h-3.5" /> Log Consumption
          </button>
          <button
            onClick={() => setActiveModal('batch')}
            className="px-3 py-1.5 rounded-lg bg-white border border-slate-300 hover:bg-slate-50 text-slate-700 text-xs font-semibold flex items-center gap-1.5"
          >
            <Plus className="w-3.5 h-3.5" /> Add Batch
          </button>
          {canManageCatalog && (
            <button
              onClick={() => setActiveModal('medicine')}
              className="px-3 py-1.5 rounded-lg bg-white border border-slate-300 hover:bg-slate-50 text-slate-700 text-xs font-semibold flex items-center gap-1.5"
            >
              <Plus className="w-3.5 h-3.5" /> Add Medicine
            </button>
          )}
          <button
            onClick={() => setActiveModal('history')}
            className="px-3 py-1.5 rounded-lg bg-white border border-slate-300 hover:bg-slate-50 text-slate-700 text-xs font-semibold flex items-center gap-1.5"
          >
            <History className="w-3.5 h-3.5" /> Stock Ledger
          </button>
        </div>
      </div>

      {error && <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-xs text-red-700">{error}</div>}
      {success && <div className="p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-xs text-emerald-700">{success}</div>}

      {/* Filter Bar */}
      <div className="bg-white rounded-xl border border-slate-200 p-3 flex flex-wrap items-center gap-3">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
          <input
            type="text"
            placeholder="Filter by medicine name, generic name, or category..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && loadData()}
            className="w-full pl-9 pr-3 py-1.5 text-sm border border-slate-300 rounded-lg"
          />
        </div>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="px-3 py-1.5 text-sm border border-slate-300 rounded-lg bg-white"
        >
          <option value="ALL">All Statuses</option>
          <option value="Critical">Critical</option>
          <option value="Low Stock">Low Stock</option>
          <option value="Near Expiry">Near Expiry</option>
          <option value="Healthy">Healthy</option>
          <option value="Expired">Expired</option>
        </select>
        <button
          onClick={loadData}
          className="px-3 py-1.5 rounded-lg bg-slate-900 text-white text-xs font-semibold"
        >
          Apply Filter
        </button>
      </div>

      {/* Inventory Table */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        {loading ? (
          <div className="p-8 text-center text-xs text-slate-500">Loading medicine inventory...</div>
        ) : items.length === 0 ? (
          <div className="p-8 text-center text-xs text-slate-500">No medicines match your current filter.</div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 text-slate-600 uppercase border-b border-slate-200">
                <tr>
                  <th className="px-3 py-2.5">Medicine / Category</th>
                  <th className="px-3 py-2.5">Physical</th>
                  <th className="px-3 py-2.5">Usable</th>
                  <th className="px-3 py-2.5">30d Projected</th>
                  <th className="px-3 py-2.5">Safety Stock</th>
                  <th className="px-3 py-2.5">Deficit</th>
                  <th className="px-3 py-2.5">Cover</th>
                  <th className="px-3 py-2.5">Status</th>
                  <th className="px-3 py-2.5 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {items.map((item) => {
                  const isExpanded = expandedMed === item.medicine_id;
                  return (
                    <React.Fragment key={item.medicine_id}>
                      <tr className="hover:bg-slate-50">
                        <td className="px-3 py-3">
                          <div className="font-bold text-slate-900">{item.medicine_name}</div>
                          <div className="text-[11px] text-slate-500">
                            {item.generic_name} • {item.category} • {item.strength} ({item.unit})
                          </div>
                        </td>
                        <td className="px-3 py-3 font-medium">
                          {item.physical_stock}
                          {item.expired_stock > 0 && (
                            <div className="text-[10px] text-red-600">({item.expired_stock} expired)</div>
                          )}
                          {item.reserved_stock > 0 && (
                            <div className="text-[10px] text-teal-600">({item.reserved_stock} reserved)</div>
                          )}
                        </td>
                        <td className="px-3 py-3 font-bold text-teal-700">{item.usable_stock}</td>
                        <td className="px-3 py-3 font-medium">{item.projected_usable_stock}</td>
                        <td className="px-3 py-3">{item.minimum_safety_stock}</td>
                        <td className="px-3 py-3 font-semibold text-red-600">
                          {item.stock_deficit > 0 ? item.stock_deficit : '—'}
                        </td>
                        <td className="px-3 py-3">
                          {item.days_of_cover !== null ? `${item.days_of_cover}d` : 'N/A'}
                          <div className="text-[10px] text-slate-400">{item.avg_daily_consumption}/day</div>
                        </td>
                        <td className="px-3 py-3">
                          <StatusBadge status={item.stock_status} />
                        </td>
                        <td className="px-3 py-3 text-right space-x-1.5 whitespace-nowrap">
                          <button
                            onClick={() => setExpandedMed(isExpanded ? null : item.medicine_id)}
                            className="px-2 py-1 rounded bg-slate-100 hover:bg-slate-200 text-slate-700 font-medium"
                          >
                            {isExpanded ? 'Hide Batches' : `Batches (${item.batches.length})`}
                          </button>
                          {canManageCatalog && (
                            <button
                              onClick={() => {
                                setSafetyForm({
                                  medicine_id: String(item.medicine_id),
                                  minimum_safety_stock: String(item.minimum_safety_stock),
                                  lead_time_days: String(item.lead_time_days),
                                });
                                setActiveModal('safety');
                              }}
                              className="px-2 py-1 rounded bg-teal-50 hover:bg-teal-100 text-teal-700 font-medium inline-flex items-center gap-1"
                            >
                              <SlidersHorizontal className="w-3 h-3" /> Safety
                            </button>
                          )}
                        </td>
                      </tr>
                      {isExpanded && (
                        <tr className="bg-slate-50/80">
                          <td colSpan={9} className="px-5 py-3">
                            <div className="text-[11px] font-semibold text-slate-700 mb-2">
                              Batch-Level FEFO Inventory — {item.medicine_name}
                            </div>
                            <table className="w-full text-[11px] bg-white rounded border border-slate-200">
                              <thead className="bg-slate-100 text-slate-600">
                                <tr>
                                  <th className="px-2.5 py-1.5">Batch #</th>
                                  <th className="px-2.5 py-1.5">Received</th>
                                  <th className="px-2.5 py-1.5">Expiry Date</th>
                                  <th className="px-2.5 py-1.5">Days Left</th>
                                  <th className="px-2.5 py-1.5">Initial</th>
                                  <th className="px-2.5 py-1.5">Remaining</th>
                                  <th className="px-2.5 py-1.5">Reserved</th>
                                  <th className="px-2.5 py-1.5">Usable</th>
                                  <th className="px-2.5 py-1.5">Status</th>
                                </tr>
                              </thead>
                              <tbody className="divide-y divide-slate-100">
                                {item.batches.map((b) => (
                                  <tr key={b.batch_id}>
                                    <td className="px-2.5 py-1.5 font-semibold">{b.batch_number}</td>
                                    <td className="px-2.5 py-1.5">{b.date_received}</td>
                                    <td className="px-2.5 py-1.5">{b.expiry_date}</td>
                                    <td className="px-2.5 py-1.5 font-medium">{b.days_remaining}d</td>
                                    <td className="px-2.5 py-1.5">{b.initial_quantity}</td>
                                    <td className="px-2.5 py-1.5">{b.remaining_quantity}</td>
                                    <td className="px-2.5 py-1.5 text-teal-700">{b.reserved_quantity}</td>
                                    <td className="px-2.5 py-1.5 font-bold">{b.available_quantity}</td>
                                    <td className="px-2.5 py-1.5">
                                      <StatusBadge status={b.status} />
                                    </td>
                                  </tr>
                                ))}
                              </tbody>
                            </table>
                          </td>
                        </tr>
                      )}
                    </React.Fragment>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Modals */}
      {(activeModal === 'sale' || activeModal === 'consumption') && (
        <div className="fixed inset-0 z-50 bg-slate-900/50 flex items-center justify-center p-4">
          <form
            onSubmit={(e) => handleRecordSaleOrConsumption(e, activeModal === 'sale' ? 'sales' : 'consumption')}
            className="bg-white rounded-xl max-w-md w-full p-5 space-y-3 shadow-xl"
          >
            <h3 className="text-base font-bold text-slate-900">
              {activeModal === 'sale' ? 'Record Medicine Sale (FEFO)' : 'Record Ward Consumption (FEFO)'}
            </h3>
            <p className="text-xs text-slate-500">
              Automatically deducts from earliest-expiring unexpired batch unless a specific batch is chosen.
            </p>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Medicine</label>
              <select
                value={saleForm.medicine_id}
                onChange={(e) => setSaleForm({ ...saleForm, medicine_id: e.target.value, batch_id: '' })}
                className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
              >
                {items.map((i) => (
                  <option key={i.medicine_id} value={i.medicine_id}>
                    {i.medicine_name} (Usable: {i.usable_stock} {i.unit})
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Batch (Optional — defaults to FEFO)</label>
              <select
                value={saleForm.batch_id}
                onChange={(e) => setSaleForm({ ...saleForm, batch_id: e.target.value })}
                className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
              >
                <option value="">Auto-select FEFO (Earliest Unexpired)</option>
                {selectedMedForSale?.batches
                  .filter((b) => b.days_remaining > 0 && b.available_quantity > 0)
                  .map((b) => (
                    <option key={b.batch_id} value={b.batch_id}>
                      {b.batch_number} — Avail: {b.available_quantity} (Exp: {b.expiry_date})
                    </option>
                  ))}
              </select>
            </div>
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Quantity</label>
                <input
                  type="number"
                  min="0.1"
                  step="any"
                  required
                  value={saleForm.quantity}
                  onChange={(e) => setSaleForm({ ...saleForm, quantity: e.target.value })}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
                />
              </div>
              {activeModal === 'sale' && (
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Unit Price (INR)</label>
                  <input
                    type="number"
                    min="0"
                    step="any"
                    placeholder="Auto"
                    value={saleForm.unit_price}
                    onChange={(e) => setSaleForm({ ...saleForm, unit_price: e.target.value })}
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
                  />
                </div>
              )}
            </div>
            <input
              placeholder="Notes (optional)"
              value={saleForm.notes}
              onChange={(e) => setSaleForm({ ...saleForm, notes: e.target.value })}
              className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
            />
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setActiveModal(null)} className="px-3 py-1.5 text-xs rounded-lg border border-slate-300">
                Cancel
              </button>
              <button type="submit" className="px-4 py-1.5 text-xs rounded-lg bg-teal-600 text-white font-semibold">
                Save & Recalculate
              </button>
            </div>
          </form>
        </div>
      )}

      {activeModal === 'batch' && (
        <div className="fixed inset-0 z-50 bg-slate-900/50 flex items-center justify-center p-4">
          <form onSubmit={handleAddBatch} className="bg-white rounded-xl max-w-md w-full p-5 space-y-3 shadow-xl">
            <h3 className="text-base font-bold text-slate-900">Add New Inventory Batch</h3>
            <select
              value={batchForm.medicine_id}
              onChange={(e) => setBatchForm({ ...batchForm, medicine_id: e.target.value })}
              className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
            >
              {catalog.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.name} ({m.unit})
                </option>
              ))}
            </select>
            <input
              placeholder="Batch Number (e.g. BATCH-2026-X1)"
              required
              value={batchForm.batch_number}
              onChange={(e) => setBatchForm({ ...batchForm, batch_number: e.target.value })}
              className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
            />
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Quantity</label>
                <input
                  type="number"
                  min="1"
                  required
                  value={batchForm.initial_quantity}
                  onChange={(e) => setBatchForm({ ...batchForm, initial_quantity: e.target.value })}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Expiry Date</label>
                <input
                  type="date"
                  required
                  value={batchForm.expiry_date}
                  onChange={(e) => setBatchForm({ ...batchForm, expiry_date: e.target.value })}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
                />
              </div>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setActiveModal(null)} className="px-3 py-1.5 text-xs rounded-lg border border-slate-300">
                Cancel
              </button>
              <button type="submit" className="px-4 py-1.5 text-xs rounded-lg bg-teal-600 text-white font-semibold">
                Add Batch
              </button>
            </div>
          </form>
        </div>
      )}

      {activeModal === 'medicine' && (
        <div className="fixed inset-0 z-50 bg-slate-900/50 flex items-center justify-center p-4">
          <form onSubmit={handleAddMedicine} className="bg-white rounded-xl max-w-md w-full p-5 space-y-3 shadow-xl">
            <h3 className="text-base font-bold text-slate-900">Add Medicine to Catalog</h3>
            <input
              placeholder="Medicine Name"
              required
              value={medForm.name}
              onChange={(e) => setMedForm({ ...medForm, name: e.target.value })}
              className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
            />
            <input
              placeholder="Generic Name"
              required
              value={medForm.generic_name}
              onChange={(e) => setMedForm({ ...medForm, generic_name: e.target.value })}
              className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
            />
            <div className="grid grid-cols-2 gap-2">
              <input
                placeholder="Category"
                required
                value={medForm.category}
                onChange={(e) => setMedForm({ ...medForm, category: e.target.value })}
                className="px-3 py-2 border border-slate-300 rounded-lg text-sm"
              />
              <input
                placeholder="Strength (e.g. 500mg)"
                required
                value={medForm.strength}
                onChange={(e) => setMedForm({ ...medForm, strength: e.target.value })}
                className="px-3 py-2 border border-slate-300 rounded-lg text-sm"
              />
              <input
                placeholder="Dosage Form"
                required
                value={medForm.dosage_form}
                onChange={(e) => setMedForm({ ...medForm, dosage_form: e.target.value })}
                className="px-3 py-2 border border-slate-300 rounded-lg text-sm"
              />
              <input
                placeholder="Unit (e.g. Vials)"
                required
                value={medForm.unit}
                onChange={(e) => setMedForm({ ...medForm, unit: e.target.value })}
                className="px-3 py-2 border border-slate-300 rounded-lg text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Minimum Safety Stock</label>
              <input
                type="number"
                min="0"
                required
                value={medForm.minimum_safety_stock}
                onChange={(e) => setMedForm({ ...medForm, minimum_safety_stock: e.target.value })}
                className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
              />
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setActiveModal(null)} className="px-3 py-1.5 text-xs rounded-lg border border-slate-300">
                Cancel
              </button>
              <button type="submit" className="px-4 py-1.5 text-xs rounded-lg bg-teal-600 text-white font-semibold">
                Save Medicine
              </button>
            </div>
          </form>
        </div>
      )}

      {activeModal === 'safety' && (
        <div className="fixed inset-0 z-50 bg-slate-900/50 flex items-center justify-center p-4">
          <form onSubmit={handleUpdateSafety} className="bg-white rounded-xl max-w-sm w-full p-5 space-y-3 shadow-xl">
            <h3 className="text-base font-bold text-slate-900">Configure Minimum Safety Stock</h3>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Minimum Safety Stock</label>
              <input
                type="number"
                min="0"
                required
                value={safetyForm.minimum_safety_stock}
                onChange={(e) => setSafetyForm({ ...safetyForm, minimum_safety_stock: e.target.value })}
                className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Supplier Lead Time (days)</label>
              <input
                type="number"
                min="1"
                required
                value={safetyForm.lead_time_days}
                onChange={(e) => setSafetyForm({ ...safetyForm, lead_time_days: e.target.value })}
                className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
              />
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setActiveModal(null)} className="px-3 py-1.5 text-xs rounded-lg border border-slate-300">
                Cancel
              </button>
              <button type="submit" className="px-4 py-1.5 text-xs rounded-lg bg-teal-600 text-white font-semibold">
                Update Threshold
              </button>
            </div>
          </form>
        </div>
      )}

      {activeModal === 'history' && (
        <div className="fixed inset-0 z-50 bg-slate-900/50 flex items-center justify-center p-4">
          <div className="bg-white rounded-xl max-w-3xl w-full p-5 space-y-3 shadow-xl max-h-[85vh] flex flex-col">
            <div className="flex items-center justify-between">
              <h3 className="text-base font-bold text-slate-900">Stock Transaction Ledger</h3>
              <button onClick={() => setActiveModal(null)} className="text-xs px-2.5 py-1 rounded border border-slate-300">
                Close
              </button>
            </div>
            <div className="overflow-y-auto flex-1">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 text-slate-600 uppercase">
                  <tr>
                    <th className="px-2.5 py-2">Date</th>
                    <th className="px-2.5 py-2">Type</th>
                    <th className="px-2.5 py-2">Medicine</th>
                    <th className="px-2.5 py-2">Batch</th>
                    <th className="px-2.5 py-2">Change</th>
                    <th className="px-2.5 py-2">Balance</th>
                    <th className="px-2.5 py-2">Notes</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {transactions.map((t) => (
                    <tr key={t.id}>
                      <td className="px-2.5 py-2 text-slate-500">{new Date(t.transaction_date).toLocaleDateString()}</td>
                      <td className="px-2.5 py-2 font-semibold">{t.transaction_type}</td>
                      <td className="px-2.5 py-2">{t.medicine_name}</td>
                      <td className="px-2.5 py-2">{t.batch_number || '—'}</td>
                      <td className={`px-2.5 py-2 font-bold ${t.quantity_change < 0 ? 'text-red-600' : 'text-emerald-700'}`}>
                        {t.quantity_change > 0 ? `+${t.quantity_change}` : t.quantity_change}
                      </td>
                      <td className="px-2.5 py-2">{t.balance_after}</td>
                      <td className="px-2.5 py-2 text-slate-500">{t.notes}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
