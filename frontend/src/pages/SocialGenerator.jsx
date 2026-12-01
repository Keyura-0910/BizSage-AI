import React, { useState, useEffect, useRef, useCallback } from 'react'
import { useLocation } from 'react-router-dom'
import {
  Copy, RefreshCw, Share2, Sparkles, X, Image as ImageIcon,
  Download, AlertTriangle, Film, Music, Clapperboard, History, Trash2, Mic, ArrowUpRight
} from 'lucide-react'
import api from '../services/api'
import { useBusiness } from '../context/BusinessContext'
import NoBusiness from '../components/NoBusiness'
import PageHeader from '../components/PageHeader'
import LanguageSelector from '../components/LanguageSelector'
import ReelPlayer from '../components/ReelPlayer'
import { getSocialStrings } from '../utils/socialI18n'
import toast from 'react-hot-toast'

const PLATFORMS = ['Instagram', 'Facebook', 'WhatsApp', 'LinkedIn', 'YouTube', 'X']
const TONES = ['Friendly', 'Professional', 'Urgent', 'Festive', 'Informative']
const CONTENT_TYPES = ['Promotional Post', 'Product Spotlight', 'Limited-Time Offer', 'Customer Announcement']

const POSTER_LAYOUTS = [
  'instagram_post',
  'instagram_story',
  'facebook_post',
  'whatsapp_promo',
  'linkedin_post',
  'youtube_thumbnail',
  'x_post',
]

const PLATFORM_DEFAULT_LAYOUT = {
  Instagram: 'instagram_post',
  Facebook: 'facebook_post',
  WhatsApp: 'whatsapp_promo',
  LinkedIn: 'linkedin_post',
  YouTube: 'youtube_thumbnail',
  X: 'x_post',
}

const DESIGN_STYLES = [
  'modern_gradient',
  'minimalist_studio',
  'luxury_editorial',
  'vibrant_pop',
  'festive_flyer',
]

const REEL_PLATFORM_OPTIONS = [
  { value: 'Instagram', aspect: '9:16' },
  { value: 'Facebook', aspect: '9:16' },
  { value: 'LinkedIn', aspect: '16:9' },
  { value: 'YouTube Shorts', aspect: '9:16' },
  { value: 'WhatsApp', aspect: '9:16' },
  { value: 'X', aspect: '16:9' },
]

const REEL_DURATIONS = [15, 20, 30, 45]
const VOICE_STYLES = ['Warm & Friendly', 'Energetic Promo', 'Professional Brand']
const POSTER_LANGUAGES = [{ value: 'English', label: 'English' }]

