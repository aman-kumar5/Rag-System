import { useState } from 'react';
import { Outlet, NavLink, useLocation } from 'react-router-dom';
import { Scale, MessageSquare, FileText, Info, Sliders, Menu, X } from 'lucide-react';

export function Layout() {
  const location = useLocation();
  const [mobileOpen, setMobileOpen] = useState(false);

  const navItems = [
    { path: '/chat', label: 'Legal Assistant', icon: MessageSquare, matchPaths: ['/chat', '/'] },
    { path: '/upload', label: 'Document Analysis', icon: FileText, matchPaths: ['/upload', '/risk'] },
    { path: '/simulator', label: 'Clause Simulator', icon: Sliders, matchPaths: ['/simulator'] },
    { path: '/about', label: 'About', icon: Info, matchPaths: ['/about'] },
  ];

  return (
    <div className="flex flex-col md:flex-row h-screen w-full bg-[#FAF8F5] text-slate-800 font-sans overflow-hidden">
      {/* Mobile Top Header */}
      <header className="md:hidden flex items-center justify-between p-4 bg-[#0A101D] text-white border-b border-slate-800 shrink-0 z-30">
        <div className="flex items-center gap-2.5">
          <div className="h-8 w-8 rounded-lg bg-gradient-to-br from-[#C09858] to-[#8C6D3B] flex items-center justify-center text-white shadow-2xs">
            <Scale className="h-5 w-5" />
          </div>
          <div>
            <h1 className="text-base font-bold font-serif-legal tracking-wide">LawLens</h1>
            <p className="text-[9px] text-slate-400">AI Legal Intelligence</p>
          </div>
        </div>
        <button
          onClick={() => setMobileOpen(!mobileOpen)}
          className="p-2 rounded-lg bg-slate-800 text-slate-300 hover:text-white cursor-pointer"
        >
          {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
        </button>
      </header>

      {/* Sidebar (Desktop & Mobile Drawer) */}
      <aside
        className={`fixed md:static inset-y-0 left-0 z-40 w-64 bg-[#0A101D] text-slate-300 flex flex-col shrink-0 select-none justify-between border-r border-slate-800/60 transform transition-transform duration-200 ease-in-out ${
          mobileOpen ? 'translate-x-0' : '-translate-x-full md:translate-x-0'
        }`}
      >
        <div>
          {/* Brand Logo Header (Desktop) */}
          <div className="p-6 hidden md:flex items-center gap-3 border-b border-slate-800/40">
            <div className="h-10 w-10 rounded-xl bg-gradient-to-br from-[#C09858] to-[#8C6D3B] flex items-center justify-center text-white shadow-sm">
              <Scale className="h-6 w-6" />
            </div>
            <div>
              <h1 className="text-xl font-bold font-serif-legal text-white tracking-wide">LawLens</h1>
              <p className="text-[11px] text-slate-400 font-medium">AI Legal Intelligence</p>
            </div>
          </div>

          {/* Navigation Links */}
          <nav className="px-3 py-6 space-y-1.5">
            {navItems.map((item) => {
              const Icon = item.icon;
              const isActive = item.matchPaths
                ? item.matchPaths.some(p => p === '/' ? location.pathname === '/' || location.pathname === '/chat' : location.pathname.startsWith(p))
                : false;

              return (
                <NavLink
                  key={item.label}
                  to={item.path}
                  onClick={() => setMobileOpen(false)}
                  className={`flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-xs font-medium transition-all ${
                    isActive
                      ? 'bg-[#1C2536] text-[#E2D5B7] border border-[#8C6D3B]/70 shadow-sm font-semibold'
                      : 'text-slate-400 hover:bg-slate-800/50 hover:text-slate-200'
                  }`}
                >
                  <Icon className={`h-4.5 w-4.5 ${isActive ? 'text-[#C09858]' : 'text-slate-400'}`} />
                  <span>{item.label}</span>
                </NavLink>
              );
            })}
          </nav>
        </div>

        {/* Bottom Sidebar Card */}
        <div className="p-4 m-3 rounded-xl bg-gradient-to-b from-[#131C35] to-[#0A1021] border border-[#C09858]/30 relative overflow-hidden group">
          <div className="absolute right-0 bottom-0 opacity-20 pointer-events-none transform translate-x-2 translate-y-2">
            <svg width="140" height="90" viewBox="0 0 100 80" fill="currentColor" className="text-amber-200">
              <path d="M50 0L0 25h100L50 0zm-40 30v40h10V30H10zm20 0v40h10V30H30zm20 0v40h10V30H50zm20 0v40h10V30H70zm20 0v40h10V30H90zM0 75v5h100v-5H0z"/>
            </svg>
          </div>
          <p className="text-[11px] text-slate-300 font-medium leading-relaxed relative z-10">
            Grounded in Indian Law (BNS 2023), BSA, BNSS & Supreme Court Precedents.
          </p>
        </div>
      </aside>

      {/* Backdrop for mobile menu */}
      {mobileOpen && (
        <div
          className="fixed inset-0 bg-black/60 z-30 md:hidden"
          onClick={() => setMobileOpen(false)}
        />
      )}

      {/* Main Content Area */}
      <main className="flex-1 min-h-0 overflow-y-auto bg-[#FAF8F5] p-4 sm:p-6 lg:p-8">
        <Outlet />
      </main>
    </div>
  );
}
