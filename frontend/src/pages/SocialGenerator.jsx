import React, { useState, useEffect } from 'react'
import { useLocation } from 'react-router-dom'
import { Copy, RefreshCw, Share2, Sparkles, X, Image as ImageIcon, Download, AlertTriangle } from 'lucide-react'
import api from '../services/api'
import { useBusiness } from '../context/BusinessContext'
import NoBusiness from '../components/NoBusiness'
import PageHeader from '../components/PageHeader'
import LanguageSelector from '../components/LanguageSelector'
import toast from 'react-hot-toast'

const PLATFORMS = ['Instagram', 'Facebook', 'WhatsApp', 'LinkedIn']
const TONES = ['Friendly', 'Professional', 'Urgent', 'Festive', 'Informative']
const CONTENT_TYPES = ['Promotional Post', 'Product Spotlight', 'Limited-Time Offer', 'Customer Announcement']

const POSTER_LAYOUTS = [
  { value: 'instagram_post', label: 'Instagram Post (1080×1080)' },
  { value: 'instagram_story', label: 'Instagram Story (1080×1920)' },
  { value: 'facebook_post', label: 'Facebook Post (1200×630)' },
  { value: 'whatsapp_promo', label: 'WhatsApp Promo (1080×1350)' },
  { value: 'linkedin_post', label: 'LinkedIn Post (1200×628)' },
]

const PLATFORM_DEFAULT_LAYOUT = {
  Instagram: 'instagram_post',
  Facebook: 'facebook_post',
  WhatsApp: 'whatsapp_promo',
  LinkedIn: 'linkedin_post',
}

const DESIGN_STYLES = [
  { value: 'modern_gradient', label: 'Modern Indigo' },
  { value: 'minimalist_studio', label: 'Minimalist Studio' },
  { value: 'luxury_editorial', label: 'Luxury Gold & Obsidian' },
  { value: 'vibrant_pop', label: 'Vibrant Pop' },
  { value: 'festive_flyer', label: 'Festive Celebration' },
]

