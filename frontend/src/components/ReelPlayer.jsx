import React, { useEffect, useRef, useState, useCallback, useMemo } from 'react'
import { Play, Pause, RotateCcw, Download, Film, Volume2 } from 'lucide-react'
import api from '../services/api'
import toast from 'react-hot-toast'

function hexToRgba(hex, alpha = 1) {
  const clean = (hex || '#0f172a').replace('#', '')
  const full = clean.length === 3 ? clean.split('').map((c) => c + c).join('') : clean
  const num = parseInt(full, 16)
  if (Number.isNaN(num)) return `rgba(15, 23, 42, ${alpha})`
  const r = (num >> 16) & 255
  const g = (num >> 8) & 255
  const b = num & 255
  return `rgba(${r}, ${g}, ${b}, ${alpha})`
}

function wrapCanvasLines(ctx, text, maxWidth, maxLines = 4) {
  const words = String(text || '').trim().split(/\s+/).filter(Boolean)
  if (words.length === 0) return []
  const lines = []
  let current = words[0]
  for (let i = 1; i < words.length; i += 1) {
    const test = `${current} ${words[i]}`
    if (ctx.measureText(test).width <= maxWidth) {
      current = test
    } else {
      lines.push(current)
      current = words[i]
      if (lines.length >= maxLines - 1) {
        // Append remaining words onto last allowed line if space permits
        const rest = words.slice(i + 1).join(' ')
        current = rest ? `${current} ${rest}` : current
        break
      }
    }
  }
  lines.push(current)
  return lines.slice(0, maxLines)
}

function drawRoundedRect(ctx, x, y, w, h, r) {
  const radius = Math.min(r, w / 2, h / 2)
  ctx.beginPath()
  ctx.moveTo(x + radius, y)
  ctx.lineTo(x + w - radius, y)
  ctx.quadraticCurveTo(x + w, y, x + w, y + radius)
  ctx.lineTo(x + w, y + h - radius)
  ctx.quadraticCurveTo(x + w, y + h, x + w - radius, y + h)
  ctx.lineTo(x + radius, y + h)
  ctx.quadraticCurveTo(x, y + h, x, y + h - radius)
  ctx.lineTo(x, y + radius)
  ctx.quadraticCurveTo(x, y, x + radius, y)
  ctx.closePath()
}

function pickSupportedRecorderMime() {
  if (typeof window === 'undefined' || typeof MediaRecorder === 'undefined') return null
  const candidates = [
    'video/mp4;codecs=avc1.42E01E',
    'video/mp4',
    'video/webm;codecs=vp9',
    'video/webm;codecs=vp8',
    'video/webm',
  ]
  if (typeof MediaRecorder.isTypeSupported !== 'function') return 'video/webm'
  for (const mime of candidates) {
    try {
      if (MediaRecorder.isTypeSupported(mime)) return mime
    } catch {
      // continue checking
    }
  }
  return null
}

