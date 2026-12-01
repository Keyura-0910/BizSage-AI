import React, { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import api from '../services/api'
import { useBusiness } from '../context/BusinessContext'
import { useLanguage } from '../context/LanguageContext'
import PageHeader from '../components/PageHeader'
import LanguageSelector from '../components/LanguageSelector'
import toast from 'react-hot-toast'

export default function BusinessSetup() {
  const { businesses, refreshBusinesses, selectBusiness } = useBusiness()
  const { language, setLanguage, t } = useLanguage()
  const bs = t.pages.setup
  const navigate = useNavigate()
  const [name, setName] = useState('')
  const [type, setType] = useState('grocery')
  const [currency, setCurrency] = useState('INR')
  const [location, setLocation] = useState('')
  const [loading, setLoading] = useState(false)
  const [demoLoading, setDemoLoading] = useState(false)

  const handleCreate = async (e) => {
    e.preventDefault()
    setLoading(true)
    try {
      const res = await api.post('/businesses', {
        business_name: name,
        business_type: type,
        currency,
        location: location || null,
      })
      await refreshBusinesses()
      selectBusiness(res.data)
      toast.success(`Workspace "${res.data.business_name}" created!`)
      navigate('/app/receipts')
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to create business')
    } finally {
      setLoading(false)
    }
  }

  const handleLoadDemo = async (bizId, demoType) => {
    setDemoLoading(true)
    try {
      const res = await api.post(`/businesses/${bizId}/load-demo?demo_type=${demoType}`)
      toast.success(res.data.message || 'Demo data loaded!')
      navigate('/app/dashboard')
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to load demo data')
    } finally {
      setDemoLoading(false)
    }
  }

  return (
    <div className="max-w-3xl space-y-6">
      <PageHeader
        title={bs.title}
        subtitle={bs.subtitle}
        actions={<LanguageSelector value={language} onChange={setLanguage} />}
      />

      <div className="card">
        <h2 className="text-base font-bold text-slate-900 mb-4">Create New Business</h2>
        <form onSubmit={handleCreate} className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div className="sm:col-span-2">
            <label className="block text-xs font-semibold text-slate-700 mb-1">Business Name</label>
            <input
              type="text"
              required
              className="input-field"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g., FreshMart Superstore"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Business Type</label>
            <select className="input-field" value={type} onChange={(e) => setType(e.target.value)}>
              <option value="grocery">Grocery / Kirana</option>
              <option value="retail">Retail Store</option>
              <option value="clothing">Clothing / Apparel</option>
              <option value="restaurant">Restaurant / Cafe</option>
              <option value="other">Other</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Currency</label>
            <select className="input-field" value={currency} onChange={(e) => setCurrency(e.target.value)}>
              <option value="INR">INR (₹)</option>
              <option value="USD">USD ($)</option>
              <option value="EUR">EUR (€)</option>
              <option value="GBP">GBP (£)</option>
            </select>
          </div>
          <div className="sm:col-span-2">
            <label className="block text-xs font-semibold text-slate-700 mb-1">Location (Optional)</label>
            <input
              type="text"
              className="input-field"
              value={location}
              onChange={(e) => setLocation(e.target.value)}
              placeholder="Pune, India"
            />
          </div>
          <div className="sm:col-span-2">
            <button type="submit" disabled={loading} className="btn-primary">
              {loading ? 'Creating...' : 'Create Workspace'}
            </button>
          </div>
        </form>
      </div>

      {businesses.length > 0 && (
        <div className="card space-y-3">
          <h2 className="text-base font-bold text-slate-900">Your Workspaces</h2>
          {businesses.map((b) => (
            <div key={b.id} className="flex flex-wrap items-center justify-between gap-3 p-3.5 rounded-xl border border-slate-200 bg-slate-50/50">
              <div>
                <p className="font-bold text-sm text-slate-900">{b.business_name}</p>
                <p className="text-xs text-slate-500 capitalize">{b.business_type} • {b.currency}</p>
              </div>
              <div className="flex flex-wrap gap-2">
                <button
                  onClick={() => handleLoadDemo(b.id, 'grocery')}
                  disabled={demoLoading}
                  className="btn-secondary text-xs py-1.5 px-3"
                >
                  Load Grocery Demo
                </button>
                <button
                  onClick={() => handleLoadDemo(b.id, 'clothing')}
                  disabled={demoLoading}
                  className="btn-secondary text-xs py-1.5 px-3"
                >
                  Load Clothing Demo
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