export default function SocialGenerator() {
  const { activeBusiness } = useBusiness()
  const location = useLocation()
  const incomingCampaign = location.state?.campaignContext || null
  const incomingLang = location.state?.language || 'English'

  const [activeTab, setActiveTab] = useState('poster')
  const tabRefs = useRef({})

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

  // Reel & Video generator states
  const [reelPlatform, setReelPlatform] = useState('Instagram')
  const [reelStyle, setReelStyle] = useState('modern_gradient')
  const [reelDuration, setReelDuration] = useState(20)
  const [includeVoiceover, setIncludeVoiceover] = useState(true)
  const [voiceStyle, setVoiceStyle] = useState('Warm & Friendly')
  const [reelHeadline, setReelHeadline] = useState(incomingCampaign?.campaign_title || '')
  const [reelCta, setReelCta] = useState('')
  const [reelLoading, setReelLoading] = useState(false)
  const [reelError, setReelError] = useState(null)
  const [reel, setReel] = useState(null)

  // Generation history states
  const [historyItems, setHistoryItems] = useState([])
  const [historyFilter, setHistoryFilter] = useState('all')
  const [historyLoading, setHistoryLoading] = useState(false)

  const bizId = activeBusiness?.id
  const t = getSocialStrings(language)

  useEffect(() => {
    if (activeTab === 'poster' && language !== 'English') {
      setLanguage('English')
    }
  }, [activeTab, language])

  const loadHistory = useCallback(async () => {
    if (!bizId) return
    setHistoryLoading(true)
    try {
      const r = await api.get(`/businesses/${bizId}/social/history`)
      const raw = r?.data
      const valid = Array.isArray(raw) ? raw.filter((item) => item && item.generation_type) : []
      setHistoryItems(valid)
    } catch {
      // Ignore history fetch errors cleanly
    } finally {
      setHistoryLoading(false)
    }
  }, [bizId])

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
    loadHistory()
  }, [bizId, incomingCampaign, loadHistory])

  if (!activeBusiness) return <NoBusiness />

  const handleTabKeyDown = (e) => {
    const order = ['poster', 'reel', 'history']
    const idx = order.indexOf(activeTab)
    let nextIdx = null
    if (e.key === 'ArrowRight') nextIdx = (idx + 1) % order.length
    else if (e.key === 'ArrowLeft') nextIdx = (idx - 1 + order.length) % order.length
    else if (e.key === 'Home') nextIdx = 0
    else if (e.key === 'End') nextIdx = order.length - 1
    if (nextIdx !== null) {
      e.preventDefault()
      const nextKey = order[nextIdx]
      setActiveTab(nextKey)
      tabRefs.current[nextKey]?.focus()
    }
  }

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
      loadHistory()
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
      toast.success(`${t.platforms?.[plat] || plat} (${res.data.language})`)
      loadHistory()
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Content generation failed')
      setLoading(false)
      return
    } finally {
      setLoading(false)
    }

    await generatePosterOnly(plat, nextLayout, captionRes)
  }

  const generateReel = async (overridePlatform) => {
    const plat = overridePlatform || reelPlatform
    if (overridePlatform) setReelPlatform(plat)
    setReelLoading(true)
    setReelError(null)
    try {
      const res = await api.post(`/businesses/${bizId}/reels/generate`, {
        business_id: bizId,
        product_id: productId ? Number(productId) : null,
        platform: plat,
        style: reelStyle,
        tone,
        duration_seconds: Number(reelDuration || 15),
        include_voiceover: includeVoiceover,
        voice_style: voiceStyle,
        headline: reelHeadline || posterHeadline || null,
        promotional_offer: offer || null,
        target_audience: targetAudience || null,
        marketing_objective: objective || null,
        call_to_action: reelCta || null,
        contact_info: contactInfo || null,
        language,
        campaign_context: campaignContext || null,
      })
      setReel(res.data)
      toast.success(res.data.platform_format_label || `${plat} Reel`)
      loadHistory()
    } catch (err) {
      const msg = err.response?.data?.detail || 'Reel generation failed'
      setReelError(typeof msg === 'string' ? msg : 'Reel generation failed')
      toast.error('Reel generation failed')
    } finally {
      setReelLoading(false)
    }
  }

  const copyText = async (text, label) => {
    try {
      await navigator.clipboard.writeText(text)
      toast.success(t.copied(label))
    } catch {
      toast.error(t.copyFailed)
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

  const handleOpenHistoryItem = (item) => {
    const payload = item?.payload || {}
    if (item.generation_type === 'caption') {
      setOutput(payload)
      if (payload.platform) setPlatform(payload.platform)
      setLanguage('English')
      setActiveTab('poster')
    } else if (item.generation_type === 'poster') {
      setPoster(payload)
      if (payload.platform) setPlatform(payload.platform)
      setLanguage('English')
      setActiveTab('poster')
    } else if (item.generation_type === 'reel') {
      if (item.language) setLanguage(item.language)
      setReel(payload)
      if (payload.platform) setReelPlatform(payload.platform)
      setActiveTab('reel')
    }
    toast.success(t.historyLoaded)
  }

  const handleDeleteHistoryItem = async (historyId) => {
    try {
      await api.delete(`/businesses/${bizId}/social/history/${historyId}`)
      setHistoryItems((prev) => prev.filter((x) => x.id !== historyId))
      toast.success(t.historyDeleted)
    } catch {
      toast.error('Failed to delete history entry')
    }
  }

  const filteredHistory = historyItems.filter(
    (item) => historyFilter === 'all' || item.generation_type === historyFilter
  )

  return (
    <div className="space-y-6">
      <PageHeader
        title={t.pageTitle}
        subtitle={`${t.pageSubtitle} ${activeBusiness.business_name}.`}
        actions={
          <LanguageSelector
            value={activeTab === 'poster' ? 'English' : language}
            onChange={setLanguage}
            languages={activeTab === 'poster' ? POSTER_LANGUAGES : undefined}
          />
        }
      />

      {campaignContext && (
        <div className="p-3.5 rounded-2xl bg-primary-50 border border-primary-200 flex items-center justify-between gap-3 text-xs text-primary-900">
          <div>
            <span className="font-bold">{t.linkedCampaign} </span>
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

      {/* Accessible Studio Mode Tabs */}
      <div
        role="tablist"
        aria-label="Social Media Studio Modes"
        onKeyDown={handleTabKeyDown}
        className="flex items-center gap-2 overflow-x-auto border-b border-slate-200"
      >
        <button
          ref={(el) => { tabRefs.current.poster = el }}
          type="button"
          role="tab"
          id="poster-caption-tab"
          aria-label="Poster & Caption Generator"
          aria-selected={activeTab === 'poster'}
          tabIndex={activeTab === 'poster' ? 0 : -1}
          onClick={() => setActiveTab('poster')}
          className={`flex-none inline-flex items-center gap-2 px-4 py-2.5 text-xs font-bold border-b-2 transition-colors ${
            activeTab === 'poster'
              ? 'border-primary-600 text-primary-700 bg-primary-50/50 rounded-t-xl'
              : 'border-transparent text-slate-600 hover:text-slate-900 hover:bg-slate-100/60 rounded-t-xl'
          }`}
        >
          <ImageIcon size={15} />
          <span>{t.tabPoster}</span>
        </button>

        <button
          ref={(el) => { tabRefs.current.reel = el }}
          type="button"
          role="tab"
          id="reel-video-tab"
          aria-label="Reel & Video Generator"
          aria-selected={activeTab === 'reel'}
          tabIndex={activeTab === 'reel' ? 0 : -1}
          onClick={() => setActiveTab('reel')}
          className={`flex-none inline-flex items-center gap-2 px-4 py-2.5 text-xs font-bold border-b-2 transition-colors ${
            activeTab === 'reel'
              ? 'border-primary-600 text-primary-700 bg-primary-50/50 rounded-t-xl'
              : 'border-transparent text-slate-600 hover:text-slate-900 hover:bg-slate-100/60 rounded-t-xl'
          }`}
        >
          <Film size={15} />
          <span>{t.tabReel}</span>
          <span className="px-1.5 py-0.5 rounded text-[9px] font-bold bg-primary-100 text-primary-700">
            {t.newBadge}
          </span>
        </button>

        <button
          ref={(el) => { tabRefs.current.history = el }}
          type="button"
          role="tab"
          id="social-history-tab"
          aria-label="Generation History"
          aria-selected={activeTab === 'history'}
          tabIndex={activeTab === 'history' ? 0 : -1}
          onClick={() => { setActiveTab('history'); loadHistory() }}
          className={`flex-none inline-flex items-center gap-2 px-4 py-2.5 text-xs font-bold border-b-2 transition-colors ${
            activeTab === 'history'
              ? 'border-primary-600 text-primary-700 bg-primary-50/50 rounded-t-xl'
              : 'border-transparent text-slate-600 hover:text-slate-900 hover:bg-slate-100/60 rounded-t-xl'
          }`}
        >
          <History size={15} />
          <span>{t.tabHistory}</span>
          {historyItems.length > 0 && (
            <span className="px-1.5 py-0.5 rounded-full text-[10px] font-bold bg-slate-100 text-slate-700">
              {historyItems.length}
            </span>
          )}
        </button>
      </div>

      {/* TAB 1: Poster & Caption Generator */}
      <div
        role="tabpanel"
        aria-labelledby="poster-caption-tab"
        hidden={activeTab !== 'poster'}
      >
        <div className="space-y-6">
          <div className="card space-y-4">
            <div className="flex flex-wrap gap-2">
              {PLATFORMS.map((p) => (
                <button
                  key={p}
                  type="button"
                  aria-label={p}
                  onClick={() => handlePlatformSelect(p)}
                  className={`px-4 py-2 rounded-xl text-xs font-bold border transition-colors ${
                    platform === p
                      ? 'bg-primary-600 text-white border-primary-600'
                      : 'bg-white text-slate-700 border-slate-200 hover:bg-slate-50'
                  }`}
                >
                  {t.platforms?.[p] || p}
                </button>
              ))}
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4 text-xs">
              <div>
                <label className="font-semibold text-slate-600">{t.businessProduct}</label>
                <select
                  className="input-field mt-1"
                  value={productId}
                  onChange={(e) => setProductId(e.target.value)}
                >
                  <option value="">{t.allBusinessPost}</option>
                  {products.map((p) => (
                    <option key={p.id} value={p.id}>{p.name}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="font-semibold text-slate-600">{t.targetAudience}</label>
                <input
                  className="input-field mt-1"
                  value={targetAudience}
                  onChange={(e) => setTargetAudience(e.target.value)}
                  placeholder={t.targetAudiencePh}
                />
              </div>
              <div>
                <label className="font-semibold text-slate-600">{t.marketingObjective}</label>
                <input
                  className="input-field mt-1"
                  value={objective}
                  onChange={(e) => setObjective(e.target.value)}
                  placeholder={t.marketingObjectivePh}
                />
              </div>
              <div>
                <label className="font-semibold text-slate-600">{t.toneLabel}</label>
                <select className="input-field mt-1" value={tone} onChange={(e) => setTone(e.target.value)}>
                  {TONES.map((tn) => <option key={tn} value={tn}>{t.tones?.[tn] || tn}</option>)}
                </select>
              </div>
              <div>
                <label className="font-semibold text-slate-600">{t.contentTypeLabel}</label>
                <select className="input-field mt-1" value={contentType} onChange={(e) => setContentType(e.target.value)}>
                  {CONTENT_TYPES.map((c) => <option key={c} value={c}>{t.contentTypes?.[c] || c}</option>)}
                </select>
              </div>
              <div>
                <label className="font-semibold text-slate-600">{t.promoOffer}</label>
                <input
                  className="input-field mt-1"
                  value={offer}
                  onChange={(e) => setOffer(e.target.value)}
                  placeholder={t.promoOfferPh}
                />
              </div>
              <div>
                <label className="font-semibold text-slate-600">{t.posterLayoutLabel}</label>
                <select
                  aria-label="Poster Layout"
                  className="input-field mt-1"
                  value={posterLayout}
                  onChange={(e) => setPosterLayout(e.target.value)}
                >
                  {POSTER_LAYOUTS.map((l) => <option key={l} value={l}>{t.layouts?.[l] || l}</option>)}
                </select>
              </div>
              <div>
                <label className="font-semibold text-slate-600">{t.posterStyleLabel}</label>
                <select
                  aria-label="Poster Style"
                  className="input-field mt-1"
                  value={posterStyle}
                  onChange={(e) => setPosterStyle(e.target.value)}
                >
                  {DESIGN_STYLES.map((s) => <option key={s} value={s}>{t.styles?.[s] || s}</option>)}
                </select>
              </div>
              <div>
                <label className="font-semibold text-slate-600">{t.posterHeadlineLabel}</label>
                <input
                  className="input-field mt-1"
                  value={posterHeadline}
                  onChange={(e) => setPosterHeadline(e.target.value)}
                  placeholder={t.posterHeadlinePh}
                />
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs">
              <div>
                <label className="font-semibold text-slate-600">{t.contactLabel}</label>
                <input
                  className="input-field mt-1"
                  value={contactInfo}
                  onChange={(e) => setContactInfo(e.target.value)}
                  placeholder={t.contactPh}
                />
              </div>
            </div>

            <div className="flex flex-wrap justify-end gap-2">
              {output && (
                <button type="button" onClick={() => generate()} disabled={loading} className="btn-secondary">
                  <RefreshCw size={15} /> {t.regenerate}
                </button>
              )}
              <button
                type="button"
                aria-label="Generate Poster Only"
                onClick={() => generatePosterOnly()}
                disabled={posterLoading}
                className="btn-secondary"
              >
                <ImageIcon size={15} /> {posterLoading ? t.generatingPoster : t.generatePosterOnly}
              </button>
              <button
                type="button"
                aria-label={`Generate ${platform} Content & Poster`}
                onClick={() => generate()}
                disabled={loading}
                className="btn-primary"
              >
                <Share2 size={15} /> {loading ? t.generating : t.generateContentPoster(t.platforms?.[platform] || platform)}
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
                        <Sparkles size={14} /> {t.platforms?.[output.platform] || output.platform} · {output.language} · {t.tones?.[output.tone] || output.tone}
                      </span>
                      <div className="flex flex-wrap gap-1.5">
                        {PLATFORMS.filter((p) => p !== output.platform).map((p) => (
                          <button
                            key={p}
                            type="button"
                            onClick={() => generate(p)}
                            className="px-2.5 py-1 rounded-lg border border-slate-200 bg-white hover:bg-slate-50 font-semibold text-slate-700"
                          >
                            {t.switchTo(t.platforms?.[p] || p)}
                          </button>
                        ))}
                      </div>
                    </div>

                    <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                      {[
                        { label: t.shortCaption, text: output.short_caption },
                        { label: t.detailedCaption, text: output.detailed_caption },
                        { label: t.promotionalMessage, text: output.promotional_message },
                        { label: t.advertisementCopy, text: output.advertisement_copy },
                      ].map((block) => (
                        <div key={block.label} className="card space-y-2">
                          <div className="flex items-center justify-between">
                            <h3 className="text-xs font-bold uppercase text-slate-500">{block.label}</h3>
                            <button
                              type="button"
                              onClick={() => copyText(block.text, block.label)}
                              className="btn-secondary text-xs py-1 px-2.5"
                            >
                              <Copy size={13} /> {t.copy}
                            </button>
                          </div>
                          <p className="text-sm text-slate-800 whitespace-pre-line">{block.text}</p>
                        </div>
                      ))}
                    </div>

                    <div className="card flex flex-wrap items-center justify-between gap-4 text-xs">
                      <div>
                        <p className="font-bold text-slate-700">{t.callToAction}</p>
                        <p className="text-sm text-slate-900 mt-0.5">{output.call_to_action}</p>
                      </div>
                      <div>
                        <p className="font-bold text-slate-700">{t.hashtags}</p>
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
                      <ImageIcon size={16} className="text-primary-600" /> {t.promotionalPoster}
                    </h3>
                    {poster && (
                      <p className="text-[11px] text-slate-500">
                        {t.layouts?.[poster.layout] || poster.layout_label} · {t.styles?.[poster.style] || poster.style_label}
                      </p>
                    )}
                  </div>
                  <button
                    type="button"
                    aria-label="Regenerate Poster"
                    onClick={() => generatePosterOnly()}
                    disabled={posterLoading}
                    className="btn-secondary text-xs py-1 px-2.5"
                  >
                    <RefreshCw size={13} /> {t.regeneratePoster}
                  </button>
                </div>

                {posterLoading && (
                  <div className="py-16 flex flex-col items-center justify-center gap-2 text-xs text-slate-500 bg-slate-50 rounded-xl border border-slate-200">
                    <div className="animate-spin rounded-full h-8 w-8 border-2 border-primary-200 border-t-primary-600" />
                    <span>{t.renderingPoster}</span>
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
                      {t.headlinePrefix} <strong className="text-slate-800">{poster.headline}</strong>
                      {' · '}
                      {t.enginePrefix} <span>{poster.source}</span>
                    </div>
                    <div className="flex flex-wrap gap-2">
                      <button
                        type="button"
                        aria-label="Download PNG"
                        onClick={() => downloadPoster('png')}
                        className="btn-primary text-xs py-2 flex-1"
                      >
                        <Download size={14} /> {t.downloadPng}
                      </button>
                      <button
                        type="button"
                        aria-label="Download JPG"
                        onClick={() => downloadPoster('jpg')}
                        className="btn-secondary text-xs py-2 flex-1"
                      >
                        <Download size={14} /> {t.downloadJpg}
                      </button>
                    </div>
                  </div>
                )}
              </div>
            </div>
          )}
        </div>
      </div>

      {/* TAB 2: Reel & Video Generator */}
      <div
        role="tabpanel"
        aria-labelledby="reel-video-tab"
        hidden={activeTab !== 'reel'}
      >
        <div className="space-y-6">
          <div className="card space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="text-xs font-semibold text-slate-600">
                {t.targetReelPlatform} <span className="text-slate-900 font-bold">{activeBusiness.business_name}</span>
              </p>
              <span className="text-[11px] text-slate-500 capitalize">
                {t.businessLabel} {activeBusiness.business_type} · {activeBusiness.currency || 'INR'}
              </span>
            </div>

            <div className="flex flex-wrap gap-2">
              {REEL_PLATFORM_OPTIONS.map((opt) => (
                <button
                  key={opt.value}
                  type="button"
                  aria-label={`${opt.value === 'Instagram' ? 'Instagram Reels' : opt.value === 'Facebook' ? 'Facebook Reels' : opt.value === 'LinkedIn' ? 'LinkedIn Video' : opt.value} (${opt.aspect})`}
                  onClick={() => setReelPlatform(opt.value)}
                  className={`px-3.5 py-2 rounded-xl text-xs font-bold border transition-colors ${
                    reelPlatform === opt.value
                      ? 'bg-primary-600 text-white border-primary-600'
                      : 'bg-white text-slate-700 border-slate-200 hover:bg-slate-50'
                  }`}
                >
                  {t.reelPlatforms?.[opt.value] || opt.value} <span className="opacity-75">({opt.aspect})</span>
                </button>
              ))}
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4 text-xs">
              <div>
                <label className="font-semibold text-slate-600">{t.featuredProduct}</label>
                <select
                  aria-label="Reel Product"
                  className="input-field mt-1"
                  value={productId}
                  onChange={(e) => setProductId(e.target.value)}
                >
                  <option value="">{t.allBusinessReel}</option>
                  {products.map((p) => (
                    <option key={p.id} value={p.id}>{p.name}</option>
                  ))}
                </select>
              </div>

              <div>
                <label className="font-semibold text-slate-600">{t.reelTheme}</label>
                <select
                  aria-label="Reel Visual Theme"
                  className="input-field mt-1"
                  value={reelStyle}
                  onChange={(e) => setReelStyle(e.target.value)}
                >
                  {DESIGN_STYLES.map((s) => <option key={s} value={s}>{t.styles?.[s] || s}</option>)}
                </select>
              </div>

              <div>
                <label className="font-semibold text-slate-600">{t.videoDuration}</label>
                <select
                  aria-label="Reel Duration"
                  className="input-field mt-1"
                  value={reelDuration}
                  onChange={(e) => setReelDuration(Number(e.target.value))}
                >
                  {REEL_DURATIONS.map((sec) => (
                    <option key={sec} value={sec}>{sec} {t.secondsUnit}</option>
                  ))}
                </select>
              </div>

              <div>
                <label className="font-semibold text-slate-600">{t.toneLabel}</label>
                <select aria-label="Reel Tone" className="input-field mt-1" value={tone} onChange={(e) => setTone(e.target.value)}>
                  {TONES.map((tn) => <option key={tn} value={tn}>{t.tones?.[tn] || tn}</option>)}
                </select>
              </div>

              <div>
                <label className="font-semibold text-slate-600">{t.promoOffer}</label>
                <input
                  className="input-field mt-1"
                  value={offer}
                  onChange={(e) => setOffer(e.target.value)}
                  placeholder={t.promoOfferPh}
                />
              </div>

              <div>
                <label className="font-semibold text-slate-600">{t.reelHeadline}</label>
                <input
                  className="input-field mt-1"
                  value={reelHeadline}
                  onChange={(e) => setReelHeadline(e.target.value)}
                  placeholder={t.reelHeadlinePh}
                />
              </div>

              <div>
                <label className="font-semibold text-slate-600">{t.targetAudience}</label>
                <input
                  className="input-field mt-1"
                  value={targetAudience}
                  onChange={(e) => setTargetAudience(e.target.value)}
                  placeholder={t.targetAudiencePh}
                />
              </div>

              <div>
                <label className="font-semibold text-slate-600">{t.reelCtaLabel}</label>
                <input
                  className="input-field mt-1"
                  value={reelCta}
                  onChange={(e) => setReelCta(e.target.value)}
                  placeholder={t.reelCtaPh}
                />
              </div>

              <div>
                <label className="font-semibold text-slate-600">{t.contactLabel}</label>
                <input
                  className="input-field mt-1"
                  value={contactInfo}
                  onChange={(e) => setContactInfo(e.target.value)}
                  placeholder={t.contactPh}
                />
              </div>
            </div>

            {/* Business-Exclusive Voiceover Options */}
            <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200 flex flex-wrap items-center justify-between gap-4 text-xs">
              <label className="inline-flex items-center gap-2 font-semibold text-slate-800 cursor-pointer">
                <input
                  type="checkbox"
                  checked={includeVoiceover}
                  onChange={(e) => setIncludeVoiceover(e.target.checked)}
                  className="rounded border-slate-300 text-primary-600 focus:ring-primary-500"
                />
                <Mic size={15} className="text-primary-600" />
                <span>{t.includeVoiceover} ({activeBusiness.business_name})</span>
              </label>
              {includeVoiceover && (
                <div className="flex items-center gap-2">
                  <span className="font-semibold text-slate-600">{t.voiceStyleLabel}:</span>
                  <select
                    aria-label="Voiceover Style"
                    className="input-field py-1.5 text-xs w-auto"
                    value={voiceStyle}
                    onChange={(e) => setVoiceStyle(e.target.value)}
                  >
                    {VOICE_STYLES.map((vs) => (
                      <option key={vs} value={vs}>{t.voiceStyles?.[vs] || vs}</option>
                    ))}
                  </select>
                </div>
              )}
            </div>

            <div className="flex flex-wrap justify-end gap-2">
              {reel && (
                <button type="button" onClick={() => generateReel()} disabled={reelLoading} className="btn-secondary">
                  <RefreshCw size={15} /> {t.regenerateReel}
                </button>
              )}
              <button
                type="button"
                aria-label={`Generate ${reelPlatform} Reel Video`}
                onClick={() => generateReel()}
                disabled={reelLoading}
                className="btn-primary"
              >
                <Clapperboard size={15} /> {reelLoading ? t.generating : t.generateReel(t.platforms?.[reelPlatform] || reelPlatform)}
              </button>
            </div>
          </div>

          {reelLoading && (
            <div className="card py-16 flex flex-col items-center justify-center gap-2 text-xs text-slate-500">
              <div className="animate-spin rounded-full h-9 w-9 border-2 border-primary-200 border-t-primary-600" />
              <span>{t.generatingReel(t.platforms?.[reelPlatform] || reelPlatform)}</span>
            </div>
          )}

          {!reelLoading && reelError && (
            <div className="p-3.5 rounded-xl bg-rose-50 border border-rose-200 text-xs text-rose-800 flex items-start gap-2">
              <AlertTriangle size={16} className="shrink-0 mt-0.5" />
              <span>{reelError}</span>
            </div>
          )}

          {!reelLoading && reel && (
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
              {/* Video Player & Download Column */}
              <div className="lg:col-span-5">
                <ReelPlayer reel={reel} businessName={activeBusiness.business_name} uiLanguage={language} />
              </div>

              {/* Reel Caption, Voiceover Script & Storyboard Column */}
              <div className="lg:col-span-7 space-y-4">
                {reel.voiceover_script && (
                  <div className="card space-y-2 border-emerald-200/80 bg-emerald-50/30">
                    <div className="flex items-center justify-between gap-2">
                      <span className="inline-flex items-center gap-1.5 text-xs font-bold text-emerald-800">
                        <Mic size={14} /> {t.businessVoiceoverScript} ({reel.business_name})
                      </span>
                      <button
                        type="button"
                        onClick={() => copyText(reel.voiceover_script, t.businessVoiceoverScript)}
                        className="btn-secondary text-xs py-1 px-2.5"
                      >
                        <Copy size={13} /> {t.copyVoiceover}
                      </button>
                    </div>
                    <p className="text-sm text-slate-800 leading-relaxed">{reel.voiceover_script}</p>
                  </div>
                )}

                <div className="card space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="inline-flex items-center gap-1.5 text-xs font-bold text-primary-700">
                      <Sparkles size={14} /> {t.readyToPostCaption(t.platforms?.[reel.platform] || reel.platform, reel.language)}
                    </span>
                    <button
                      type="button"
                      onClick={() => copyText(reel.caption, t.copyCaption)}
                      className="btn-secondary text-xs py-1 px-2.5"
                    >
                      <Copy size={13} /> {t.copyCaption}
                    </button>
                  </div>
                  <p className="text-sm text-slate-800 whitespace-pre-line">{reel.caption}</p>
                  <div className="pt-2 border-t border-slate-100 flex flex-wrap items-center justify-between gap-3 text-xs">
                    <div className="text-primary-700 font-medium">
                      {(reel.hashtags || []).join(' ')}
                    </div>
                    <button
                      type="button"
                      onClick={() => copyText((reel.hashtags || []).join(' '), t.hashtags)}
                      className="btn-secondary text-xs py-1 px-2.5"
                    >
                      <Copy size={13} /> {t.copyHashtags}
                    </button>
                  </div>
                </div>

                <div className="card space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h3 className="text-sm font-bold text-slate-900">{t.storyboardTitle}</h3>
                    {reel.music_suggestion && (
                      <span className="inline-flex items-center gap-1 text-[11px] font-medium text-slate-600 bg-slate-100 px-2.5 py-1 rounded-full">
                        <Music size={12} className="text-primary-600" /> {reel.music_suggestion}
                      </span>
                    )}
                  </div>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    {(reel.scenes || []).map((sc) => (
                      <div key={sc.scene_number} className="p-3 rounded-xl border border-slate-200 bg-slate-50/60 space-y-1.5 text-xs">
                        <div className="flex items-center justify-between">
                          <span className="font-bold text-primary-700">
                            {t.sceneLabel(sc.scene_number)} · {sc.title}
                          </span>
                          <span className="text-[11px] font-semibold text-slate-500">
                            {sc.duration_sec}s
                          </span>
                        </div>
                        <p className="font-bold text-slate-900">{sc.overlay_text}</p>
                        {sc.subtext && <p className="text-slate-600">{sc.subtext}</p>}
                        {sc.voiceover && (
                          <p className="text-[11px] text-slate-500 italic pt-1 border-t border-slate-200/70">
                            &ldquo;{sc.voiceover}&rdquo;
                          </p>
                        )}
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            </div>
          )}
        </div>
      </div>

      {/* TAB 3: Generation History */}
      <div
        role="tabpanel"
        aria-labelledby="social-history-tab"
        hidden={activeTab !== 'history'}
      >
        <div className="card space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-sm font-bold text-slate-900">{t.historyTitle}</h2>
              <p className="text-xs text-slate-500">
                {t.historySubtitle} <strong>{activeBusiness.business_name}</strong>
              </p>
            </div>
            <div className="flex flex-wrap gap-1.5">
              {[
                { key: 'all', label: t.filterAll },
                { key: 'caption', label: t.filterCaptions },
                { key: 'poster', label: t.filterPosters },
                { key: 'reel', label: t.filterReels },
              ].map((f) => (
                <button
                  key={f.key}
                  type="button"
                  onClick={() => setHistoryFilter(f.key)}
                  className={`px-3 py-1.5 rounded-xl text-xs font-semibold border transition-colors ${
                    historyFilter === f.key
                      ? 'bg-primary-600 text-white border-primary-600'
                      : 'bg-white text-slate-600 border-slate-200 hover:bg-slate-50'
                  }`}
                >
                  {f.label}
                </button>
              ))}
            </div>
          </div>

          {historyLoading ? (
            <div className="py-10 text-center text-xs text-slate-500">{t.generating}</div>
          ) : filteredHistory.length === 0 ? (
            <div className="py-12 text-center text-xs text-slate-500 bg-slate-50 rounded-xl border border-dashed border-slate-200">
              {t.noHistory}
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {filteredHistory.map((item) => {
                const typeLabel =
                  item.generation_type === 'poster'
                    ? t.typePoster
                    : item.generation_type === 'reel'
                      ? t.typeReel
                      : t.typeCaption
                const badgeClass =
                  item.generation_type === 'poster'
                    ? 'bg-amber-100 text-amber-800'
                    : item.generation_type === 'reel'
                      ? 'bg-purple-100 text-purple-800'
                      : 'bg-primary-100 text-primary-800'
                return (
                  <div key={item.id} className="p-4 rounded-xl border border-slate-200 bg-slate-50/40 space-y-2.5 text-xs">
                    <div className="flex items-start justify-between gap-2">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <span className={`px-2 py-0.5 rounded-md font-bold text-[10px] ${badgeClass}`}>
                          {typeLabel}
                        </span>
                        <span className="px-2 py-0.5 rounded-md bg-white border border-slate-200 font-semibold text-slate-700 text-[10px]">
                          {t.platforms?.[item.platform] || item.platform}
                        </span>
                        <span className="px-2 py-0.5 rounded-md bg-white border border-slate-200 font-semibold text-slate-600 text-[10px]">
                          {item.language}
                        </span>
                      </div>
                      <span className="text-[10px] text-slate-400">
                        {item.created_at ? new Date(item.created_at).toLocaleString() : ''}
                      </span>
                    </div>

                    <p className="font-bold text-slate-900 text-sm line-clamp-1">{item.title}</p>
                    {item.summary && (
                      <p className="text-slate-600 line-clamp-2 whitespace-pre-line">{item.summary}</p>
                    )}

                    <div className="flex flex-wrap items-center justify-end gap-2 pt-2 border-t border-slate-200/70">
                      <button
                        type="button"
                        onClick={() => handleOpenHistoryItem(item)}
                        className="btn-primary text-xs py-1.5 px-3"
                      >
                        <ArrowUpRight size={13} /> {t.openInStudio}
                      </button>
                      <button
                        type="button"
                        onClick={() => handleDeleteHistoryItem(item.id)}
                        className="btn-secondary text-xs py-1.5 px-2.5 text-rose-600 hover:bg-rose-50"
                        title={t.deleteItem}
                      >
                        <Trash2 size={13} /> {t.deleteItem}
                      </button>
                    </div>
                  </div>
                )
              })}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
