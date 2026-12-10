import { useEffect, useRef, useState } from 'react';
import { NavLink, Outlet, useNavigate } from 'react-router-dom';
import {
  BarChart3, Bell, ChevronDown, ClipboardList, LayoutDashboard,
  LogOut, Menu, Pill, FileText as Prescription, Search, Truck, Users, Boxes,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import api from '../services/api';

const NAV = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/medicines', label: 'Medicines', icon: Pill },
  { to: '/batches', label: 'Batches & Stock', icon: Boxes },
  { to: '/customers', label: 'Customers', icon: Users },
  { to: '/prescriptions', label: 'Prescriptions', icon: Prescription },
  { to: '/orders', label: 'Orders', icon: ClipboardList },
  { to: '/analytics', label: 'Analytics', icon: BarChart3 },
];

export default function Layout() {
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [profileOpen, setProfileOpen] = useState(false);
  const [alerts, setAlerts] = useState(0);
  const [query, setQuery] = useState('');
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const profileRef = useRef(null);

  useEffect(() => {
    api.get('/analytics/dashboard/').then(({ data }) => {
      setAlerts((data.low_stock_medicines || 0) + (data.expired_batches || 0));
    }).catch(() => setAlerts(0));
  }, []);

  useEffect(() => {
    const handler = (e) => {
      if (profileRef.current && !profileRef.current.contains(e.target)) setProfileOpen(false);
    };
    document.addEventListener('mousedown', handler);
    return () => document.removeEventListener('mousedown', handler);
  }, []);

  const handleLogout = async () => {
    await logout();
    navigate('/login');
  };

  const submitSearch = (e) => {
    e.preventDefault();
    if (query.trim()) {
      navigate(`/medicines?search=${encodeURIComponent(query.trim())}`);
      setQuery('');
      setMobileOpen(false);
    }
  };

  const navContent = (
    <>
      <div className="flex items-center gap-2 px-4 py-5 border-b border-emerald-800">
        <div className="bg-emerald-500 rounded-lg p-2 text-white"><Truck size={20} /></div>
        {!collapsed && (
          <div>
            <p className="text-white font-bold leading-tight">MediQuick</p>
            <p className="text-emerald-300 text-xs">Pharmacy Manager</p>
          </div>
        )}
      </div>
      <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto">
        {NAV.map(({ to, label, icon: Icon }) => (
          <NavLink
            key={to}
            to={to}
            end={to === '/'}
            onClick={() => setMobileOpen(false)}
            className={({ isActive }) =>
              `flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition ${
                isActive ? 'bg-emerald-600 text-white' : 'text-emerald-100 hover:bg-emerald-800'
              }`}
            title={label}
          >
            <Icon size={18} className="shrink-0" />
            {!collapsed && <span>{label}</span>}
          </NavLink>
        ))}
      </nav>
      <div className="px-4 py-3 border-t border-emerald-800 text-emerald-300 text-xs hidden md:block">
        {!collapsed && 'Pune · Synthetic academic data'}
      </div>
    </>
  );

  return (
    <div className="min-h-screen flex bg-slate-100">
      <aside className={`hidden md:flex flex-col bg-emerald-900 transition-all ${collapsed ? 'w-20' : 'w-64'} sticky top-0 h-screen`}>
        {navContent}
      </aside>
      {mobileOpen && (
        <aside className="md:hidden fixed inset-y-0 left-0 z-40 w-64 bg-emerald-900 flex flex-col">
          {navContent}
        </aside>
      )}

      <div className="flex-1 flex flex-col min-w-0">
        <header className="sticky top-0 z-30 bg-white border-b border-slate-200 px-4 py-3 flex items-center gap-3">
          <button className="text-slate-600 hover:text-slate-900" onClick={() => { setCollapsed(!collapsed); setMobileOpen(!mobileOpen); }} aria-label="Toggle sidebar">
            <Menu size={22} />
          </button>
          <form onSubmit={submitSearch} className="flex-1 max-w-md relative hidden sm:block">
            <Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
            <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search medicines…" className="input pl-9" />
          </form>
          <div className="ml-auto flex items-center gap-3">
            <button className="relative text-slate-600 hover:text-emerald-700" onClick={() => navigate('/batches?alert=expired')} title="Stock alerts">
              <Bell size={20} />
              {alerts > 0 && (
                <span className="absolute -top-1.5 -right-1.5 bg-red-500 text-white text-[10px] rounded-full px-1.5 py-0.5">{alerts}</span>
              )}
            </button>
            <div className="relative" ref={profileRef}>
              <button className="flex items-center gap-2" onClick={() => setProfileOpen(!profileOpen)}>
                <span className="bg-emerald-600 text-white rounded-full w-9 h-9 flex items-center justify-center font-semibold uppercase">
                  {(user?.username || 'A')[0]}
                </span>
                <span className="hidden lg:block text-left">
                  <span className="block text-sm font-medium text-slate-800">{user?.full_name || user?.username}</span>
                  <span className="block text-xs text-slate-500">{user?.is_superuser ? 'Administrator' : 'Pharmacist'}</span>
                </span>
                <ChevronDown size={16} className="text-slate-500" />
              </button>
              {profileOpen && (
                <div className="absolute right-0 mt-2 w-52 card p-2 z-40">
                  <div className="px-3 py-2 border-b border-slate-100">
                    <p className="text-sm font-medium">{user?.username}</p>
                    <p className="text-xs text-slate-500">{user?.email}</p>
                  </div>
                  <button onClick={handleLogout} className="flex items-center gap-2 w-full px-3 py-2 text-sm text-red-600 hover:bg-red-50 rounded-lg">
                    <LogOut size={16} /> Logout
                  </button>
                </div>
              )}
            </div>
          </div>
        </header>
        <main className="p-4 md:p-6 flex-1">
          <Outlet />
        </main>
        <footer className="px-6 py-3 text-xs text-slate-400 border-t border-slate-200 bg-white">
          MediQuick · Case Study 8 · Synthetic data only — not for real dispensing decisions.
        </footer>
      </div>
    </div>
  );
}
