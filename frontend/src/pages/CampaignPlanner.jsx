import React, { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { Megaphone, AlertTriangle, CheckCircle2, Share2, Sparkles } from 'lucide-react'
import api from '../services/api'
import { useBusiness } from '../context/BusinessContext'
import NoBusiness from '../components/NoBusiness'
import PageHeader from '../components/PageHeader'
import LanguageSelector from '../components/LanguageSelector'
import toast from 'react-hot-toast'

const CHANNEL_OPTIONS = ['Instagram', 'Facebook', 'WhatsApp', 'LinkedIn']

export default function CampaignPlanner() {
  const { activeBusiness, currencySymbol } = useBusiness()
  const navigate = useNavigate()
  const [products, setProducts] = useState([])
  const [selectedIds, setSelectedIds] = useState([])
  const [objective, setObjective] = useState('')
  const [targetAudience, setTargetAudience] = useState('')
  const [discountPct, setDiscountPct] = useState(10)
  const [budget, setBudget] = useState(2000)
  const [durationDays, setDurationDays] = useState(14)
  const [channels, setChannels] = useState(['Instagram', 'WhatsApp', 'Facebook'])
  const [language, setLanguage] = useState('English')
  const [loading, setLoading] = useState(false)
  const [campaign, setCampaign] = useState(null)

  const bizId = activeBusiness?.id

  useEffect(() => {
    if (!bizId) return
    api.get(`/businesses/${bizId}/products`)
      .then((r) => setProducts(r.data || []))
      .catch(() => {})
  }, [bizId])

  if (!activeBusiness) return <NoBusiness />

  const toggleProduct = (id) => {
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]
    )
  }

  const toggleChannel = (ch) => {
    setChannels((prev) =>
      prev.includes(ch) ? prev.filter((x) => x !== ch) : [...prev, ch]
    )
  }

  const handleGenerate = async (e) => {
    e.preventDefault()
    if (channels.length === 0) {
      toast.error('Select at least one marketing channel')
      return
    }
    setLoading(true)
    try {
      const res = await api.post(`/businesses/${bizId}/campaigns/generate`, {
        business_id: bizId,
        product_ids: selectedIds,
        objective: objective || null,
        target_audience: targetAudience || null,
        discount_pct: discountPct === '' ? null : Number(discountPct),
        budget: Number(budget || 0),
        duration_days: Number(durationDays || 14),
        channels,
        language,
      })
      setCampaign(res.data)
      toast.success('Campaign plan generated!')
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Campaign generation failed')
    } finally {
      setLoading(false)
    }
  }

  const sendToSocialGenerator = () => {
    if (!campaign) return
    navigate('/app/social-generator', {
      state: {
        campaignContext: campaign,
        language,
      },
    })
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="AI Marketing Campaign Generator"
        subtitle="Advisory campaigns grounded in your sales velocity, product catalog, and real-time inventory."
        actions={<LanguageSelector value={language} onChange={setLanguage} />}
      />

      <form onSubmit={handleGenerate} className="card space-y-4">
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 text-xs">
          <div className="sm:col-span-2">
            <label className="font-semibold text-slate-600">Campaign Objective (Optional)</label>
            <input
              className="input-field mt-1"
              value={objective}
              onChange={(e) => setObjective(e.target.value)}
              placeholder="e.g., Boost weekend footfall & move stocked items"
            />
          </div>
          <div className="sm:col-span-2">
            <label className="font-semibold text-slate-600">Target Audience (Optional)</label>
            <input
              className="input-field mt-1"
              value={targetAudience}
              onChange={(e) => setTargetAudience(e.target.value)}
              placeholder="e.g., Local families & daily shoppers"
            />
          </div>
          <div>
            <label className="font-semibold text-slate-600">Discount Offer (%)</label>
            <input
              type="number"
              min="0"
              max="90"
              className="input-field mt-1"
              value={discountPct}
              onChange={(e) => setDiscountPct(e.target.value)}
            />
          </div>
          <div>
            <label className="font-semibold text-slate-600">Permitted Budget ({currencySymbol})</label>
            <input
              type="number"
              min="0"
              className="input-field mt-1"
              value={budget}
              onChange={(e) => setBudget(e.target.value)}
            />
          </div>
          <div>
            <label className="font-semibold text-slate-600">Duration (Days)</label>
            <input
              type="number"
              min="1"
              max="180"
              className="input-field mt-1"
              value={durationDays}
              onChange={(e) => setDurationDays(e.target.value)}
            />
          </div>
          <div>
            <label className="font-semibold text-slate-600 block mb-1">Channels</label>
            <div className="flex flex-wrap gap-1.5 pt-1">
              {CHANNEL_OPTIONS.map((ch) => (
                <button
                  key={ch}
                  type="button"
                  onClick={() => toggleChannel(ch)}
                  className={`px-2.5 py-1 rounded-lg border text-xs font-semibold ${
                    channels.includes(ch)
                      ? 'bg-primary-50 border-primary-400 text-primary-700'
                      : 'bg-white border-slate-200 text-slate-600'
                  }`}
                >
                  {ch}
                </button>
              ))}
            </div>
          </div>
        </div>

        {products.length > 0 && (
          <div>
            <p className="text-xs font-semibold text-slate-600 mb-2">
              Select Products (leave unselected to auto-recommend from stocked catalog):
            </p>
            <div className="flex flex-wrap gap-2">
              {products.map((p) => (
                <button
                  key={p.id}
                  type="button"
                  onClick={() => toggleProduct(p.id)}
                  className={`px-3 py-1.5 rounded-xl border text-xs font-medium ${
                    selectedIds.includes(p.id)
                      ? 'bg-primary-600 text-white border-primary-600'
                      : 'bg-slate-50 text-slate-700 border-slate-200'
                  }`}
                >
                  {p.name} ({p.current_stock} {p.unit || 'in stock'})
                </button>
              ))}
            </div>
          </div>
        )}

        <div className="flex justify-end">
          <button type="submit" disabled={loading} className="btn-primary">
            <Megaphone size={16} />
            {loading ? 'Generating Campaign...' : 'Generate Campaign Plan'}
          </button>
        </div>
      </form>

      {campaign && (
        <div className="card space-y-5 border-primary-200">
          <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-100 pb-4">
            <div>
              <div className="flex items-center gap-2">
                <Sparkles size={16} className="text-primary-600" />
                <span className="text-xs font-bold uppercase text-primary-700">
                  Advisory Campaign · {campaign.language}
                </span>
              </div>
              <h2 className="text-lg font-bold text-slate-900 mt-1">{campaign.campaign_title}</h2>
              <p className="text-xs text-slate-500 mt-0.5">{campaign.campaign_objective}</p>
            </div>
            <button onClick={sendToSocialGenerator} className="btn-primary">
              <Share2 size={15} /> Generate Social Media Content
            </button>
          </div>

          {/* Validation Warnings */}
          {campaign.validation?.warnings?.length > 0 && (
            <div className="p-3.5 rounded-xl bg-amber-50 border border-amber-200 text-xs text-amber-900 space-y-1">
              <p className="font-bold flex items-center gap-1.5">
                <AlertTriangle size={15} className="text-amber-600" /> Inventory & Budget Validation Notices
              </p>
              {campaign.validation.warnings.map((w, i) => <p key={i}>• {w}</p>)}
            </div>
          )}

          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">
            <div className="p-3 rounded-xl bg-slate-50 border border-slate-200">
              <p className="text-slate-500 font-semibold">Target Audience</p>
              <p className="text-slate-900 font-medium mt-1">{campaign.target_audience}</p>
            </div>
            <div className="p-3 rounded-xl bg-slate-50 border border-slate-200">
              <p className="text-slate-500 font-semibold">Suggested Offer & Duration</p>
              <p className="text-slate-900 font-medium mt-1">{campaign.suggested_discount} · {campaign.campaign_duration}</p>
            </div>
            <div className="p-3 rounded-xl bg-slate-50 border border-slate-200">
              <p className="text-slate-500 font-semibold">Permitted Budget</p>
              <p className="text-slate-900 font-medium mt-1">
                {currencySymbol}{Number(campaign.budget?.total || 0).toLocaleString()} across {(campaign.recommended_channels || []).join(', ')}
              </p>
            </div>
          </div>

          <div className="space-y-2 text-sm">
            <h3 className="font-bold text-slate-900">Promotional Strategy</h3>
            <p className="text-slate-700">{campaign.promotional_strategy}</p>
          </div>

          <div className="p-3.5 rounded-xl bg-indigo-50/60 border border-indigo-200 text-xs text-indigo-950">
            <p className="font-bold">Estimated Impact (Advisory Estimate Only)</p>
            <p className="mt-1">{campaign.estimated_impact?.summary}</p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
            <div className="p-3.5 rounded-xl border border-slate-200 space-y-1.5">
              <h3 className="font-bold text-slate-900">Execution Plan</h3>
              {(campaign.execution_plan || []).map((s, i) => (
                <p key={i} className="text-slate-700 flex items-start gap-1.5">
                  <CheckCircle2 size={14} className="text-emerald-600 shrink-0 mt-0.5" />
                  <span>{s}</span>
                </p>
              ))}
            </div>
            <div className="p-3.5 rounded-xl border border-slate-200 space-y-1.5">
              <h3 className="font-bold text-slate-900">Potential Risks</h3>
              {(campaign.potential_risks || []).map((r, i) => (
                <p key={i} className="text-slate-700">• {r}</p>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
