import React, { useEffect, useState } from 'react';
import { ShieldCheck, Building2, UserCheck, AlertCircle } from 'lucide-react';
import { apiFetch } from '../api';
import { useAuth } from '../AuthContext';
import { DemoAccount } from '../types';

export const LoginPage: React.FC = () => {
  const { login, refreshUser } = useAuth();
  const [mode, setMode] = useState<'login' | 'register'>('login');
  const [email, setEmail] = useState('admin.adyar@medigrid.demo');
  const [password, setPassword] = useState('medigrid123');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [demoAccounts, setDemoAccounts] = useState<DemoAccount[]>([]);

  // Registration form
  const [regForm, setRegForm] = useState({
    hospital_name: '',
    hospital_code: '',
    address: '',
    city: 'Chennai',
    state: 'Tamil Nadu',
    latitude: '13.0500',
    longitude: '80.2400',
    bed_capacity: '250',
    admin_name: '',
    admin_email: '',
    password: '',
  });

  useEffect(() => {
    apiFetch<{ accounts: DemoAccount[] }>('/api/auth/demo-accounts')
      .then((res) => setDemoAccounts(res.accounts))
      .catch(() => {});
  }, []);

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      await login(email, password);
    } catch (err: any) {
      setError(err.message || 'Login failed');
    } finally {
      setSubmitting(false);
    }
  };

  const handleQuickLogin = async (acctEmail: string) => {
    setEmail(acctEmail);
    setPassword('medigrid123');
    setError('');
    setSubmitting(true);
    try {
      await login(acctEmail, 'medigrid123');
    } catch (err: any) {
      setError(err.message || 'Login failed');
    } finally {
      setSubmitting(false);
    }
  };

  const handleRegister = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      const res = await apiFetch<{ access_token: string }>('/api/auth/register-hospital', {
        method: 'POST',
        body: JSON.stringify({
          ...regForm,
          latitude: parseFloat(regForm.latitude),
          longitude: parseFloat(regForm.longitude),
          bed_capacity: parseInt(regForm.bed_capacity, 10),
        }),
      });
      localStorage.setItem('medigrid_token', res.access_token);
      await refreshUser();
    } catch (err: any) {
      setError(err.message || 'Registration failed');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#0a1628] flex flex-col justify-center py-10 px-4 sm:px-6 lg:px-8">
      <div className="max-w-5xl w-full mx-auto grid grid-cols-1 lg:grid-cols-12 gap-6 items-stretch">
        {/* Left brand & demo accounts panel */}
        <div className="lg:col-span-7 bg-[#0f2038] border border-slate-800 rounded-2xl p-6 sm:p-8 text-slate-200 flex flex-col justify-between">
          <div>
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 rounded-xl bg-teal-500 flex items-center justify-center text-white font-bold text-lg">
                MG
              </div>
              <div>
                <h1 className="text-xl font-bold text-white">MediGrid AI</h1>
                <p className="text-xs text-teal-400">Intelligent Healthcare Inventory & Redistribution Network</p>
              </div>
            </div>

            <div className="mt-6 grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs">
              <div className="bg-navy-950/80 border border-slate-800 rounded-lg p-3">
                <div className="text-teal-400 font-semibold">Expiry-Aware Stock</div>
                <div className="text-slate-400 mt-1">Separates physical stock from usable & projected stock.</div>
              </div>
              <div className="bg-navy-950/80 border border-slate-800 rounded-lg p-3">
                <div className="text-teal-400 font-semibold">H3 + GPS Matching</div>
                <div className="text-slate-400 mt-1">Uber H3 geospatial cells & donor safety-stock protection.</div>
              </div>
              <div className="bg-navy-950/80 border border-slate-800 rounded-lg p-3">
                <div className="text-teal-400 font-semibold">Smart Procurement</div>
                <div className="text-slate-400 mt-1">Prevents unnecessary buying when usable stock suffices.</div>
              </div>
            </div>

            <div className="mt-6">
              <div className="flex items-center justify-between mb-2">
                <h2 className="text-sm font-semibold text-white flex items-center gap-2">
                  <UserCheck className="w-4 h-4 text-teal-400" />
                  Simulated Hospital Demo Accounts (Password: <code className="text-teal-300">medigrid123</code>)
                </h2>
                <span className="text-[11px] px-2 py-0.5 rounded bg-cyan-950 text-cyan-300 border border-cyan-800">
                  DEMO DATA • Chennai
                </span>
              </div>
              <div className="max-h-72 overflow-y-auto space-y-2 pr-1">
                {demoAccounts.map((acct) => (
                  <button
                    key={acct.email}
                    type="button"
                    disabled={submitting}
                    onClick={() => handleQuickLogin(acct.email)}
                    className="w-full text-left px-3.5 py-2.5 rounded-lg bg-navy-950/70 hover:bg-navy-800 border border-slate-800 hover:border-teal-500/50 transition flex items-center justify-between gap-2"
                  >
                    <div>
                      <div className="text-xs font-semibold text-white">{acct.hospital_name}</div>
                      <div className="text-[11px] text-slate-400">
                        {acct.full_name} • <span className="text-teal-300">{acct.email}</span>
                      </div>
                    </div>
                    <span className="shrink-0 px-2 py-0.5 rounded text-[11px] font-medium bg-slate-800 text-slate-200">
                      {acct.role}
                    </span>
                  </button>
                ))}
              </div>
            </div>
          </div>

          <p className="mt-6 text-[11px] text-slate-500">
            Note: All hospital names, coordinates, inventories, and transactions in this workspace are simulated DEMO DATA.
          </p>
        </div>

        {/* Right sign-in / register card */}
        <div className="lg:col-span-5 bg-white rounded-2xl p-6 sm:p-8 shadow-xl flex flex-col justify-center">
          <div className="flex border-b border-slate-200 mb-6">
            <button
              type="button"
              onClick={() => {
                setMode('login');
                setError('');
              }}
              className={`flex-1 pb-3 text-sm font-semibold border-b-2 transition ${
                mode === 'login' ? 'border-teal-600 text-teal-700' : 'border-transparent text-slate-500'
              }`}
            >
              Sign In
            </button>
            <button
              type="button"
              onClick={() => {
                setMode('register');
                setError('');
              }}
              className={`flex-1 pb-3 text-sm font-semibold border-b-2 transition ${
                mode === 'register' ? 'border-teal-600 text-teal-700' : 'border-transparent text-slate-500'
              }`}
            >
              Register Hospital
            </button>
          </div>

          {error && (
            <div className="mb-4 p-3 rounded-lg bg-red-50 border border-red-200 text-red-700 text-xs flex items-start gap-2">
              <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
              <span>{error}</span>
            </div>
          )}

          {mode === 'login' ? (
            <form onSubmit={handleLogin} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Hospital Email</label>
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm focus:outline-none focus:ring-2 focus:ring-teal-500"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Password</label>
                <input
                  type="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm focus:outline-none focus:ring-2 focus:ring-teal-500"
                />
              </div>
              <button
                type="submit"
                disabled={submitting}
                className="w-full py-2.5 rounded-lg bg-teal-600 hover:bg-teal-700 text-white font-semibold text-sm transition flex items-center justify-center gap-2 disabled:opacity-60"
              >
                <ShieldCheck className="w-4 h-4" />
                {submitting ? 'Signing in...' : 'Sign In to MediGrid AI'}
              </button>
            </form>
          ) : (
            <form onSubmit={handleRegister} className="space-y-3">
              <div className="grid grid-cols-2 gap-2">
                <input
                  placeholder="Hospital Name"
                  required
                  value={regForm.hospital_name}
                  onChange={(e) => setRegForm({ ...regForm, hospital_name: e.target.value })}
                  className="col-span-2 px-3 py-2 rounded-lg border border-slate-300 text-xs"
                />
                <input
                  placeholder="Code (e.g. HOSP-K)"
                  required
                  value={regForm.hospital_code}
                  onChange={(e) => setRegForm({ ...regForm, hospital_code: e.target.value })}
                  className="px-3 py-2 rounded-lg border border-slate-300 text-xs"
                />
                <input
                  placeholder="Bed Capacity"
                  type="number"
                  required
                  value={regForm.bed_capacity}
                  onChange={(e) => setRegForm({ ...regForm, bed_capacity: e.target.value })}
                  className="px-3 py-2 rounded-lg border border-slate-300 text-xs"
                />
                <input
                  placeholder="Address"
                  required
                  value={regForm.address}
                  onChange={(e) => setRegForm({ ...regForm, address: e.target.value })}
                  className="col-span-2 px-3 py-2 rounded-lg border border-slate-300 text-xs"
                />
                <input
                  placeholder="Latitude"
                  type="number"
                  step="any"
                  required
                  value={regForm.latitude}
                  onChange={(e) => setRegForm({ ...regForm, latitude: e.target.value })}
                  className="px-3 py-2 rounded-lg border border-slate-300 text-xs"
                />
                <input
                  placeholder="Longitude"
                  type="number"
                  step="any"
                  required
                  value={regForm.longitude}
                  onChange={(e) => setRegForm({ ...regForm, longitude: e.target.value })}
                  className="px-3 py-2 rounded-lg border border-slate-300 text-xs"
                />
                <input
                  placeholder="Admin Full Name"
                  required
                  value={regForm.admin_name}
                  onChange={(e) => setRegForm({ ...regForm, admin_name: e.target.value })}
                  className="col-span-2 px-3 py-2 rounded-lg border border-slate-300 text-xs"
                />
                <input
                  placeholder="Admin Email"
                  type="email"
                  required
                  value={regForm.admin_email}
                  onChange={(e) => setRegForm({ ...regForm, admin_email: e.target.value })}
                  className="col-span-2 px-3 py-2 rounded-lg border border-slate-300 text-xs"
                />
                <input
                  placeholder="Password (min 6 chars)"
                  type="password"
                  required
                  value={regForm.password}
                  onChange={(e) => setRegForm({ ...regForm, password: e.target.value })}
                  className="col-span-2 px-3 py-2 rounded-lg border border-slate-300 text-xs"
                />
              </div>
              <button
                type="submit"
                disabled={submitting}
                className="w-full py-2.5 rounded-lg bg-teal-600 hover:bg-teal-700 text-white font-semibold text-sm transition flex items-center justify-center gap-2"
              >
                <Building2 className="w-4 h-4" />
                {submitting ? 'Registering...' : 'Register Demo Hospital'}
              </button>
            </form>
          )}
        </div>
      </div>
    </div>
  );
};