export default function SocialGenerator() {
  const { activeBusiness } = useBusiness()
  const location = useLocation()
  const incomingCampaign = location.state?.campaignContext || null
  const incomingLang = location.state?.language || 'English'

  const [products, setProducts] = useState([])
  const [platform, setPlatform] = useState('Instagram')
  const [productId, setProductId] = useState('')
  const [targetAudience, setTargetAudience] = useState(incomingCampaign?.target_audience || '')
  const [objective, setObjective] = useState(incomingCampaign?.campaign_objective || '')
  const [tone, setTone] = useState('Friendly')
  const [contentType, setContentType] = useState('Promotional Post')
  const [language, setLanguage] = useState(incomingLang)
  const [offer, setOffer] = useState(incomingCampaign?.suggested_discount || '')
  const [campaignContext, setCampaignContext] = useState(incomingCampaign)
  const [loading, setLoading] = useState(false)
  const [output, setOutput] = useState(null)

  // Poster customization & output states
  const [posterLayout, setPosterLayout] = useState('instagram_post')
  const [posterStyle, setPosterStyle] = useState('modern_gradient')
  const [posterHeadline, setPosterHeadline] = useState(incomingCampaign?.campaign_title || '')
  const [contactInfo, setContactInfo] = useState('')
  const [posterLoading, setPosterLoading] = useState(false)
  const [posterError, setPosterError] = useState(null)
  const [poster, setPoster] = useState(null)

  const bizId = activeBusiness?.id

  useEffect(() => {
    if (!bizId) return
    api.get(`/businesses/${bizId}/products`)
      .then((r) => {
        const list = r.data || []
        setProducts(list)
        if (incomingCampaign?.selected_products?.[0]?.id) {
          setProductId(String(incomingCampaign.selected_products[0].id))
        }
      })
      .catch(() => {})
  }, [bizId, incomingCampaign])

  if (!activeBusiness) return <NoBusiness />

  const handlePlatformSelect = (p) => {
    setPlatform(p)
    setPosterLayout(PLATFORM_DEFAULT_LAYOUT[p] || 'instagram_post')
  }

  const generatePosterOnly = async (overridePlatform, overrideLayout, captionResult) => {
    const plat = overridePlatform || platform
    const lay = overrideLayout || posterLayout
    setPosterLoading(true)
    setPosterError(null)
    try {
      const res = await api.post(`/businesses/${bizId}/posters/generate`, {
        business_id: bizId,
        product_id: productId ? Number(productId) : null,
        platform: plat,
        layout: lay,
        style: posterStyle,
        headline: posterHeadline || null,
        promotional_offer: offer || null,
        target_audience: targetAudience || null,
        marketing_objective: objective || null,
        call_to_action: captionResult?.call_to_action || output?.call_to_action || null,
        contact_info: contactInfo || null,
        language,
        campaign_context: campaignContext || null,
      })
      setPoster(res.data)
    } catch (err) {
      const msg = err.response?.data?.detail || 'Poster generation failed'
      setPosterError(typeof msg === 'string' ? msg : 'Poster generation failed')
      toast.error('Poster generation failed')
    } finally {
      setPosterLoading(false)
    }
  }

  const generate = async (overridePlatform) => {
    const plat = overridePlatform || platform
    const nextLayout = overridePlatform ? (PLATFORM_DEFAULT_LAYOUT[plat] || posterLayout) : posterLayout
    if (overridePlatform) {
      setPlatform(plat)
      setPosterLayout(nextLayout)
    }
    setLoading(true)
    let captionRes = null
    try {
      const res = await api.post(`/businesses/${bizId}/social/generate`, {
        business_id: bizId,
        product_id: productId ? Number(productId) : null,
        platform: plat,
        target_audience: targetAudience || null,
        marketing_objective: objective || null,
        tone,
        content_type: contentType,
        language,
        promotional_offer: offer || null,
        campaign_context: campaignContext || null,
      })
      captionRes = res.data
      setOutput(res.data)
      toast.success(`Generated ${plat} content in ${res.data.language}!`)
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Content generation failed')
      setLoading(false)
      return
    } finally {
      setLoading(false)
    }

    // Generate matching promotional poster alongside caption
    await generatePosterOnly(plat, nextLayout, captionRes)
  }

  const copyText = async (text, label) => {
    try {
      await navigator.clipboard.writeText(text)
      toast.success(`${label} copied to clipboard`)
    } catch {
      toast.error('Clipboard copy unavailable in this browser context')
    }
  }

  const downloadFromDataUrl = async (dataUrl, fmt, filename) => {
    const triggerDownload = (href) => {
      const a = document.createElement('a')
      a.href = href
      a.download = filename
      document.body.appendChild(a)
      a.click()
      a.remove()
    }

    if (fmt === 'png' && dataUrl.startsWith('data:image/png')) {
      triggerDownload(dataUrl)
      return
    }

    try {
      const img = new Image()
      await new Promise((resolve, reject) => {
        img.onload = resolve
        img.onerror = reject
        img.src = dataUrl
      })
      const canvas = document.createElement('canvas')
      canvas.width = img.naturalWidth || poster.width || 1080
      canvas.height = img.naturalHeight || poster.height || 1080
      const ctx = canvas.getContext('2d')
      if (ctx) {
        if (fmt === 'jpg') {
          ctx.fillStyle = '#ffffff'
          ctx.fillRect(0, 0, canvas.width, canvas.height)
        }
        ctx.drawImage(img, 0, 0)
        const mime = fmt === 'jpg' ? 'image/jpeg' : 'image/png'
        const blob = await new Promise((resolve) => canvas.toBlob(resolve, mime, 0.94))
        if (blob) {
          const url = window.URL.createObjectURL(blob)
          triggerDownload(url)
          window.URL.revokeObjectURL(url)
          return
        }
      }
    } catch {
      // Fall through to direct data URL download
    }
    triggerDownload(dataUrl)
  }

  const downloadPoster = async (fmt) => {
    if (!poster?.poster_id) return
    const filename = `${activeBusiness.business_name.replace(/\s+/g, '_').toLowerCase()}_${poster.layout}.${fmt}`
    try {
      const res = await api.get(`/posters/${poster.poster_id}/image`, {
        params: { format: fmt, download: 1 },
        responseType: 'blob',
      })
      const url = window.URL.createObjectURL(res.data)
      const a = document.createElement('a')
      a.href = url
      a.download = filename
      document.body.appendChild(a)
      a.click()
      a.remove()
      window.URL.revokeObjectURL(url)
      toast.success(`Poster downloaded as ${fmt.toUpperCase()}`)
    } catch {
      if (poster.image_data_url) {
        await downloadFromDataUrl(poster.image_data_url, fmt, filename)
        toast.success(`Poster downloaded as ${fmt.toUpperCase()}`)
        return
      }
      toast.error(`Failed to download ${fmt.toUpperCase()} poster`)
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="AI Social Media Content & Poster Studio"
        subtitle="Generate platform-tailored captions and downloadable promotional posters together."
        actions={<LanguageSelector value={language} onChange={setLanguage} />}
      />

      {campaignContext && (
        <div className="p-3.5 rounded-2xl bg-primary-50 border border-primary-200 flex items-center justify-between gap-3 text-xs text-primary-900">
          <div>
            <span className="font-bold">Linked Campaign Context: </span>
            {campaignContext.campaign_title} ({campaignContext.suggested_discount}, {campaignContext.campaign_duration})
          </div>
          <button
            type="button"
            onClick={() => setCampaignContext(null)}
            className="p-1 rounded hover:bg-primary-100"
            title="Unlink campaign context"
          >
            <X size={15} />
          </button>
        </div>
      )}

      <div className="card space-y-4">
        <div className="flex flex-wrap gap-2">
          {PLATFORMS.map((p) => (
            <button
              key={p}
              type="button"
              onClick={() => handlePlatformSelect(p)}
              className={`px-4 py-2 rounded-xl text-xs font-bold border transition-colors ${
                platform === p
                  ? 'bg-primary-600 text-white border-primary-600'
                  : 'bg-white text-slate-700 border-slate-200 hover:bg-slate-50'
              }`}
            >
              {p}
            </button>
          ))}
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4 text-xs">
          <div>
            <label className="font-semibold text-slate-600">Business / Product</label>
            <select
              className="input-field mt-1"
              value={productId}
              onChange={(e) => setProductId(e.target.value)}
            >
              <option value="">All Business / Brand Post</option>
              {products.map((p) => (
                <option key={p.id} value={p.id}>{p.name}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="font-semibold text-slate-600">Target Audience</label>
            <input
              className="input-field mt-1"
              value={targetAudience}
              onChange={(e) => setTargetAudience(e.target.value)}
              placeholder="e.g., Busy families, B2B buyers"
            />
          </div>
          <div>
            <label className="font-semibold text-slate-600">Marketing Objective</label>
            <input
              className="input-field mt-1"
              value={objective}
              onChange={(e) => setObjective(e.target.value)}
              placeholder="e.g., Drive store visits & online orders"
            />
          </div>
          <div>
            <label className="font-semibold text-slate-600">Tone</label>
            <select className="input-field mt-1" value={tone} onChange={(e) => setTone(e.target.value)}>
              {TONES.map((t) => <option key={t} value={t}>{t}</option>)}
            </select>
          </div>
          <div>
            <label className="font-semibold text-slate-600">Content Type</label>
            <select className="input-field mt-1" value={contentType} onChange={(e) => setContentType(e.target.value)}>
              {CONTENT_TYPES.map((c) => <option key={c} value={c}>{c}</option>)}
            </select>
          </div>
          <div>
            <label className="font-semibold text-slate-600">Promotional Offer (Optional)</label>
            <input
              className="input-field mt-1"
              value={offer}
              onChange={(e) => setOffer(e.target.value)}
              placeholder="e.g., 15% off this weekend"
            />
          </div>
          <div>
            <label className="font-semibold text-slate-600">Poster Dimensions / Layout</label>
            <select
              aria-label="Poster Layout"
              className="input-field mt-1"
              value={posterLayout}
              onChange={(e) => setPosterLayout(e.target.value)}
            >
              {POSTER_LAYOUTS.map((l) => <option key={l.value} value={l.value}>{l.label}</option>)}
            </select>
          </div>
          <div>
            <label className="font-semibold text-slate-600">Poster Design Style</label>
            <select
              aria-label="Poster Style"
              className="input-field mt-1"
              value={posterStyle}
              onChange={(e) => setPosterStyle(e.target.value)}
            >
              {DESIGN_STYLES.map((s) => <option key={s.value} value={s.value}>{s.label}</option>)}
            </select>
          </div>
          <div>
            <label className="font-semibold text-slate-600">Poster Headline / Contact (Optional)</label>
            <input
              className="input-field mt-1"
              value={posterHeadline}
              onChange={(e) => setPosterHeadline(e.target.value)}
              placeholder="Custom headline (auto-filled if blank)"
            />
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs">
          <div>
            <label className="font-semibold text-slate-600">Contact / Social Handle on Poster (Optional)</label>
            <input
              className="input-field mt-1"
              value={contactInfo}
              onChange={(e) => setContactInfo(e.target.value)}
              placeholder="e.g., @yourstore · +91-98765-43210"
            />
          </div>
        </div>

        <div className="flex flex-wrap justify-end gap-2">
          {output && (
            <button type="button" onClick={() => generate()} disabled={loading} className="btn-secondary">
              <RefreshCw size={15} /> Regenerate
            </button>
          )}
          <button
            type="button"
            onClick={() => generatePosterOnly()}
            disabled={posterLoading}
            className="btn-secondary"
          >
            <ImageIcon size={15} /> {posterLoading ? 'Generating Poster...' : 'Generate Poster Only'}
          </button>
          <button type="button" onClick={() => generate()} disabled={loading} className="btn-primary">
            <Share2 size={15} /> {loading ? 'Generating...' : `Generate ${platform} Content & Poster`}
          </button>
        </div>
      </div>

      {(output || poster || posterLoading || posterError) && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Captions Column */}
          <div className="lg:col-span-2 space-y-4">
            {output && (
              <>
                <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500">
                  <span className="inline-flex items-center gap-1.5 font-semibold text-primary-700">
                    <Sparkles size={14} /> {output.platform} · {output.language} · {output.tone}
                  </span>
                  <div className="flex gap-1.5">
                    {PLATFORMS.filter((p) => p !== output.platform).map((p) => (
                      <button
                        key={p}
                        onClick={() => generate(p)}
                        className="px-2.5 py-1 rounded-lg border border-slate-200 bg-white hover:bg-slate-50 font-semibold text-slate-700"
                      >
                        Switch to {p}
                      </button>
                    ))}
                  </div>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  {[
                    { label: 'Short Caption / Message', text: output.short_caption },
                    { label: 'Detailed Variation', text: output.detailed_caption },
                    { label: 'Promotional Message', text: output.promotional_message },
                    { label: 'Advertisement Copy', text: output.advertisement_copy },
                  ].map((block) => (
                    <div key={block.label} className="card space-y-2">
                      <div className="flex items-center justify-between">
                        <h3 className="text-xs font-bold uppercase text-slate-500">{block.label}</h3>
                        <button
                          type="button"
                          onClick={() => copyText(block.text, block.label)}
                          className="btn-secondary text-xs py-1 px-2.5"
                        >
                          <Copy size={13} /> Copy
                        </button>
                      </div>
                      <p className="text-sm text-slate-800 whitespace-pre-line">{block.text}</p>
                    </div>
                  ))}
                </div>

                <div className="card flex flex-wrap items-center justify-between gap-4 text-xs">
                  <div>
                    <p className="font-bold text-slate-700">Call to Action</p>
                    <p className="text-sm text-slate-900 mt-0.5">{output.call_to_action}</p>
                  </div>
                  <div>
                    <p className="font-bold text-slate-700">Hashtags</p>
                    <p className="text-primary-700 font-medium mt-0.5">{(output.hashtags || []).join(' ')}</p>
                  </div>
                </div>
              </>
            )}
          </div>

          {/* Promotional Poster Column */}
          <div className="card space-y-4 h-fit">
            <div className="flex items-center justify-between">
              <div>
                <h3 className="text-sm font-bold text-slate-900 flex items-center gap-1.5">
                  <ImageIcon size={16} className="text-primary-600" /> Promotional Poster
                </h3>
                {poster && (
                  <p className="text-[11px] text-slate-500">
                    {poster.layout_label} · {poster.style_label}
                  </p>
                )}
              </div>
              <button
                type="button"
                onClick={() => generatePosterOnly()}
                disabled={posterLoading}
                className="btn-secondary text-xs py-1 px-2.5"
              >
                <RefreshCw size={13} /> Regenerate Poster
              </button>
            </div>

            {posterLoading && (
              <div className="py-16 flex flex-col items-center justify-center gap-2 text-xs text-slate-500 bg-slate-50 rounded-xl border border-slate-200">
                <div className="animate-spin rounded-full h-8 w-8 border-2 border-primary-200 border-t-primary-600" />
                <span>Rendering promotional poster image...</span>
              </div>
            )}

            {!posterLoading && posterError && (
              <div className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-xs text-rose-800 flex items-start gap-2">
                <AlertTriangle size={16} className="shrink-0 mt-0.5" />
                <span>{posterError}</span>
              </div>
            )}

            {!posterLoading && poster && (
              <div className="space-y-3">
                <div className="rounded-xl overflow-hidden border border-slate-200 bg-slate-100">
                  <img
                    src={poster.image_data_url || poster.image_url}
                    alt={`${poster.business_name} promotional poster`}
                    className="w-full h-auto object-contain"
                  />
                </div>
                <div className="text-[11px] text-slate-500">
                  Headline: <strong className="text-slate-800">{poster.headline}</strong>
                  {' · '}
                  Engine: <span>{poster.source}</span>
                </div>
                <div className="flex flex-wrap gap-2">
                  <button
                    type="button"
                    onClick={() => downloadPoster('png')}
                    className="btn-primary text-xs py-2 flex-1"
                  >
                    <Download size={14} /> Download PNG
                  </button>
                  <button
                    type="button"
                    onClick={() => downloadPoster('jpg')}
                    className="btn-secondary text-xs py-2 flex-1"
                  >
                    <Download size={14} /> Download JPG
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
