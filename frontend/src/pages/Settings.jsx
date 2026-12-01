import React, { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { User, Building2, Database, LogOut, Settings as SettingsIcon } from 'lucide-react'
import api from '../services/api'
import { useAuth } from '../context/AuthContext'
import { useBusiness } from '../context/BusinessContext'
import { useLanguage } from '../context/LanguageContext'
import PageHeader from '../components/PageHeader'
import LanguageSelector from '../components/LanguageSelector'

export default function Settings() {
  const { user, logout } = useAuth()
  const { activeBusiness, businesses, selectBusiness } = useBusiness()
  const { language, setLanguage, t } = useLanguage()
  const sp = t.pages.settings
  const navigate = useNavigate()
  const [health, setHealth] = useState(null)

  useEffect(() => {
    api.get('/health').then((r) => setHealth(r.data)).catch(() => {})
  }, [])

  const handleLogout = () => {
    logout()
    navigate('/login')
  }

  return (
    <div className="space-y-6 max-w-3xl">
      <PageHeader
        title={sp.title}
        subtitle={sp.subtitle}
        actions={<LanguageSelector value={language} onChange={setLanguage} />}
      />

      {/* Account Card */}
      <div className="card space-y-3 text-sm">
        <div className="flex items-center justify-between gap-3">
          <h2 className="font-bold text-slate-900 flex items-center gap-2">
            <User size={16} className="text-primary-600" /> {sp.accountCard}
          </h2>
          <button
            type="button"
            onClick={handleLogout}
            className="btn-secondary text-xs py-1.5 px-3 text-rose-600 hover:bg-rose-50"
          >
            <LogOut size={14} /> {sp.signOut}
          </button>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-1">
          <div className="p-3 rounded-xl bg-slate-50 border border-slate-200/80">
            <p className="text-xs text-slate-500">Owner Name</p>
            <p className="font-semibold text-slate-900 mt-0.5">{user?.name || '—'}</p>
          </div>
          <div className="p-3 rounded-xl bg-slate-50 border border-slate-200/80">
            <p className="text-xs text-slate-500">Email Address</p>
            <p className="font-semibold text-slate-900 mt-0.5">{user?.email || '—'}</p>
          </div>
        </div>
      </div>

      {/* Active Business Workspace Card */}
      <div className="card space-y-3 text-sm">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="font-bold text-slate-900 flex items-center gap-2">
            <Building2 size={16} className="text-primary-600" /> {sp.workspaceCard}
          </h2>
          <button
            type="button"
            onClick={() => navigate('/app/setup')}
            className="btn-secondary text-xs py-1.5 px-3"
          >
            <SettingsIcon size={14} /> {t.nav.manageWorkspaces}
          </button>
        </div>

        {activeBusiness ? (
          <div className="space-y-3">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div className="p-3 rounded-xl bg-slate-50 border border-slate-200/80">
                <p className="text-xs text-slate-500">Business Name</p>
                <p className="font-semibold text-slate-900 mt-0.5">{activeBusiness.business_name}</p>
              </div>
              <div className="p-3 rounded-xl bg-slate-50 border border-slate-200/80">
                <p className="text-xs text-slate-500">Business Type</p>
                <p className="font-semibold text-slate-900 capitalize mt-0.5">{activeBusiness.business_type}</p>
              </div>
              <div className="p-3 rounded-xl bg-slate-50 border border-slate-200/80">
                <p className="text-xs text-slate-500">Currency</p>
                <p className="font-semibold text-slate-900 mt-0.5">{activeBusiness.currency || 'INR'}</p>
              </div>
              <div className="p-3 rounded-xl bg-slate-50 border border-slate-200/80">
                <p className="text-xs text-slate-500">Location</p>
                <p className="font-semibold text-slate-900 mt-0.5">{activeBusiness.location || 'Not specified'}</p>
              </div>
            </div>

            {businesses?.length > 1 && (
              <div className="pt-1">
                <label className="text-xs font-semibold text-slate-600 block mb-1">Switch Active Business</label>
                <select
                  className="input-field max-w-xs text-xs"
                  value={activeBusiness.id}
                  onChange={(e) => {
                    const selected = businesses.find((b) => b.id === Number(e.target.value))
                    if (selected) selectBusiness(selected)
                  }}
                >
                  {businesses.map((b) => (
                    <option key={b.id} value={b.id}>{b.business_name}</option>
                  ))}
                </select>
              </div>
            )}
          </div>
        ) : (
          <p className="text-xs text-slate-500">No active business selected yet.</p>
        )}
      </div>

      {/* System Status Card (no AI/model details) */}
      {health && (
        <div className="card space-y-2 text-sm">
          <h2 className="font-bold text-slate-900 flex items-center gap-2">
            <Database size={16} className="text-primary-600" /> {sp.systemCard}
          </h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-1">
            <div className="p-3 rounded-xl bg-slate-50 border border-slate-200/80">
              <p className="text-xs text-slate-500">Service Status</p>
              <p className={`font-semibold mt-0.5 ${health.status === 'ok' ? 'text-emerald-600' : 'text-amber-600'}`}>
                {health.status === 'ok' ? 'Online' : health.status}
              </p>
            </div>
            <div className="p-3 rounded-xl bg-slate-50 border border-slate-200/80">
              <p className="text-xs text-slate-500">Database</p>
              <p className="font-semibold text-slate-900 capitalize mt-0.5">{health.database}</p>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
