import React, { useEffect, useState } from 'react';
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { Bell, CheckCheck, Database, RefreshCw, UserPlus } from 'lucide-react';
import { apiFetch } from '../api';
import { useAuth } from '../AuthContext';
import { StatusBadge } from '../components/Badges';
import { NotificationItem } from '../types';

export const NotificationsPage: React.FC = () => {
  const { refreshUnreadCount } = useAuth();
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);
  const [loading, setLoading] = useState(true);

  const loadNotifications = async () => {
    setLoading(true);
    try {
      const res = await apiFetch<{ notifications: NotificationItem[] }>('/api/notifications');
      setNotifications(res.notifications);
      await refreshUnreadCount();
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadNotifications();
  }, []);

  const markRead = async (id: number) => {
    await apiFetch(`/api/notifications/${id}/read`, { method: 'POST' });
    await loadNotifications();
  };

  const markAllRead = async () => {
    await apiFetch('/api/notifications/read-all', { method: 'POST' });
    await loadNotifications();
  };

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-xl font-bold text-slate-900">Notifications & Alert Feed</h2>
          <p className="text-xs text-slate-500">Shortage alerts, expiry warnings, transfer proposals, approvals & completions</p>
        </div>
        <button
          onClick={markAllRead}
          className="px-3 py-1.5 rounded-lg bg-white border border-slate-300 hover:bg-slate-50 text-xs font-semibold flex items-center gap-1.5"
        >
          <CheckCheck className="w-4 h-4 text-teal-600" /> Mark All Read
        </button>
      </div>

      <div className="space-y-2.5">
        {loading ? (
          <div className="p-8 text-center text-xs text-slate-500">Loading notifications...</div>
        ) : notifications.length === 0 ? (
          <div className="bg-white rounded-xl border border-slate-200 p-8 text-center text-xs text-slate-500">
            No notifications found.
          </div>
        ) : (
          notifications.map((n) => (
            <div
              key={n.id}
              className={`bg-white rounded-xl border p-4 flex items-start justify-between gap-4 ${
                n.is_read ? 'border-slate-200 opacity-80' : 'border-teal-300 shadow-sm'
              }`}
            >
              <div className="flex items-start gap-3">
                <div className="p-2 rounded-lg bg-slate-100 text-slate-700 mt-0.5">
                  <Bell className="w-4 h-4" />
                </div>
                <div>
                  <div className="flex items-center gap-2">
                    <span className="text-sm font-bold text-slate-900">{n.title}</span>
                    <StatusBadge status={n.severity} />
                    {!n.is_read && <span className="w-2 h-2 rounded-full bg-teal-500" />}
                  </div>
                  <p className="text-xs text-slate-600 mt-1">{n.message}</p>
                  <div className="text-[11px] text-slate-400 mt-1.5">
                    {n.category} • {new Date(n.created_at).toLocaleString()}
                  </div>
                </div>
              </div>
              {!n.is_read && (
                <button
                  onClick={() => markRead(n.id)}
                  className="shrink-0 px-2.5 py-1 rounded bg-slate-100 hover:bg-slate-200 text-xs font-medium text-slate-700"
                >
                  Mark Read
                </button>
              )}
            </div>
          ))
        )}
      </div>
    </div>
  );
};

