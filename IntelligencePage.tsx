import React, { useEffect, useState } from 'react';
import { BrainCircuit, Clock, ShieldAlert, Sparkles } from 'lucide-react';
import { apiFetch } from '../api';
import { StatusBadge } from '../components/Badges';

export const IntelligencePage: React.FC = () => {
  const [tab, setTab] = useState<'stockouts' | 'expiry' | 'expiry_min' | 'decisions'>('stockouts');
  const [windowDays, setWindowDays] = useState<number>(30);
  const [customStart, setCustomStart] = useState('');
  const [customEnd, setCustomEnd] = useState('');
  const [stockouts, setStockouts] = useState<any[]>([]);
  const [expiryBatches, setExpiryBatches] = useState<any[]>([]);
  const [expiryAware, setExpiryAware] = useState<any[]>([]);
  const [decisions, setDecisions] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const loadAll = async (win = windowDays, sDate = customStart, eDate = customEnd) => {
    setLoading(true);
    setError('');
    try {
      const expQs = sDate && eDate ? `start_date=${sDate}&end_date=${eDate}` : `window_days=${win}`;
      const [sRes, eRes, eaRes, dRes] = await Promise.all([
        apiFetch<{ items: any[] }>(`/api/intelligence/stockouts?window_days=${win}`),
        apiFetch<{ batches: any[] }>(`/api/intelligence/expiry?${expQs}`),
        apiFetch<{ items: any[] }>(`/api/intelligence/expiry-aware-min-stock?window_days=${win}`),
        apiFetch<{ recommendations: any[] }>(`/api/intelligence/decisions?window_days=${win}`),
      ]);
      setStockouts(sRes.items);
      setExpiryBatches(eRes.batches);
      setExpiryAware(eaRes.items);
      setDecisions(dRes.recommendations);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-slate-900">AI Intelligence Centre</h2>
          <p className="text-xs text-slate-500">
            Explainable moving-average demand forecasting, FEFO expiry surplus modeling & expiry-aware safety stock intelligence
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 bg-white p-1.5 rounded-xl border border-slate-200">
          <span className="text-[11px] font-semibold text-slate-500 px-2">Monitoring Period:</span>
          {[30, 60, 90].map((d) => (
            <button
              key={d}
              onClick={() => {
                setWindowDays(d);
                setCustomStart('');
                setCustomEnd('');
                loadAll(d, '', '');
              }}
              className={`px-2.5 py-1 rounded-lg text-xs font-semibold ${
                !customStart && windowDays === d ? 'bg-teal-600 text-white' : 'text-slate-600 hover:bg-slate-100'
              }`}
            >
              {d} Days
            </button>
          ))}
          <input
            type="date"
            value={customStart}
            onChange={(e) => setCustomStart(e.target.value)}
            className="px-2 py-1 text-xs border border-slate-200 rounded"
            title="Custom start date"
          />
          <input
            type="date"
            value={customEnd}
            onChange={(e) => setCustomEnd(e.target.value)}
            className="px-2 py-1 text-xs border border-slate-200 rounded"
            title="Custom end date"
          />
          {customStart && customEnd && (
            <button
              onClick={() => loadAll(windowDays, customStart, customEnd)}
              className="px-2.5 py-1 rounded-lg bg-slate-900 text-white text-xs font-semibold"
            >
              Apply Range
            </button>
          )}
        </div>
      </div>

      {/* Module Tabs */}
      <div className="flex flex-wrap gap-2 border-b border-slate-200 pb-2">
        {[
          { id: 'stockouts', label: 'A. Predictive Stockout Intelligence', icon: ShieldAlert },
          { id: 'expiry', label: 'B. Medicine Expiry Intelligence', icon: Clock },
          { id: 'expiry_min', label: 'C. Expiry-Aware Minimum Stock', icon: BrainCircuit },
          { id: 'decisions', label: 'D. Decision Intelligence', icon: Sparkles },
        ].map((t) => {
          const Icon = t.icon;
          return (
            <button
              key={t.id}
              onClick={() => setTab(t.id as any)}
              className={`px-3.5 py-2 rounded-lg text-xs font-semibold flex items-center gap-2 transition ${
                tab === t.id ? 'bg-navy-900 text-white' : 'bg-white border border-slate-200 text-slate-700 hover:bg-slate-50'
              }`}
            >
              <Icon className="w-3.5 h-3.5" />
              {t.label}
            </button>
          );
        })}
      </div>

      {error && <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-xs text-red-700">{error}</div>}
      {loading && <div className="p-8 text-center text-xs text-slate-500">Running analytical calculations...</div>}

      {!loading && tab === 'stockouts' && (
        <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
          <div className="px-4 py-3 bg-slate-50 border-b border-slate-200 text-xs text-slate-600">
            Days of Cover = FEFO simulation over expiry-adjusted usable stock using weighted moving-average daily consumption (7d/14d/30d).
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 text-slate-600 uppercase border-b border-slate-200">
                <tr>
                  <th className="px-3 py-2.5">Medicine</th>
                  <th className="px-3 py-2.5">Physical</th>
                  <th className="px-3 py-2.5">Usable</th>
                  <th className="px-3 py-2.5">Min Safety</th>
                  <th className="px-3 py-2.5">Avg Daily Usage</th>
                  <th className="px-3 py-2.5">Days of Cover</th>
                  <th className="px-3 py-2.5">Predicted Stockout</th>
                  <th className="px-3 py-2.5">Risk</th>
                  <th className="px-3 py-2.5">Reasoning</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {stockouts.map((s) => (
                  <tr key={s.medicine_id} className="hover:bg-slate-50">
                    <td className="px-3 py-2.5 font-bold text-slate-900">{s.medicine_name}</td>
                    <td className="px-3 py-2.5">{s.physical_stock}</td>
                    <td className="px-3 py-2.5 font-bold text-teal-700">{s.usable_stock}</td>
                    <td className="px-3 py-2.5">{s.minimum_safety_stock}</td>
                    <td className="px-3 py-2.5">
                      {s.avg_daily_consumption}/day
                      {s.insufficient_data && <div className="text-[10px] text-amber-600">No 30d history</div>}
                    </td>
                    <td className="px-3 py-2.5 font-semibold">{s.days_of_cover !== null ? `${s.days_of_cover}d` : 'Insufficient Data'}</td>
                    <td className="px-3 py-2.5">{s.predicted_stockout_date || 'N/A'}</td>
                    <td className="px-3 py-2.5">
                      <StatusBadge status={s.risk_level} />
                    </td>
                    <td className="px-3 py-2.5 text-slate-600 max-w-sm">{s.reason}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {!loading && tab === 'expiry' && (
        <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
          <div className="px-4 py-3 bg-slate-50 border-b border-slate-200 text-xs text-slate-600">
            Potential Expiry Surplus = max(0, Remaining Batch Quantity − Expected FEFO Consumption Before Expiry). Expired batches are excluded from usable stock.
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 text-slate-600 uppercase border-b border-slate-200">
                <tr>
                  <th className="px-3 py-2.5">Medicine</th>
                  <th className="px-3 py-2.5">Batch #</th>
                  <th className="px-3 py-2.5">Available Qty</th>
                  <th className="px-3 py-2.5">Expiry Date</th>
                  <th className="px-3 py-2.5">Days Left</th>
                  <th className="px-3 py-2.5">Expected Use Before Exp</th>
                  <th className="px-3 py-2.5">Potential Surplus</th>
                  <th className="px-3 py-2.5">Expiry Risk</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {expiryBatches.length === 0 ? (
                  <tr>
                    <td colSpan={8} className="p-6 text-center text-slate-500">
                      No batches expiring within selected period.
                    </td>
                  </tr>
                ) : (
                  expiryBatches.map((b) => (
                    <tr key={b.batch_id} className="hover:bg-slate-50">
                      <td className="px-3 py-2.5 font-bold text-slate-900">{b.medicine_name}</td>
                      <td className="px-3 py-2.5 font-mono">{b.batch_number}</td>
                      <td className="px-3 py-2.5">{b.remaining_quantity} {b.unit}</td>
                      <td className="px-3 py-2.5">{b.expiry_date}</td>
                      <td className="px-3 py-2.5 font-semibold">{b.days_remaining}d</td>
                      <td className="px-3 py-2.5">{b.expected_consumption_before_expiry}</td>
                      <td className="px-3 py-2.5 font-bold text-amber-700">{b.potential_expiry_surplus}</td>
                      <td className="px-3 py-2.5">
                        <StatusBadge status={b.expiry_risk} />
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {!loading && tab === 'expiry_min' && (
        <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
          <div className="px-4 py-3 bg-slate-50 border-b border-slate-200 text-xs text-slate-600">
            Detects hidden future shortages where physical stock currently exceeds safety stock, but expiring batches cause projected usable stock to breach the minimum threshold.
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 text-slate-600 uppercase border-b border-slate-200">
                <tr>
                  <th className="px-3 py-2.5">Medicine</th>
                  <th className="px-3 py-2.5">Physical</th>
                  <th className="px-3 py-2.5">Current Usable</th>
                  <th className="px-3 py-2.5">Projected Usable</th>
                  <th className="px-3 py-2.5">Min Safety</th>
                  <th className="px-3 py-2.5">Expected Cons.</th>
                  <th className="px-3 py-2.5">Deficit</th>
                  <th className="px-3 py-2.5">Classification</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {expiryAware.map((item) => (
                  <tr key={item.medicine_id} className={item.expiry_caused_shortage_risk ? 'bg-amber-50/50' : 'hover:bg-slate-50'}>
                    <td className="px-3 py-2.5 font-bold text-slate-900">
                      {item.medicine_name}
                      {item.expiry_caused_shortage_risk && (
                        <div className="text-[10px] font-semibold text-amber-700">
                          Early Warning: {item.expired_unused_in_window} {item.unit} expire unused!
                        </div>
                      )}
                    </td>
                    <td className="px-3 py-2.5">{item.physical_stock}</td>
                    <td className="px-3 py-2.5 font-semibold">{item.usable_stock}</td>
                    <td className="px-3 py-2.5 font-bold text-teal-700">{item.projected_usable_stock}</td>
                    <td className="px-3 py-2.5">{item.minimum_safety_stock}</td>
                    <td className="px-3 py-2.5">{item.expected_consumption}</td>
                    <td className="px-3 py-2.5 font-bold text-red-600">{item.stock_deficit > 0 ? item.stock_deficit : '—'}</td>
                    <td className="px-3 py-2.5">
                      <StatusBadge status={item.expiry_caused_shortage_risk ? 'CRITICAL' : item.stock_deficit > 0 ? 'HIGH' : 'Healthy'} />
                      <div className="text-[10px] text-slate-500 mt-0.5">{item.shortage_type}</div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {!loading && tab === 'decisions' && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {decisions.map((rec, idx) => (
            <div key={idx} className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-2">
              <div className="flex items-start justify-between gap-2">
                <div className="text-sm font-bold text-slate-900">{rec.headline}</div>
                <StatusBadge status={rec.severity} />
              </div>
              <div className="text-[11px] font-semibold uppercase tracking-wide text-teal-700">{rec.action_type}</div>
              <p className="text-xs text-slate-600 leading-relaxed">{rec.reason}</p>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