export default function ReelPlayer({ reel, businessName }) {
  const canvasRef = useRef(null)
  const bgImageRef = useRef(null)
  const rafRef = useRef(null)
  const recorderRef = useRef(null)
  const exportCancelledRef = useRef(false)

  const [playing, setPlaying] = useState(true)
  const [elapsed, setElapsed] = useState(0)
  const [exporting, setExporting] = useState(false)
  const [exportProgress, setExportProgress] = useState(0)

  const scenes = useMemo(() => reel?.scenes || [], [reel])
  const totalDuration = useMemo(() => {
    const sum = scenes.reduce((acc, s) => acc + Number(s.duration_sec || 3), 0)
    return sum > 0 ? sum : Number(reel?.duration_seconds || 15)
  }, [scenes, reel])

  // Compute scene cumulative time windows
  const sceneTimeline = useMemo(() => {
    let cursor = 0
    return scenes.map((sc) => {
      const dur = Number(sc.duration_sec || 3)
      const item = { ...sc, start: cursor, end: cursor + dur, dur }
      cursor += dur
      return item
    })
  }, [scenes])

  const activeSceneIndex = useMemo(() => {
    if (!sceneTimeline.length) return 0
    const idx = sceneTimeline.findIndex((s) => elapsed >= s.start && elapsed < s.end)
    return idx >= 0 ? idx : sceneTimeline.length - 1
  }, [sceneTimeline, elapsed])

  const activeScene = sceneTimeline[activeSceneIndex] || null

  // Preload Imagen background if provided
  useEffect(() => {
    bgImageRef.current = null
    if (!reel?.background_data_url) return
    const img = new Image()
    img.onload = () => { bgImageRef.current = img }
    img.src = reel.background_data_url
  }, [reel?.background_data_url])

  // Reset playback when new reel is generated
  useEffect(() => {
    setElapsed(0)
    setPlaying(true)
  }, [reel?.reel_id])

  const drawFrameAt = useCallback((timeSec) => {
    const canvas = canvasRef.current
    if (!canvas || !reel || !sceneTimeline.length) return
    let ctx = null
    try {
      ctx = canvas.getContext('2d')
    } catch {
      return
    }
    if (!ctx) return

    const w = reel.width || 720
    const h = reel.height || 1280
    if (canvas.width !== w || canvas.height !== h) {
      canvas.width = w
      canvas.height = h
    }

    const palette = reel.palette || {}
    const bgTop = palette.bg_top || '#1e1b4b'
    const bgBot = palette.bg_bottom || '#4f46e5'
    const cardCol = palette.card || '#0f172a'
    const accentCol = palette.accent || '#10b981'
    const badgeBg = palette.badge_bg || '#f59e0b'
    const badgeText = palette.badge_text || '#0f172a'
    const textMain = palette.text_main || '#ffffff'
    const textMuted = palette.text_muted || '#cbd5e1'

    const tClamped = Math.max(0, Math.min(totalDuration, timeSec))
    let sIdx = sceneTimeline.findIndex((s) => tClamped >= s.start && tClamped < s.end)
    if (sIdx < 0) sIdx = sceneTimeline.length - 1
    const sc = sceneTimeline[sIdx]
    const localP = Math.max(0, Math.min(1, (tClamped - sc.start) / Math.max(0.1, sc.dur)))
    const easeIn = Math.min(1, localP / 0.22)
    const eased = 1 - Math.pow(1 - easeIn, 3)

    // 1. Background layer (AI image with Ken Burns zoom or animated gradient)
    if (bgImageRef.current) {
      const zoom = 1 + localP * 0.08
      const dw = w * zoom
      const dh = h * zoom
      const dx = (w - dw) / 2
      const dy = (h - dh) / 2
      ctx.drawImage(bgImageRef.current, dx, dy, dw, dh)
      ctx.fillStyle = 'rgba(10, 15, 30, 0.52)'
      ctx.fillRect(0, 0, w, h)
    } else {
      const grad = ctx.createLinearGradient(0, 0, w * 0.25, h)
      grad.addColorStop(0, bgTop)
      grad.addColorStop(1, bgBot)
      ctx.fillStyle = grad
      ctx.fillRect(0, 0, w, h)

      // Animated bokeh orbs
      const drift = Math.sin((tClamped / totalDuration) * Math.PI * 2) * 35
      ctx.fillStyle = hexToRgba(accentCol, 0.22)
      ctx.beginPath()
      ctx.arc(w * 0.78 + drift, h * 0.16, Math.min(w, h) * 0.28, 0, Math.PI * 2)
      ctx.fill()

      ctx.fillStyle = hexToRgba(accentCol, 0.16)
      ctx.beginPath()
      ctx.arc(w * 0.18 - drift, h * 0.82, Math.min(w, h) * 0.32, 0, Math.PI * 2)
      ctx.fill()
    }

    const pad = Math.round(Math.min(w, h) * 0.068)
    const scale = Math.min(w, h) / 720

    // 2. Top Story/Reel Segmented Progress Bars
    const segY = Math.round(h * 0.045)
    const gap = Math.round(8 * scale)
    const segTotalW = w - pad * 2
    const segW = (segTotalW - gap * (sceneTimeline.length - 1)) / sceneTimeline.length
    const segH = Math.max(4, Math.round(6 * scale))

    for (let i = 0; i < sceneTimeline.length; i += 1) {
      const sx = pad + i * (segW + gap)
      ctx.fillStyle = 'rgba(255, 255, 255, 0.25)'
      drawRoundedRect(ctx, sx, segY, segW, segH, segH / 2)
      ctx.fill()

      const fillRatio = i < sIdx ? 1 : i === sIdx ? localP : 0
      if (fillRatio > 0) {
        ctx.fillStyle = accentCol
        drawRoundedRect(ctx, sx, segY, Math.max(segH, segW * fillRatio), segH, segH / 2)
        ctx.fill()
      }
    }

    // 3. Brand Top Bar
    const brandName = String(businessName || reel.business_name || '').toUpperCase()
    ctx.fillStyle = textMain
    ctx.font = `700 ${Math.round(22 * scale)}px system-ui, -apple-system, Segoe UI, sans-serif`
    ctx.fillText(brandName.slice(0, 34), pad, segY + Math.round(34 * scale))

    ctx.fillStyle = hexToRgba(textMuted, 0.9)
    ctx.font = `600 ${Math.round(15 * scale)}px system-ui, -apple-system, Segoe UI, sans-serif`
    ctx.fillText(`${reel.platform} · ${reel.aspect_ratio}`, pad, segY + Math.round(58 * scale))

    // 4. Main Animated Scene Card
    const slideOffset = sc.animation === 'slide_up' ? (1 - eased) * 42 * scale : 0
    const cardTop = Math.round(h * 0.14 + slideOffset)
    const cardBot = Math.round(h * 0.87 + slideOffset * 0.4)
    const cardH = cardBot - cardTop
    const cardW = w - pad * 2

    ctx.save()
    ctx.globalAlpha = 0.25 + 0.75 * eased
    ctx.fillStyle = hexToRgba(cardCol, 0.86)
    drawRoundedRect(ctx, pad, cardTop, cardW, cardH, Math.round(28 * scale))
    ctx.fill()
    ctx.lineWidth = Math.max(2, Math.round(3 * scale))
    ctx.strokeStyle = accentCol
    ctx.stroke()

    const innerX = pad + Math.round(w * 0.055)
    const innerW = w - innerX * 2
    let currY = cardTop + Math.round(cardH * 0.09)

    // Badge pill
    if (sc.badge) {
      const badgeTxt = String(sc.badge).toUpperCase().slice(0, 30)
      ctx.font = `800 ${Math.round(18 * scale)}px system-ui, -apple-system, Segoe UI, sans-serif`
      const bw = Math.min(innerW, ctx.measureText(badgeTxt).width + Math.round(34 * scale))
      const bh = Math.round(38 * scale)
      ctx.fillStyle = badgeBg
      drawRoundedRect(ctx, innerX, currY, bw, bh, Math.round(14 * scale))
      ctx.fill()
      ctx.fillStyle = badgeText
      ctx.fillText(badgeTxt, innerX + Math.round(17 * scale), currY + Math.round(25 * scale))
      currY += bh + Math.round(30 * scale)
    }

    // Scene Title
    if (sc.title) {
      ctx.fillStyle = accentCol
      ctx.font = `700 ${Math.round(19 * scale)}px system-ui, -apple-system, Segoe UI, sans-serif`
      ctx.fillText(String(sc.title).toUpperCase(), innerX, currY)
      currY += Math.round(42 * scale)
    }

    // Main Headline / Overlay Text
    const mainFontSize = Math.round((w > h ? 40 : 44) * scale)
    ctx.fillStyle = textMain
    ctx.font = `800 ${mainFontSize}px system-ui, -apple-system, Segoe UI, sans-serif`
    const mainLines = wrapCanvasLines(ctx, sc.overlay_text, innerW, 4)
    const mainLH = Math.round(mainFontSize * 1.24)
    for (const ln of mainLines) {
      ctx.fillText(ln, innerX, currY)
      currY += mainLH
    }
    currY += Math.round(18 * scale)

    // Supporting Subtext
    if (sc.subtext) {
      const subFontSize = Math.round(24 * scale)
      ctx.fillStyle = textMuted
      ctx.font = `500 ${subFontSize}px system-ui, -apple-system, Segoe UI, sans-serif`
      const subLines = wrapCanvasLines(ctx, sc.subtext, innerW, 3)
      const subLH = Math.round(subFontSize * 1.32)
      for (const ln of subLines) {
        ctx.fillText(ln, innerX, currY)
        currY += subLH
      }
    }

    // Bottom CTA Pill inside card
    const ctaText = String(reel.call_to_action || '').slice(0, 44)
    if (ctaText) {
      const ctaH = Math.round(52 * scale)
      const ctaY = cardBot - ctaH - Math.round(26 * scale)
      const pulse = sc.animation === 'cta_pop' ? 1 + Math.sin(localP * Math.PI * 4) * 0.02 : 1
      ctx.save()
      ctx.translate(innerX + innerW / 2, ctaY + ctaH / 2)
      ctx.scale(pulse, pulse)
      ctx.fillStyle = accentCol
      drawRoundedRect(ctx, -innerW / 2, -ctaH / 2, innerW, ctaH, Math.round(16 * scale))
      ctx.fill()
      ctx.fillStyle = '#0f172a'
      ctx.font = `800 ${Math.round(20 * scale)}px system-ui, -apple-system, Segoe UI, sans-serif`
      ctx.textAlign = 'center'
      ctx.fillText(ctaText, 0, Math.round(7 * scale))
      ctx.textAlign = 'left'
      ctx.restore()
    }

    ctx.restore()

    // 5. Bottom Caption / Footer hint
    if (reel.contact_info) {
      ctx.fillStyle = hexToRgba(textMain, 0.85)
      ctx.font = `500 ${Math.round(16 * scale)}px system-ui, -apple-system, Segoe UI, sans-serif`
      ctx.fillText(String(reel.contact_info).slice(0, 62), pad, h - Math.round(30 * scale))
    }
  }, [reel, sceneTimeline, totalDuration, businessName])

  // Render whenever elapsed changes
  useEffect(() => {
    drawFrameAt(elapsed)
  }, [elapsed, drawFrameAt])

  // Animation loop when playing (and not exporting)
  useEffect(() => {
    if (!playing || exporting || !reel) return undefined
    let lastTs = performance.now()
    const tick = (now) => {
      const dt = (now - lastTs) / 1000
      lastTs = now
      setElapsed((prev) => {
        const next = prev + dt
        return next >= totalDuration ? 0 : next
      })
      rafRef.current = requestAnimationFrame(tick)
    }
    rafRef.current = requestAnimationFrame(tick)
    return () => {
      if (rafRef.current) cancelAnimationFrame(rafRef.current)
    }
  }, [playing, exporting, reel, totalDuration])

  const triggerBlobDownload = (blob, filename) => {
    const url = window.URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = filename
    document.body.appendChild(a)
    a.click()
    a.remove()
    window.URL.revokeObjectURL(url)
  }

  const handleDownloadVideo = async () => {
    if (!reel) return
    const safeBiz = (businessName || reel.business_name || 'business').replace(/\s+/g, '_').toLowerCase()
    const safePlat = (reel.platform || 'reel').replace(/\s+/g, '_').toLowerCase()

    // Fast path: if backend encoded a browser-playable video and language is Latin-safe, download directly
    if (reel.video_browser_playable && reel.download_video_url && reel.language === 'English') {
      try {
        const apiPath = reel.download_video_url.replace(/^\/api/, '')
        const res = await api.get(apiPath, { responseType: 'blob' })
        const ext = reel.video_format || 'webm'
        triggerBlobDownload(res.data, `${safeBiz}_${safePlat}_reel.${ext}`)
        toast.success(`Downloaded ${reel.platform} reel video!`)
        return
      } catch {
        // Fall through to browser Canvas MediaRecorder export
      }
    }

    const canvas = canvasRef.current
    const supportedMime = pickSupportedRecorderMime()
    if (canvas && typeof canvas.captureStream === 'function' && supportedMime) {
      setPlaying(false)
      setExporting(true)
      setExportProgress(0)
      exportCancelledRef.current = false

      try {
        const stream = canvas.captureStream(30)
        const chunks = []
        const recorder = new MediaRecorder(stream, {
          mimeType: supportedMime,
          videoBitsPerSecond: 3_000_000,
        })
        recorderRef.current = recorder

        const finished = new Promise((resolve, reject) => {
          recorder.ondataavailable = (e) => {
            if (e.data && e.data.size > 0) chunks.push(e.data)
          }
          recorder.onstop = () => resolve()
          recorder.onerror = (e) => reject(e.error || new Error('Recording error'))
        })

        recorder.start(250)
        const startTime = performance.now()
        await new Promise((resolve) => {
          const step = (now) => {
            if (exportCancelledRef.current) {
              resolve()
              return
            }
            const t = (now - startTime) / 1000
            drawFrameAt(t)
            setElapsed(Math.min(totalDuration, t))
            setExportProgress(Math.min(99, Math.round((t / totalDuration) * 100)))
            if (t >= totalDuration) {
              resolve()
              return
            }
            requestAnimationFrame(step)
          }
          requestAnimationFrame(step)
        })

        if (recorder.state !== 'inactive') {
          recorder.stop()
        }
        await finished

        if (!exportCancelledRef.current && chunks.length > 0) {
          const ext = supportedMime.includes('mp4') ? 'mp4' : 'webm'
          const blob = new Blob(chunks, { type: supportedMime })
          triggerBlobDownload(blob, `${safeBiz}_${safePlat}_reel.${ext}`)
          setExportProgress(100)
          toast.success(`Reel video downloaded (.${ext.toUpperCase()})! Ready to post on ${reel.platform}.`)
        }
      } catch {
        // Fallback to server file if available
        if (reel.download_video_url) {
          const apiPath = reel.download_video_url.replace(/^\/api/, '')
          const res = await api.get(apiPath, { responseType: 'blob' })
          const ext = reel.video_format || 'mp4'
          triggerBlobDownload(res.data, `${safeBiz}_${safePlat}_reel.${ext}`)
          toast.success(`Reel video downloaded (.${ext.toUpperCase()})!`)
        } else {
          toast.error('Video recording is not supported in this browser.')
        }
      } finally {
        setExporting(false)
        setExportProgress(0)
        setPlaying(true)
      }
      return
    }

    // Fallback when MediaRecorder is unavailable (e.g. test/headless)
    if (reel.download_video_url) {
      try {
        const apiPath = reel.download_video_url.replace(/^\/api/, '')
        const res = await api.get(apiPath, { responseType: 'blob' })
        const ext = reel.video_format || 'webm'
        triggerBlobDownload(res.data, `${safeBiz}_${safePlat}_reel.${ext}`)
        toast.success(`Reel video downloaded (.${ext.toUpperCase()})!`)
        return
      } catch {
        // fall through
      }
    }

    // Last-resort fallback: download current scene preview image
    if (activeScene?.preview_data_url) {
      const a = document.createElement('a')
      a.href = activeScene.preview_data_url
      a.download = `${safeBiz}_${safePlat}_scene.png`
      document.body.appendChild(a)
      a.click()
      a.remove()
      toast.success('Downloaded reel storyboard frame.')
    }
  }

  const formatSec = (s) => {
    const whole = Math.max(0, Math.floor(s))
    return `0:${String(whole).padStart(2, '0')}`
  }

  const isLandscape = (reel?.width || 720) > (reel?.height || 1280)

  return (
    <div className="card space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-sm font-bold text-slate-900 flex items-center gap-1.5">
            <Film size={16} className="text-primary-600" /> {reel.platform_format_label}
          </h3>
          <p className="text-[11px] text-slate-500">
            {reel.style_label} · {Math.round(totalDuration)}s · {reel.language}
          </p>
        </div>
        <span className="px-2.5 py-1 rounded-full bg-primary-50 text-primary-700 text-[11px] font-bold">
          {reel.aspect_ratio} Ready
        </span>
      </div>

      {/* Animated Canvas Preview */}
      <div className="rounded-2xl bg-slate-900 p-3 flex items-center justify-center overflow-hidden">
        <canvas
          ref={canvasRef}
          aria-label={`${reel.business_name} ${reel.platform} reel video preview`}
          className={`rounded-xl shadow-lg bg-slate-950 ${
            isLandscape ? 'w-full max-h-[360px] object-contain' : 'max-h-[480px] w-auto object-contain'
          }`}
        />
      </div>

      {/* Playback Controls & Scene Selector */}
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
        <div className="flex items-center gap-1.5">
          <button
            type="button"
            onClick={() => setPlaying((p) => !p)}
            disabled={exporting}
            className="btn-secondary py-1.5 px-3 text-xs"
          >
            {playing ? <Pause size={14} /> : <Play size={14} />}
            {playing ? 'Pause' : 'Play'}
          </button>
          <button
            type="button"
            onClick={() => { setElapsed(0); setPlaying(true) }}
            disabled={exporting}
            className="btn-secondary py-1.5 px-2.5 text-xs"
            title="Restart reel"
          >
            <RotateCcw size={14} />
          </button>
          <span className="ml-1 font-mono text-slate-500">
            {formatSec(elapsed)} / {formatSec(totalDuration)}
          </span>
        </div>

        <div className="flex items-center gap-1">
          {sceneTimeline.map((sc, idx) => (
            <button
              key={sc.scene_number || idx}
              type="button"
              disabled={exporting}
              onClick={() => { setElapsed(sc.start); setPlaying(true) }}
              className={`px-2 py-1 rounded-lg text-[11px] font-bold border transition-colors ${
                idx === activeSceneIndex
                  ? 'bg-primary-600 text-white border-primary-600'
                  : 'bg-white text-slate-600 border-slate-200 hover:bg-slate-50'
              }`}
            >
              S{idx + 1}
            </button>
          ))}
        </div>
      </div>

      {/* Active Scene Voiceover Bar */}
      {activeScene?.voiceover && (
        <div className="p-3 rounded-xl bg-slate-50 border border-slate-200 text-xs text-slate-700 flex items-start gap-2">
          <Volume2 size={15} className="text-primary-600 shrink-0 mt-0.5" />
          <div>
            <span className="font-bold text-slate-900">Scene {activeSceneIndex + 1} Voiceover: </span>
            <span>{activeScene.voiceover}</span>
          </div>
        </div>
      )}

      {/* Export Progress Bar */}
      {exporting && (
        <div className="space-y-1.5">
          <div className="flex items-center justify-between text-xs font-semibold text-primary-700">
            <span>Rendering downloadable reel video...</span>
            <span>{exportProgress}%</span>
          </div>
          <div className="w-full h-2 rounded-full bg-slate-200 overflow-hidden">
            <div
              className="h-full bg-primary-600 transition-all duration-150"
              style={{ width: `${exportProgress}%` }}
            />
          </div>
        </div>
      )}

      <div className="flex flex-wrap gap-2">
        <button
          type="button"
          onClick={handleDownloadVideo}
          disabled={exporting}
          className="btn-primary flex-1 text-xs py-2.5"
        >
          <Download size={15} />
          {exporting ? `Exporting Video (${exportProgress}%)...` : `Download ${reel.platform} Reel Video`}
        </button>
        {exporting && (
          <button
            type="button"
            onClick={() => {
              exportCancelledRef.current = true
              if (recorderRef.current && recorderRef.current.state !== 'inactive') {
                recorderRef.current.stop()
              }
            }}
            className="btn-secondary text-xs py-2.5"
          >
            Cancel
          </button>
        )}
      </div>
    </div>
  )
}
