import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowLeftRight,
  Building2,
  Clock,
  Package,
  ShieldAlert,
  TrendingUp,
} from 'lucide-react';
import {
  Area,
  AreaChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { apiFetch } from '../api';
import { KpiCard, StatusBadge } from '../components/Badges';

export const OverviewPage: React.FC = () => {
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    setLoading(true);
    apiFetch('/api/dashboard/overview')
      .then((res) => setData(res))
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return <div className="p-8 text-center text-sm text-slate-500">Loading operational dashboard...</div>;
  }
  if (error || !data) {
    return <div className="p-4 rounded-lg bg-red-50 text-red-700 text-sm">{error || 'Failed to load dashboard.'}</div>;
  }

  const { kpis, inventory_health: ih, critical_alerts, demand_trend, recent_activities, redistribution_opportunities, minimum_stock_monitoring } = data;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-xl font-bold text-slate-900">Hospital Operations Overview</h2>
          <p className="text-xs text-slate-500">
            Real-time expiry-adjusted stock visibility, shortage predictions, and redistribution intelligence
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Link
            to="/network"
            className="px-3 py-1.5 rounded-lg bg-white border border-slate-200 text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            Open Hospital Map
          </Link>
          <Link
            to="/redistribution"
            className="px-3 py-1.5 rounded-lg bg-teal-600 hover:bg-teal-700 text-xs font-semibold text-white"
          >
            Redistribution Centre
          </Link>
        </div>
      </div>

      {/* A. Top KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
        <KpiCard
          title="Registered Hospitals"
          value={kpis.total_hospitals}
          subtitle="Chennai Demo Network"
          accent="teal"
          icon={<Building2 className="w-5 h-5" />}
        />
        <KpiCard
          title="Medicines Tracked"
          value={kpis.total_medicines_tracked}
          subtitle="Active hospital formulary"
          accent="slate"
          icon={<Package className="w-5 h-5" />}
        />
        <KpiCard
          title="Critical Shortage Alerts"
          value={kpis.critical_shortage_alerts}
          subtitle="Usable stock below threshold"
          accent="red"
          icon={<ShieldAlert className="w-5 h-5" />}
        />
        <KpiCard
          title="Approaching Expiry"
          value={kpis.medicines_approaching_expiry}
          subtitle="Batches expiring <= 30 days"
          accent="amber"
          icon={<Clock className="w-5 h-5" />}
        />
        <KpiCard
          title="Pending Proposals"
          value={kpis.pending_redistribution_proposals}
          subtitle="Awaiting donor approval"
          accent="teal"
          icon={<ArrowLeftRight className="w-5 h-5" />}
        />
      </div>

      {/* B. Inventory Health + D. Demand Trend */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-5 bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <h3 className="text-sm font-bold text-slate-900 mb-1">Inventory Health & Stock Integrity</h3>
          <p className="text-xs text-slate-500 mb-4">
            Physical stock includes expired/reserved units; decisions rely strictly on usable stock.
          </p>

          <div className="grid grid-cols-3 gap-2 mb-4">
            <div className="p-3 rounded-lg bg-slate-50 border border-slate-200">
              <div className="text-[11px] text-slate-500">Physical Stock</div>
              <div className="text-lg font-bold text-slate-900">{ih.total_physical_units.toLocaleString()}</div>
            </div>
            <div className="p-3 rounded-lg bg-teal-50 border border-teal-200">
              <div className="text-[11px] text-teal-700 font-medium">Usable Stock</div>
              <div className="text-lg font-bold text-teal-900">{ih.total_usable_units.toLocaleString()}</div>
            </div>
            <div className="p-3 rounded-lg bg-red-50 border border-red-200">
              <div className="text-[11px] text-red-700">Expired Excluded</div>
              <div className="text-lg font-bold text-red-900">{ih.total_expired_units.toLocaleString()}</div>
            </div>
          </div>

          <div className="space-y-2 text-xs">
            <div className="flex justify-between py-1.5 border-b border-slate-100">
              <span className="text-slate-600">Healthy Stock Items</span>
              <span className="font-semibold text-emerald-700">{ih.healthy_stock}</span>
            </div>
            <div className="flex justify-between py-1.5 border-b border-slate-100">
              <span className="text-slate-600">Low Stock Items</span>
              <span className="font-semibold text-amber-700">{ih.low_stock}</span>
            </div>
            <div className="flex justify-between py-1.5 border-b border-slate-100">
              <span className="text-slate-600">Critical Stock Items</span>
              <span className="font-semibold text-red-700">{ih.critical_stock}</span>
            </div>
            <div className="flex justify-between py-1.5 border-b border-slate-100">
              <span className="text-slate-600">Near-Expiry Status Items</span>
              <span className="font-semibold text-amber-700">{ih.near_expiry_stock}</span>
            </div>
            <div className="flex justify-between py-1.5 border-b border-slate-100">
              <span className="text-slate-600">Currently Below Min Safety Stock</span>
              <span className="font-semibold text-red-700">{ih.below_minimum_safety_stock}</span>
            </div>
            <div className="flex justify-between py-1.5">
              <span className="text-slate-600">Projected 30d Min-Stock Violations</span>
              <span className="font-semibold text-amber-700">{ih.projected_minimum_stock_violations}</span>
            </div>
          </div>
        </div>

        <div className="lg:col-span-7 bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                <TrendingUp className="w-4 h-4 text-teal-600" />
                Medicine Consumption & Sales Trend (Last 14 Days)
              </h3>
              <p className="text-xs text-slate-500">Aggregated from ward consumption logs and pharmacy sales</p>
            </div>
          </div>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={demand_trend}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="date" tick={{ fontSize: 11 }} tickFormatter={(v) => v.slice(5)} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Area type="monotone" dataKey="consumption" name="Total Consumption" stroke="#0d9488" fill="#ccfbf1" strokeWidth={2} />
                <Area type="monotone" dataKey="sales" name="Pharmacy Sales" stroke="#0284c7" fill="#e0f2fe" strokeWidth={2} />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* C. Critical Alerts */}
      <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
        <div className="flex items-center justify-between mb-3">
          <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 text-red-600" />
            Critical & High Shortage Alerts
          </h3>
          <Link to="/intelligence" className="text-xs font-semibold text-teal-700 hover:underline">
            View AI Intelligence Centre →
          </Link>
        </div>
        {critical_alerts.length === 0 ? (
          <p className="text-xs text-slate-500 py-4">No critical or high shortage alerts currently detected.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 text-slate-600 uppercase">
                <tr>
                  <th className="px-3 py-2">Medicine</th>
                  <th className="px-3 py-2">Usable (Physical)</th>
                  <th className="px-3 py-2">Min Safety</th>
                  <th className="px-3 py-2">Days Left</th>
                  <th className="px-3 py-2">Predicted Stockout</th>
                  <th className="px-3 py-2">Severity</th>
                  <th className="px-3 py-2">Explanation</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {critical_alerts.map((a: any) => (
                  <tr key={a.medicine_id} className="hover:bg-slate-50">
                    <td className="px-3 py-2.5 font-semibold text-slate-900">{a.medicine_name}</td>
                    <td className="px-3 py-2.5">
                      <span className="font-bold text-slate-900">{a.usable_stock}</span>{' '}
                      <span className="text-slate-400">({a.physical_stock} phys)</span> {a.unit}
                    </td>
                    <td className="px-3 py-2.5">{a.minimum_safety_stock}</td>
                    <td className="px-3 py-2.5 font-semibold">{a.days_remaining !== null ? `${a.days_remaining}d` : 'N/A'}</td>
                    <td className="px-3 py-2.5">{a.predicted_stockout_date || 'N/A'}</td>
                    <td className="px-3 py-2.5">
                      <StatusBadge status={a.severity} />
                    </td>
                    <td className="px-3 py-2.5 text-slate-600 max-w-md">{a.reason}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* F. Redistribution Opportunities + E. Recent Activities */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-7 bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-bold text-slate-900">Nearby Redistribution Opportunities</h3>
            <Link to="/requests" className="text-xs font-semibold text-teal-700 hover:underline">
              Create Request →
            </Link>
          </div>
          {redistribution_opportunities.length === 0 ? (
            <p className="text-xs text-slate-500 py-4">No active redistribution opportunities needed or available right now.</p>
          ) : (
            <div className="space-y-2.5">
              {redistribution_opportunities.map((op: any, idx: number) => (
                <div key={idx} className="p-3 rounded-lg border border-slate-200 bg-slate-50/70 flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <div className="text-xs font-bold text-slate-900">
                      {op.medicine_name} ← {op.donor_hospital_name}
                    </div>
                    <div className="text-[11px] text-slate-600 mt-0.5">
                      Surplus: <strong>{op.transferable_quantity} {op.unit}</strong> • Distance: <strong>{op.distance_km} km</strong> • Batch Exp: {op.expiry_date} ({op.expiry_suitability})
                    </div>
                  </div>
                  <Link
                    to={`/requests?medicineId=${op.medicine_id}`}
                    className="px-2.5 py-1 rounded bg-teal-600 hover:bg-teal-700 text-white text-[11px] font-semibold"
                  >
                    Request {op.recommended_quantity} {op.unit}
                  </Link>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="lg:col-span-5 bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <h3 className="text-sm font-bold text-slate-900 mb-3">Recent Inventory & Transfer Activities</h3>
          <div className="space-y-2.5 max-h-80 overflow-y-auto pr-1">
            {recent_activities.map((act: any) => (
              <div key={act.id} className="p-2.5 rounded-lg border border-slate-100 bg-slate-50">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-semibold text-slate-800">{act.title}</span>
                  <span className="text-[10px] text-slate-400 shrink-0">
                    {new Date(act.timestamp).toLocaleDateString()}
                  </span>
                </div>
                {act.detail && <p className="text-[11px] text-slate-500 mt-0.5">{act.detail}</p>}
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* G. Minimum Stock Monitoring */}
      <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
        <h3 className="text-sm font-bold text-slate-900 mb-3">Minimum Safety Stock Monitoring</h3>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">
          <div className="p-3.5 rounded-lg border border-red-200 bg-red-50/40">
            <div className="font-bold text-red-800 mb-2">
              Below Minimum Safety Stock ({minimum_stock_monitoring.below_minimum_now.length})
            </div>
            <div className="space-y-1.5 max-h-44 overflow-y-auto">
              {minimum_stock_monitoring.below_minimum_now.map((m: any) => (
                <div key={m.medicine_id} className="flex justify-between bg-white px-2.5 py-1.5 rounded border border-red-100">
                  <span className="font-medium text-slate-800">{m.medicine_name}</span>
                  <span className="text-red-700 font-semibold">
                    {m.usable_stock}/{m.minimum_safety_stock}
                  </span>
                </div>
              ))}
            </div>
          </div>

          <div className="p-3.5 rounded-lg border border-amber-200 bg-amber-50/40">
            <div className="font-bold text-amber-800 mb-2">
              Projected to Breach Safety Stock ({minimum_stock_monitoring.projected_violations.length})
            </div>
            <div className="space-y-1.5 max-h-44 overflow-y-auto">
              {minimum_stock_monitoring.projected_violations.length === 0 ? (
                <div className="text-slate-500">None currently projected.</div>
              ) : (
                minimum_stock_monitoring.projected_violations.map((m: any) => (
                  <div key={m.medicine_id} className="flex justify-between bg-white px-2.5 py-1.5 rounded border border-amber-100">
                    <span className="font-medium text-slate-800">{m.medicine_name}</span>
                    <span className="text-amber-700 font-semibold">
                      Now {m.usable_stock} → Proj {m.projected_usable_stock} (Min {m.minimum_safety_stock})
                    </span>
                  </div>
                ))
              )}
            </div>
          </div>

          <div className="p-3.5 rounded-lg border border-emerald-200 bg-emerald-50/40">
            <div className="font-bold text-emerald-800 mb-2">
              Sufficient Usable Stock — No Urgent Replenishment ({minimum_stock_monitoring.sufficient_stock.length})
            </div>
            <div className="space-y-1.5 max-h-44 overflow-y-auto">
              {minimum_stock_monitoring.sufficient_stock.map((m: any) => (
                <div key={m.medicine_id} className="flex justify-between bg-white px-2.5 py-1.5 rounded border border-emerald-100">
                  <span className="font-medium text-slate-800">{m.medicine_name}</span>
                  <span className="text-emerald-700 font-semibold">
                    {m.usable_stock}/{m.minimum_safety_stock}
                  </span>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
