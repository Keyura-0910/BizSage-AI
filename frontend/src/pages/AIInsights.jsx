import React, { useState, useEffect, useCallback } from 'react'
import { Sparkles, RefreshCw, AlertCircle, CheckCircle2 } from 'lucide-react'
import api from '../services/api'
import { useBusiness } from '../context/BusinessContext'
import NoBusiness from '../components/NoBusiness'
import PageHeader from '../components/PageHeader'
import LoadingSpinner from '../components/LoadingSpinner'
import LanguageSelector from '../components/LanguageSelector'
import toast from 'react-hot-toast'

export default function AIInsights() {
  const { activeBusiness } = useBusiness()
  const [data, setData] = useState(null)
  const [language, setLanguage] = useState('English')
  const [loading, setLoading] = useState(true)

  const bizId = activeBusiness?.id

  const load = useCallback(async () => {
    if (!bizId) return
    setLoading(true)
    try {
      const r = await api.get(`/businesses/${bizId}/ai/insights`, { params: { language } })
      setData(r.data.insights)
    } catch {
      toast.error('Failed to load AI insights')
    } finally {
      setLoading(false)
    }
  }, [bizId, language])

  useEffect(() => { load() }, [load])
  if (!activeBusiness) return <NoBusiness />

  return (
    <div className="space-y-6">
      <PageHeader
        title="AI Operational Insights"
        subtitle="Prioritized issues, recommendations, and action plan grounded in live metrics."
        actions={
          <div className="flex items-center gap-2">
            <LanguageSelector value={language} onChange={setLanguage} />
            <button onClick={load} className="btn-secondary"><RefreshCw size={15} /> Regenerate</button>
          </div>
        }
      />

      {loading ? <LoadingSpinner label="Generating insights..." /> : data && (
        <div className="space-y-5">
          <div className="card">
            <h2 className="text-sm font-bold text-slate-900 flex items-center gap-2 mb-2">
              <Sparkles size={16} className="text-primary-600" /> Executive Summary
            </h2>
            <p className="text-sm text-slate-700 whitespace-pre-line">{data.summary}</p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
            <div className="card space-y-2">
              <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                <AlertCircle size={16} className="text-amber-500" /> Key Issues
              </h3>
              <ul className="space-y-1.5 text-sm text-slate-700">
                {(data.key_problems || []).map((p, i) => <li key={i}>• {p}</li>)}
              </ul>
            </div>
            <div className="card space-y-2">
              <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                <CheckCircle2 size={16} className="text-emerald-600" /> Recommendations
              </h3>
              <ul className="space-y-1.5 text-sm text-slate-700">
                {(data.recommendations || []).map((r, i) => <li key={i}>• {r}</li>)}
              </ul>
            </div>
          </div>

          <div className="card space-y-3">
            <h3 className="text-sm font-bold text-slate-900">Action Plan</h3>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              {(data.action_plan || []).map((a, i) => (
                <div key={i} className="p-3.5 rounded-xl border border-slate-200 bg-slate-50/50 space-y-1 text-xs">
                  <span className={`px-2 py-0.5 rounded font-bold ${
                    a.priority === 'HIGH' ? 'bg-rose-100 text-rose-700' :
                    a.priority === 'MEDIUM' ? 'bg-amber-100 text-amber-800' : 'bg-emerald-100 text-emerald-700'
                  }`}>{a.priority}</span>
                  <p className="font-bold text-slate-900 pt-1">{a.action}</p>
                  <p className="text-slate-600">{a.issue}</p>
                  <p className="text-slate-400">{a.reason}</p>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
