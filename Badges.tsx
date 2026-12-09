import React from 'react';

export const StatusBadge: React.FC<{ status: string }> = ({ status }) => {
  const norm = status.toLowerCase();
  let cls = 'bg-slate-100 text-slate-700 border-slate-200';
  if (norm === 'healthy' || norm === 'completed' || norm === 'fulfilled' || norm === 'active' || norm === 'monitor') {
    cls = 'bg-emerald-50 text-emerald-700 border-emerald-200';
  } else if (norm === 'low stock' || norm === 'near expiry' || norm === 'near_expiry' || norm === 'warning' || norm === 'medium' || norm === 'pending') {
    cls = 'bg-amber-50 text-amber-700 border-amber-200';
  } else if (norm === 'critical' || norm === 'expired' || norm === 'rejected') {
    cls = 'bg-red-50 text-red-700 border-red-200';
  } else if (norm === 'high' || norm === 'approved' || norm === 'redistribution' || norm === 'proposal_created') {
    cls = 'bg-teal-50 text-teal-700 border-teal-200';
  } else if (norm === 'procurement') {
    cls = 'bg-indigo-50 text-indigo-700 border-indigo-200';
  } else if (norm === 'low' || norm === 'open') {
    cls = 'bg-sky-50 text-sky-700 border-sky-200';
  }
  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium border ${cls}`}>
      {status}
    </span>
  );
};

export const KpiCard: React.FC<{
  title: string;
  value: string | number;
  subtitle?: string;
  accent?: 'teal' | 'green' | 'amber' | 'red' | 'slate';
  icon?: React.ReactNode;
}> = ({ title, value, subtitle, accent = 'teal', icon }) => {
  const accentMap = {
    teal: 'border-l-teal-500 text-teal-700',
    green: 'border-l-emerald-500 text-emerald-700',
    amber: 'border-l-amber-500 text-amber-700',
    red: 'border-l-red-500 text-red-700',
    slate: 'border-l-slate-500 text-slate-700',
  };
  return (
    <div className={`bg-white rounded-xl border border-slate-200 border-l-4 ${accentMap[accent]} p-4 shadow-sm`}>
      <div className="flex items-start justify-between gap-2">
        <div>
          <p className="text-xs font-medium uppercase tracking-wider text-slate-500">{title}</p>
          <p className="mt-1.5 text-2xl font-bold text-slate-900">{value}</p>
          {subtitle && <p className="mt-1 text-xs text-slate-500">{subtitle}</p>}
        </div>
        {icon && <div className="p-2 rounded-lg bg-slate-50 text-slate-600">{icon}</div>}
      </div>
    </div>
  );
};
