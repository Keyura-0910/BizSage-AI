import React from 'react'
import { NavLink, useNavigate } from 'react-router-dom'
import {
  LayoutDashboard, Upload, Receipt, ArrowLeftRight, Package, PackagePlus,
  Wallet, Sparkles, TrendingUp, FlaskConical, MessageSquare, Megaphone, Share2,
  FileText, Settings, Store, X, ChevronRight
} from 'lucide-react'
import { useBusiness } from '../context/BusinessContext'
import { useLanguage } from '../context/LanguageContext'
import LanguageSelector from './LanguageSelector'

const NAV_GROUPS = [
  {
    title: 'Operations',
    items: [
      { to: '/app/dashboard',    icon: LayoutDashboard, label: 'Dashboard' },
      { to: '/app/receipts',     icon: Receipt,         label: 'Receipt OCR', badge: 'AI' },
      { to: '/app/data-input',   icon: Upload,          label: 'CSV & NLP Input' },
      { to: '/app/transactions', icon: ArrowLeftRight,  label: 'Transactions' },
      { to: '/app/purchases',    icon: PackagePlus,     label: 'Purchases' },
      { to: '/app/products',     icon: Package,         label: 'Inventory & Stock' },
      { to: '/app/expenses',     icon: Wallet,          label: 'Expenses' },
    ],
  },
  {
    title: 'AI Intelligence',
    items: [
      { to: '/app/ai-insights',       icon: Sparkles,        label: 'AI Insights' },
      { to: '/app/campaign-planner',  icon: Megaphone,       label: 'Campaign Planner', badge: 'New' },
      { to: '/app/social-generator',  icon: Share2,          label: 'Social Content', badge: 'New' },
      { to: '/app/forecast',          icon: TrendingUp,      label: 'Sales Forecast' },
      { to: '/app/whatif',            icon: FlaskConical,    label: 'What-If Simulator' },
      { to: '/app/ask-ai',            icon: MessageSquare,   label: 'Ask Assistant' },
    ],
  },
  {
    title: 'Workspace',
    items: [
      { to: '/app/reports',      icon: FileText,        label: 'Reports' },
      { to: '/app/settings',     icon: Settings,        label: 'Settings' },
    ],
  },
]

export default function Sidebar({ open, onClose }) {
  const { activeBusiness, businesses, selectBusiness } = useBusiness()
  const { language, setLanguage, t } = useLanguage()
  const navigate = useNavigate()

  return (
    <>
      {open && (
        <div
          className="fixed inset-0 bg-slate-900/40 z-30 lg:hidden"
          onClick={onClose}
        />
      )}

      <aside
        className={`
          fixed lg:static inset-y-0 left-0 z-40
          flex flex-col w-64 bg-white border-r border-slate-200/80
          shadow-subtle transition-transform duration-200 ease-in-out
          ${open ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'}
        `}
      >
        <div className="flex items-center justify-between px-5 py-4 border-b border-slate-100">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-xl bg-gradient-to-tr from-primary-700 to-primary-500 flex items-center justify-center shadow-sm">
              <Store size={18} className="text-white" />
            </div>
            <div>
              <span className="font-bold text-slate-900 text-sm tracking-tight block">BizSage AI</span>
              <p className="text-[11px] text-slate-400 font-medium">Smart Business Intelligence</p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="lg:hidden p-1 rounded-lg text-slate-400 hover:text-slate-600 hover:bg-slate-100"
          >
            <X size={18} />
          </button>
        </div>

        <div className="p-3 border-b border-slate-100 bg-slate-50/50">
          <p className="px-1 text-[10px] font-bold text-slate-400 uppercase tracking-wider mb-1.5">
            {t.nav.activeBusiness}
          </p>
          {activeBusiness ? (
            <div className="bg-white rounded-xl p-2.5 border border-slate-200/80">
              <div className="flex items-center gap-2.5 min-w-0">
                <div className="w-8 h-8 rounded-lg bg-primary-600 flex items-center justify-center text-white text-xs font-bold shrink-0">
                  {activeBusiness.business_name?.[0]?.toUpperCase() || 'B'}
                </div>
                <div className="min-w-0">
                  <p className="text-xs font-bold text-slate-800 truncate">
                    {activeBusiness.business_name}
                  </p>
                  <p className="text-[11px] text-slate-500 capitalize">
                    {activeBusiness.business_type} • {activeBusiness.currency || 'INR'}
                  </p>
                </div>
              </div>
              {businesses.length > 1 && (
                <select
                  className="mt-2 w-full text-[11px] font-medium border border-slate-200 rounded-lg px-2 py-1 bg-slate-50 text-slate-700"
                  value={activeBusiness.id}
                  onChange={(e) => {
                    const b = businesses.find((x) => x.id === Number(e.target.value))
                    if (b) selectBusiness(b)
                  }}
                >
                  {businesses.map((b) => (
                    <option key={b.id} value={b.id}>{b.business_name}</option>
                  ))}
                </select>
              )}
            </div>
          ) : (
            <button
              onClick={() => navigate('/app/setup')}
              className="w-full px-3 py-2 rounded-xl border-2 border-dashed border-slate-200 text-slate-600 hover:border-primary-400 hover:text-primary-600 text-xs font-semibold"
            >
              + Create Business
            </button>
          )}
        </div>

        <nav className="flex-1 overflow-y-auto px-3 py-3 space-y-4">
          {NAV_GROUPS.map((group) => (
            <div key={group.title}>
              <p className="px-3 text-[10px] font-bold text-slate-400 uppercase tracking-wider mb-1.5">
                {t.nav.groups[group.title] || group.title}
              </p>
              <div className="space-y-0.5">
                {group.items.map((item) => (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    onClick={() => { if (window.innerWidth < 1024) onClose() }}
                    className={({ isActive }) => `sidebar-link ${isActive ? 'active' : ''}`}
                  >
                    <item.icon size={17} />
                    <span className="flex-1 truncate">{t.nav.items[item.to] || item.label}</span>
                    {item.badge && (
                      <span className="px-1.5 py-0.5 rounded text-[9px] font-bold bg-primary-100 text-primary-700">
                        {item.badge}
                      </span>
                    )}
                  </NavLink>
                ))}
              </div>
            </div>
          ))}
        </nav>

        <div className="p-3 border-t border-slate-100 space-y-2">
          <div className="flex items-center justify-between px-1">
            <LanguageSelector value={language} onChange={setLanguage} className="w-full justify-between" />
          </div>
          <button
            onClick={() => navigate('/app/setup')}
            className="w-full flex items-center justify-between p-2 rounded-xl bg-slate-50 hover:bg-slate-100 text-xs font-medium text-slate-700"
          >
            <span>{t.nav.manageWorkspaces}</span>
            <ChevronRight size={14} />
          </button>
        </div>
      </aside>
    </>
  )
}
