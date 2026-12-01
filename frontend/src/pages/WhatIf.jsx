import React, { useState } from 'react'
import api from '../services/api'
import { useBusiness } from '../context/BusinessContext'
import { useLanguage } from '../context/LanguageContext'
import NoBusiness from '../components/NoBusiness'
import PageHeader from '../components/PageHeader'
import LanguageSelector from '../components/LanguageSelector'
import toast from 'react-hot-toast'

export default function WhatIf() {
  const { activeBusiness, currencySymbol } = useBusiness()
  const { language, setLanguage, t } = useLanguage()
  const wp = t.pages.whatif
  const [scenarioType, setScenarioType] = useState('price_change')
  const [currentValue, setCurrentValue] = useState(100)
  const [newValue, setNewValue] = useState(110)
  const [result, setResult] = useState(null)
  const [loading, setLoading] = useState(false)

  if (!activeBusiness) return <NoBusiness />

  const runSimulation = async (e) => {
    e.preventDefault()
    setLoading(true)
    try {
      const r = await api.post(`/businesses/${activeBusiness.id}/ai/whatif`, {
        business_id: activeBusiness.id,
        scenario_type: scenarioType,
        current_value: Number(currentValue),
        new_value: Number(newValue),
        period_days: 30,
        language,
      })
      setResult(r.data)
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Simulation failed')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="space-y-6 max-w-3xl">
      <PageHeader
        title={wp.title}
        subtitle={wp.subtitle}
        actions={<LanguageSelector value={language} onChange={setLanguage} />}
      />

      <form onSubmit={runSimulation} className="card grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div>
          <label className="block text-xs font-semibold text-slate-600 mb-1">Scenario</label>
          <select className="input-field" value={scenarioType} onChange={(e) => setScenarioType(e.target.value)}>
            <option value="price_change">Price Change</option>
            <option value="expense_change">Expense Change</option>
          </select>
        </div>
        <div>
          <label className="block text-xs font-semibold text-slate-600 mb-1">Current Value</label>
          <input type="number" step="0.01" required className="input-field" value={currentValue} onChange={(e) => setCurrentValue(e.target.value)} />
        </div>
        <div>
          <label className="block text-xs font-semibold text-slate-600 mb-1">New Value</label>
          <input type="number" step="0.01" required className="input-field" value={newValue} onChange={(e) => setNewValue(e.target.value)} />
        </div>
        <div className="sm:col-span-3">
          <button type="submit" disabled={loading} className="btn-primary">
            {loading ? 'Simulating...' : wp.runBtn}
          </button>
        </div>
      </form>

      {result && (
        <div className="card space-y-3">
          <p className="text-sm font-semibold text-slate-800">{result.scenario_description}</p>
          <div className="grid grid-cols-3 gap-4 text-sm">
            <div>
              <p className="text-xs text-slate-500">Current Baseline</p>
              <p className="font-bold">{currencySymbol}{Number(result.estimated_current).toLocaleString()}</p>
            </div>
            <div>
              <p className="text-xs text-slate-500">Projected New</p>
              <p className="font-bold">{currencySymbol}{Number(result.estimated_new).toLocaleString()}</p>
            </div>
            <div>
              <p className="text-xs text-slate-500">Estimated Change</p>
              <p className="font-bold">{result.estimated_change_pct}%</p>
            </div>
          </div>
          <p className="text-sm text-slate-600 pt-2 border-t border-slate-100">{result.ai_explanation}</p>
        </div>
      )}
    </div>
  )
}