export const ReportsPage: React.FC = () => {
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiFetch('/api/dashboard/reports')
      .then(setData)
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <div className="p-8 text-center text-xs text-slate-500">Loading analytics reports...</div>;
  if (!data) return null;

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold text-slate-900">Supply Chain Analytics & Reports</h2>
        <p className="text-xs text-slate-500">Category stock comparison, sales summary & redistribution performance</p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-xs text-slate-500">Pharmacy Sales Transactions</div>
          <div className="text-2xl font-bold text-slate-900 mt-1">{data.sales_summary.total_transactions}</div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-xs text-slate-500">Total Units Sold</div>
          <div className="text-2xl font-bold text-teal-700 mt-1">{data.sales_summary.total_units_sold}</div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-xs text-slate-500">Completed Transfers</div>
          <div className="text-2xl font-bold text-emerald-700 mt-1">{data.proposal_stats.Completed}</div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-xs text-slate-500">Units Redistributed</div>
          <div className="text-2xl font-bold text-slate-900 mt-1">{data.proposal_stats.total_units_redistributed}</div>
        </div>
      </div>

      <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
        <h3 className="text-sm font-bold text-slate-900 mb-4">Physical vs Usable vs Minimum Safety Stock by Category</h3>
        <div className="h-80">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={data.category_breakdown}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis dataKey="category" tick={{ fontSize: 11 }} />
              <YAxis tick={{ fontSize: 11 }} />
              <Tooltip />
              <Legend wrapperStyle={{ fontSize: 12 }} />
              <Bar dataKey="physical" name="Physical Stock" fill="#94a3b8" radius={[4, 4, 0, 0]} />
              <Bar dataKey="usable" name="Usable Stock" fill="#0d9488" radius={[4, 4, 0, 0]} />
              <Bar dataKey="safety" name="Min Safety Stock" fill="#f59e0b" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>
  );
};

