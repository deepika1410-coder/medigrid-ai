import React, { useState } from 'react';
import { NavLink, useNavigate } from 'react-router-dom';
import {
  Activity,
  ArrowLeftRight,
  BarChart3,
  Bell,
  BrainCircuit,
  ClipboardList,
  LogOut,
  MapPin,
  Menu,
  Package,
  Search,
  Settings,
  ShoppingCart,
  X,
} from 'lucide-react';
import { useAuth } from '../AuthContext';

const navItems = [
  { to: '/overview', label: 'Overview', icon: Activity },
  { to: '/network', label: 'Hospital Network', icon: MapPin },
  { to: '/inventory', label: 'Medicine Inventory', icon: Package },
  { to: '/requests', label: 'Medicine Requests', icon: ClipboardList },
  { to: '/intelligence', label: 'AI Intelligence Centre', icon: BrainCircuit },
  { to: '/redistribution', label: 'Redistribution Centre', icon: ArrowLeftRight },
  { to: '/procurement', label: 'Procurement', icon: ShoppingCart },
  { to: '/notifications', label: 'Notifications', icon: Bell },
  { to: '/reports', label: 'Reports', icon: BarChart3 },
  { to: '/settings', label: 'Settings', icon: Settings },
];

export const Layout: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { user, logout, unreadCount } = useAuth();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [globalSearch, setGlobalSearch] = useState('');
  const navigate = useNavigate();

  const handleGlobalSearch = (e: React.FormEvent) => {
    e.preventDefault();
    if (globalSearch.trim()) {
      navigate(`/inventory?search=${encodeURIComponent(globalSearch.trim())}`);
    }
  };

  const todayFormatted = new Date().toLocaleDateString('en-IN', {
    weekday: 'short',
    day: '2-digit',
    month: 'short',
    year: 'numeric',
  });

  const SidebarContent = () => (
    <div className="flex flex-col h-full bg-navy-950 text-slate-200 w-64">
      <div className="flex items-center justify-between px-5 py-4 border-b border-navy-800">
        <div className="flex items-center gap-2.5">
          <div className="w-8 h-8 rounded-lg bg-teal-500 flex items-center justify-center text-white font-bold text-sm shadow">
            MG
          </div>
          <div>
            <div className="font-bold text-white tracking-tight leading-tight">MediGrid AI</div>
            <div className="text-[10px] text-teal-400 uppercase tracking-wider font-medium">
              Supply Intelligence
            </div>
          </div>
        </div>
        <button
          onClick={() => setSidebarOpen(false)}
          className="lg:hidden text-slate-400 hover:text-white"
          aria-label="Close sidebar"
        >
          <X className="w-5 h-5" />
        </button>
      </div>

      <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto">
        {navItems.map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.to}
              to={item.to}
              onClick={() => setSidebarOpen(false)}
              className={({ isActive }) =>
                `flex items-center justify-between px-3 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                  isActive
                    ? 'bg-teal-600/20 text-teal-300 border border-teal-500/30'
                    : 'text-slate-300 hover:bg-navy-800 hover:text-white'
                }`
              }
            >
              <span className="flex items-center gap-3">
                <Icon className="w-4 h-4 shrink-0" />
                <span>{item.label}</span>
              </span>
              {item.to === '/notifications' && unreadCount > 0 && (
                <span className="px-1.5 py-0.5 text-[11px] font-semibold bg-red-500 text-white rounded-full">
                  {unreadCount}
                </span>
              )}
            </NavLink>
          );
        })}
      </nav>

      <div className="p-4 border-t border-navy-800 text-xs text-slate-400 space-y-2">
        <div className="px-2 py-1.5 rounded bg-navy-900 border border-navy-800">
          <div className="text-[10px] uppercase tracking-wider text-teal-400 font-semibold">Environment</div>
          <div className="text-slate-300 mt-0.5">Simulated Chennai Network (DEMO DATA)</div>
        </div>
        <button
          onClick={logout}
          className="w-full flex items-center justify-center gap-2 px-3 py-2 rounded-lg bg-navy-800 hover:bg-red-900/40 text-slate-200 hover:text-red-200 transition-colors font-medium"
        >
          <LogOut className="w-4 h-4" />
          Sign Out
        </button>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen flex bg-[#f4f6f9]">
      {/* Desktop sidebar */}
      <aside className="hidden lg:block shrink-0">
        <div className="sticky top-0 h-screen">
          <SidebarContent />
        </div>
      </aside>

      {/* Mobile drawer */}
      {sidebarOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div className="fixed inset-0 bg-slate-900/60" onClick={() => setSidebarOpen(false)} />
          <div className="relative z-10">
            <SidebarContent />
          </div>
        </div>
      )}

      {/* Main workspace */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="sticky top-0 z-30 bg-white border-b border-slate-200 px-4 lg:px-6 py-3">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-3">
              <button
                onClick={() => setSidebarOpen(true)}
                className="lg:hidden p-2 rounded-lg border border-slate-200 text-slate-600 hover:bg-slate-50"
                aria-label="Open menu"
              >
                <Menu className="w-5 h-5" />
              </button>
              <div>
                <div className="flex items-center gap-2">
                  <h1 className="text-sm lg:text-base font-semibold text-slate-900 truncate max-w-[260px] sm:max-w-md">
                    {user?.hospital?.name || 'MediGrid Hospital'}
                  </h1>
                  <span className="hidden sm:inline-flex px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide rounded bg-cyan-50 text-cyan-700 border border-cyan-200">
                    DEMO DATA
                  </span>
                </div>
                <p className="text-xs text-slate-500">
                  {user?.hospital?.code} • {user?.hospital?.city}, {user?.hospital?.state} • H3: {user?.hospital?.h3_index}
                </p>
              </div>
            </div>

            <div className="flex items-center gap-3 flex-1 justify-end max-w-xl">
              <form onSubmit={handleGlobalSearch} className="hidden md:flex items-center relative flex-1 max-w-xs">
                <Search className="w-4 h-4 text-slate-400 absolute left-3" />
                <input
                  type="text"
                  value={globalSearch}
                  onChange={(e) => setGlobalSearch(e.target.value)}
                  placeholder="Search medicine inventory..."
                  className="w-full pl-9 pr-3 py-1.5 text-sm rounded-lg border border-slate-200 bg-slate-50 focus:bg-white focus:outline-none focus:ring-2 focus:ring-teal-500"
                />
              </form>

              <button
                onClick={() => navigate('/notifications')}
                className="relative p-2 rounded-lg border border-slate-200 text-slate-600 hover:bg-slate-50"
                title="Notifications"
              >
                <Bell className="w-4 h-4" />
                {unreadCount > 0 && (
                  <span className="absolute -top-1 -right-1 px-1.5 min-w-[18px] h-[18px] flex items-center justify-center text-[10px] font-bold bg-red-600 text-white rounded-full">
                    {unreadCount}
                  </span>
                )}
              </button>

              <div className="hidden sm:block text-right border-l border-slate-200 pl-3">
                <div className="text-xs font-semibold text-slate-800">{user?.full_name}</div>
                <div className="text-[11px] text-teal-700 font-medium">{user?.role}</div>
              </div>

              <div className="hidden xl:block text-xs text-slate-500 border-l border-slate-200 pl-3 whitespace-nowrap">
                {todayFormatted}
              </div>
            </div>
          </div>
        </header>

        <main className="flex-1 p-4 lg:p-6 max-w-[1600px] w-full mx-auto">{children}</main>
      </div>
    </div>
  );
};
