import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ShoppingCart } from 'lucide-react';
import { apiFetch } from '../api';
import { StatusBadge } from '../components/Badges';

export const ProcurementPage: React.FC = () => {
  const [items, setItems] = useState<any[]>([]);
  const [filter, setFilter] = useState<'ALL' | 'PROCUREMENT' | 'REDISTRIBUTION' | 'MONITOR'>('ALL');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    setLoading(true);
    apiFetch<{ recommendations: any[] }>('/api/procurement/recommendations?radius_km=25&window_days=30')
      .then((res) => setItems(res.recommendations))
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, []);

  const filtered = filter === 'ALL' ? items : items.filter((i) => i.decision === filter);
  const counts = {
    PROCUREMENT: items.filter((i) => i.decision === 'PROCUREMENT').length,
    REDISTRIBUTION: items.filter((i) => i.decision === 'REDISTRIBUTION').length,
    MONITOR: items.filter((i) => i.decision === 'MONITOR').length,
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-slate-900">Intelligent Procurement Planning</h2>
          <p className="text-xs text-slate-500">
            Validates usable stock, projected demand, lead time & nearby donor surplus before recommending procurement
          </p>
        </div>
        <div className="flex gap-2">
          {(['ALL', 'PROCUREMENT', 'REDISTRIBUTION', 'MONITOR'] as const).map((f) => (
            <button
              key={f}
              onClick={() => setFilter(f)}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold ${
                filter === f ? 'bg-navy-900 text-white' : 'bg-white border border-slate-200 text-slate-700'
              }`}
            >
              {f} {f !== 'ALL' && `(${counts[f]})`}
            </button>
          ))}
        </div>
      </div>

      {error && <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-xs text-red-700">{error}</div>}

      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        {loading ? (
          <div className="p-8 text-center text-xs text-slate-500">Evaluating procurement vs redistribution...</div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 text-slate-600 uppercase border-b border-slate-200">
                <tr>
                  <th className="px-3 py-2.5">Medicine</th>
                  <th className="px-3 py-2.5">Decision</th>
                  <th className="px-3 py-2.5">Usable / Projected</th>
                  <th className="px-3 py-2.5">Min Safety</th>
                  <th className="px-3 py-2.5">Daily Demand</th>
                  <th className="px-3 py-2.5">Rec. Qty</th>
                  <th className="px-3 py-2.5">Explanation</th>
                  <th className="px-3 py-2.5 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {filtered.map((r) => (
                  <tr key={r.medicine_id} className="hover:bg-slate-50">
                    <td className="px-3 py-3 font-bold text-slate-900">
                      {r.medicine_name}
                      <div className="text-[10px] font-normal text-slate-500">{r.supplier_name} ({r.lead_time_days}d lead)</div>
                    </td>
                    <td className="px-3 py-3">
                      <StatusBadge status={r.decision} />
                    </td>
                    <td className="px-3 py-3">
                      <strong>{r.usable_stock}</strong> / {r.projected_usable_stock} {r.unit}
                    </td>
                    <td className="px-3 py-3">{r.minimum_safety_stock}</td>
                    <td className="px-3 py-3">{r.forecasted_daily_demand}/day</td>
                    <td className="px-3 py-3 font-bold text-indigo-700">
                      {r.recommended_quantity > 0 ? `${r.recommended_quantity} ${r.unit}` : '—'}
                    </td>
                    <td className="px-3 py-3 text-slate-600 max-w-md">{r.reason}</td>
                    <td className="px-3 py-3 text-right">
                      {r.decision === 'REDISTRIBUTION' && (
                        <Link
                          to={`/requests?medicineId=${r.medicine_id}`}
                          className="px-2.5 py-1 rounded bg-teal-600 text-white text-[11px] font-semibold"
                        >
                          Request Transfer
                        </Link>
                      )}
                      {r.decision === 'PROCUREMENT' && (
                        <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-indigo-50 text-indigo-700 text-[11px] font-semibold">
                          <ShoppingCart className="w-3 h-3" /> Procure Order
                        </span>
                      )}
                      {r.decision === 'MONITOR' && <span className="text-[11px] text-emerald-700 font-medium">Sufficient</span>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
};