export const SettingsPage: React.FC = () => {
  const { user, refreshUser } = useAuth();
  const [settingsData, setSettingsData] = useState<any>(null);
  const [users, setUsers] = useState<any[]>([]);
  const [hospForm, setHospForm] = useState({ name: '', address: '', bed_capacity: '200' });
  const [userForm, setUserForm] = useState({ full_name: '', email: '', password: '', role: 'Pharmacy Staff' });
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');

  const load = async () => {
    const s = await apiFetch<any>('/api/settings/hospital');
    setSettingsData(s);
    setHospForm({
      name: s.hospital.name,
      address: s.hospital.address,
      bed_capacity: String(s.hospital.bed_capacity),
    });
    if (user?.role === 'Hospital Admin') {
      const u = await apiFetch<{ users: any[] }>('/api/auth/users');
      setUsers(u.users);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleSaveHospital = async (e: React.FormEvent) => {
    e.preventDefault();
    setErr('');
    setMsg('');
    try {
      await apiFetch('/api/settings/hospital', {
        method: 'PUT',
        body: JSON.stringify({ ...hospForm, bed_capacity: Number(hospForm.bed_capacity) }),
      });
      await refreshUser();
      setMsg('Hospital profile updated.');
    } catch (e: any) {
      setErr(e.message);
    }
  };

  const handleAddUser = async (e: React.FormEvent) => {
    e.preventDefault();
    setErr('');
    setMsg('');
    try {
      await apiFetch('/api/auth/users', { method: 'POST', body: JSON.stringify(userForm) });
      setUserForm({ full_name: '', email: '', password: '', role: 'Pharmacy Staff' });
      setMsg('Added hospital staff account.');
      await load();
    } catch (e: any) {
      setErr(e.message);
    }
  };

  const handleResetDemo = async () => {
    setErr('');
    setMsg('');
    try {
      const res = await apiFetch<{ message: string }>('/api/settings/demo-reset', { method: 'POST' });
      setMsg(res.message);
      await refreshUser();
    } catch (e: any) {
      setErr(e.message);
    }
  };

  if (!settingsData) return <div className="p-8 text-center text-xs text-slate-500">Loading settings...</div>;

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold text-slate-900">Hospital & System Settings</h2>
        <p className="text-xs text-slate-500">Hospital profile, role-based staff accounts, database mode & demo data controls</p>
      </div>

      {msg && <div className="p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-xs text-emerald-700">{msg}</div>}
      {err && <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-xs text-red-700">{err}</div>}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <form onSubmit={handleSaveHospital} className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-3">
          <h3 className="text-sm font-bold text-slate-900">Hospital Profile (DEMO DATA)</h3>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Hospital Name</label>
            <input
              value={hospForm.name}
              onChange={(e) => setHospForm({ ...hospForm, name: e.target.value })}
              disabled={user?.role !== 'Hospital Admin'}
              className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm disabled:bg-slate-50"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Address</label>
            <input
              value={hospForm.address}
              onChange={(e) => setHospForm({ ...hospForm, address: e.target.value })}
              disabled={user?.role !== 'Hospital Admin'}
              className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm disabled:bg-slate-50"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Bed Capacity</label>
            <input
              type="number"
              value={hospForm.bed_capacity}
              onChange={(e) => setHospForm({ ...hospForm, bed_capacity: e.target.value })}
              disabled={user?.role !== 'Hospital Admin'}
              className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm disabled:bg-slate-50"
            />
          </div>
          {user?.role === 'Hospital Admin' && (
            <button type="submit" className="px-4 py-2 rounded-lg bg-teal-600 text-white text-xs font-semibold">
              Save Hospital Settings
            </button>
          )}
        </form>

        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-3">
          <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
            <Database className="w-4 h-4 text-teal-600" /> Database & Geospatial Engine Status
          </h3>
          <div className="p-3 rounded-lg bg-slate-50 border border-slate-200 text-xs space-y-1">
            <div><strong>Engine:</strong> {settingsData.database_mode.engine}</div>
            <div><strong>Geospatial:</strong> {settingsData.database_mode.geospatial_engine}</div>
            <div className="text-slate-600">{settingsData.database_mode.note}</div>
          </div>

          {user?.role === 'Hospital Admin' && (
            <button
              onClick={handleResetDemo}
              className="px-4 py-2 rounded-lg bg-navy-900 hover:bg-navy-800 text-white text-xs font-semibold inline-flex items-center gap-2"
            >
              <RefreshCw className="w-3.5 h-3.5" /> Reset Chennai Demo Dataset (Scenarios A–F)
            </button>
          )}
        </div>
      </div>

      {user?.role === 'Hospital Admin' && (
        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-4">
          <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
            <UserPlus className="w-4 h-4 text-teal-600" /> Hospital Staff Accounts
          </h3>
          <form onSubmit={handleAddUser} className="grid grid-cols-1 md:grid-cols-5 gap-2">
            <input
              placeholder="Full Name"
              required
              value={userForm.full_name}
              onChange={(e) => setUserForm({ ...userForm, full_name: e.target.value })}
              className="px-3 py-2 border border-slate-300 rounded-lg text-xs"
            />
            <input
              placeholder="Email"
              type="email"
              required
              value={userForm.email}
              onChange={(e) => setUserForm({ ...userForm, email: e.target.value })}
              className="px-3 py-2 border border-slate-300 rounded-lg text-xs"
            />
            <input
              placeholder="Password"
              type="password"
              required
              value={userForm.password}
              onChange={(e) => setUserForm({ ...userForm, password: e.target.value })}
              className="px-3 py-2 border border-slate-300 rounded-lg text-xs"
            />
            <select
              value={userForm.role}
              onChange={(e) => setUserForm({ ...userForm, role: e.target.value })}
              className="px-3 py-2 border border-slate-300 rounded-lg text-xs bg-white"
            >
              <option value="Hospital Admin">Hospital Admin</option>
              <option value="Pharmacy Staff">Pharmacy Staff</option>
              <option value="Inventory Manager">Inventory Manager</option>
            </select>
            <button type="submit" className="px-3 py-2 rounded-lg bg-teal-600 text-white text-xs font-semibold">
              Add Staff User
            </button>
          </form>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 text-slate-600 uppercase">
                <tr>
                  <th className="px-3 py-2">Name</th>
                  <th className="px-3 py-2">Email</th>
                  <th className="px-3 py-2">Role</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {users.map((u) => (
                  <tr key={u.id}>
                    <td className="px-3 py-2 font-semibold">{u.full_name}</td>
                    <td className="px-3 py-2">{u.email}</td>
                    <td className="px-3 py-2"><StatusBadge status={u.role} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
};
