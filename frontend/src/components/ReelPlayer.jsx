import React, { useEffect, useRef, useState, useCallback, useMemo } from 'react'
import { Play, Pause, RotateCcw, Download, Film, Volume2, VolumeX } from 'lucide-react'
import api from '../services/api'
import toast from 'react-hot-toast'
import { getSocialStrings } from '../utils/socialI18n'

const LANG_BCP47 = {
  English: 'en-IN',
  Hindi: 'hi-IN',
  Marathi: 'mr-IN',
}

function pickVoiceForLanguage(language) {
  if (typeof window === 'undefined' || !('speechSynthesis' in window)) return null
  const voices = window.speechSynthesis.getVoices?.() || []
  if (!voices.length) return null
  const target = (LANG_BCP47[language] || 'en-IN').toLowerCase()
  const prefix = target.split('-')[0]
  return (
    voices.find((v) => v.lang?.toLowerCase() === target) ||
    voices.find((v) => v.lang?.toLowerCase().startsWith(prefix)) ||
    (language === 'Marathi' ? voices.find((v) => v.lang?.toLowerCase().startsWith('hi')) : null) ||
    null
  )
}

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
    'video/webm;codecs=vp9,opus',
    'video/webm;codecs=vp8,opus',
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

export default function ReelPlayer({ reel, businessName, uiLanguage }) {
  const canvasRef = useRef(null)
  const bgImageRef = useRef(null)
  const rafRef = useRef(null)
  const recorderRef = useRef(null)
  const exportCancelledRef = useRef(false)
  const audioElRef = useRef(null)
  const lastSpokenSceneRef = useRef(-1)

  const [playing, setPlaying] = useState(true)
  const [elapsed, setElapsed] = useState(0)
  const [exporting, setExporting] = useState(false)
  const [exportProgress, setExportProgress] = useState(0)
  const [voiceoverEnabled, setVoiceoverEnabled] = useState(reel?.include_voiceover !== false)
  const [audioDuration, setAudioDuration] = useState(0)

  const t = getSocialStrings(uiLanguage || reel?.language || 'English')

  const scenes = useMemo(() => reel?.scenes || [], [reel])
  const totalDuration = useMemo(() => {
    const sum = scenes.reduce((acc, s) => acc + Number(s.duration_sec || 3), 0)
    const base = sum > 0 ? sum : Number(reel?.duration_seconds || 20)
    return audioDuration > 0 ? Math.max(base, Math.ceil((audioDuration + 0.6) * 10) / 10) : base
  }, [scenes, reel, audioDuration])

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
  const audioSrc = reel?.voiceover_audio_data_url || reel?.voiceover_audio_url || null

  const stopSpeech = useCallback(() => {
    if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
      try {
        window.speechSynthesis.cancel()
      } catch {
        // ignore speech synthesis cancellation errors
      }
    }
    if (audioElRef.current) {
      try {
        audioElRef.current.pause()
      } catch {
        // ignore
      }
    }
  }, [])

  // Preload Imagen background if provided
  useEffect(() => {
    bgImageRef.current = null
    if (!reel?.background_data_url) return
    const img = new Image()
    img.onload = () => { bgImageRef.current = img }
    img.src = reel.background_data_url
  }, [reel?.background_data_url])

  // Reset playback & audio on new reel
  useEffect(() => {
    stopSpeech()
    lastSpokenSceneRef.current = -1
    setAudioDuration(0)
    setElapsed(0)
    setPlaying(true)
    setPlaying(true)
    setVoiceoverEnabled(reel?.include_voiceover !== false)
    return () => stopSpeech()
  }, [reel?.reel_id, reel?.include_voiceover, stopSpeech])

  // Sync TTS audio element or browser speechSynthesis during live playback
  useEffect(() => {
    if (!reel || !playing || exporting || !voiceoverEnabled) {
      stopSpeech()
      return
    }

    if (audioSrc && audioElRef.current) {
      const el = audioElRef.current
      if (el.paused) {
        el.currentTime = Math.min(elapsed, el.duration || elapsed)
        el.play().catch(() => {})
      }
      return
    }

    // Fallback: Browser Web Speech API for business-specific live voiceover preview
    if (
      typeof window !== 'undefined' &&
      'speechSynthesis' in window &&
      typeof SpeechSynthesisUtterance !== 'undefined' &&
      activeScene?.voiceover &&
      lastSpokenSceneRef.current !== activeSceneIndex
    ) {
      lastSpokenSceneRef.current = activeSceneIndex
      try {
        window.speechSynthesis.cancel()
        const utt = new SpeechSynthesisUtterance(activeScene.voiceover)
        utt.lang = LANG_BCP47[reel.language] || 'en-IN'
        const matchedVoice = pickVoiceForLanguage(reel.language)
        if (matchedVoice) utt.voice = matchedVoice
        utt.rate = 1.02
        window.speechSynthesis.speak(utt)
      } catch {
        // ignore in unsupported contexts
      }
    }
  }, [reel, playing, exporting, voiceoverEnabled, audioSrc, activeScene, activeSceneIndex, elapsed, stopSpeech])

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

    const brandName = String(businessName || reel.business_name || '').toUpperCase()
    ctx.fillStyle = textMain
    ctx.font = `700 ${Math.round(22 * scale)}px system-ui, -apple-system, Segoe UI, sans-serif`
    ctx.fillText(brandName.slice(0, 34), pad, segY + Math.round(34 * scale))

    ctx.fillStyle = hexToRgba(textMuted, 0.9)
    ctx.font = `600 ${Math.round(15 * scale)}px system-ui, -apple-system, Segoe UI, sans-serif`
    ctx.fillText(`${reel.platform} · ${reel.aspect_ratio}`, pad, segY + Math.round(58 * scale))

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

    if (sc.title) {
      ctx.fillStyle = accentCol
      ctx.font = `700 ${Math.round(19 * scale)}px system-ui, -apple-system, Segoe UI, sans-serif`
      ctx.fillText(String(sc.title).toUpperCase(), innerX, currY)
      currY += Math.round(42 * scale)
    }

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

    if (reel.contact_info) {
      ctx.fillStyle = hexToRgba(textMain, 0.85)
      ctx.font = `500 ${Math.round(16 * scale)}px system-ui, -apple-system, Segoe UI, sans-serif`
      ctx.fillText(String(reel.contact_info).slice(0, 62), pad, h - Math.round(30 * scale))
    }
  }, [reel, sceneTimeline, totalDuration, businessName])

  useEffect(() => {
    drawFrameAt(elapsed)
  }, [elapsed, drawFrameAt])

  useEffect(() => {
    if (!playing || exporting || !reel) return undefined
    let lastTs = performance.now()
    const tick = (now) => {
      const dt = (now - lastTs) / 1000
      lastTs = now
      setElapsed((prev) => {
        const next = prev + dt
        if (next >= totalDuration) {
          lastSpokenSceneRef.current = -1
          if (audioElRef.current) {
            audioElRef.current.currentTime = 0
          }
          return 0
        }
        return next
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
    stopSpeech()
    const safeBiz = (businessName || reel.business_name || 'business').replace(/\s+/g, '_').toLowerCase()
    const safePlat = (reel.platform || 'reel').replace(/\s+/g, '_').toLowerCase()

    if (reel.video_browser_playable && reel.download_video_url && reel.language === 'English' && !audioSrc) {
      try {
        const apiPath = reel.download_video_url.replace(/^\/api/, '')
        const res = await api.get(apiPath, { responseType: 'blob' })
        const ext = reel.video_format || 'webm'
        triggerBlobDownload(res.data, `${safeBiz}_${safePlat}_reel.${ext}`)
        toast.success(`Downloaded ${reel.platform} reel video!`)
        return
      } catch {
        // Fall through to canvas MediaRecorder export
      }
    }

    const canvas = canvasRef.current
    const supportedMime = pickSupportedRecorderMime()
    if (canvas && typeof canvas.captureStream === 'function' && supportedMime) {
      setPlaying(false)
      setExporting(true)
      setExportProgress(0)
      exportCancelledRef.current = false

      let audioCtx = null
      let audioSourceNode = null

      try {
        const canvasStream = canvas.captureStream(30)
        const tracks = [...canvasStream.getVideoTracks()]

        // Mix business voiceover audio directly into exported video stream when available
        if (voiceoverEnabled && audioSrc && typeof AudioContext !== 'undefined') {
          try {
            const resp = await fetch(audioSrc)
            const arrBuf = await resp.arrayBuffer()
            audioCtx = new AudioContext()
            const decoded = await audioCtx.decodeAudioData(arrBuf)
            const dest = audioCtx.createMediaStreamDestination()
            audioSourceNode = audioCtx.createBufferSource()
            audioSourceNode.buffer = decoded
            audioSourceNode.connect(dest)
            audioSourceNode.start(0)
            tracks.push(...dest.stream.getAudioTracks())
          } catch {
            // Continue with video-only track if audio decode fails
          }
        }

        const combinedStream = new MediaStream(tracks)
        const chunks = []
        const recorder = new MediaRecorder(combinedStream, {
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
            const tSec = (now - startTime) / 1000
            drawFrameAt(tSec)
            setElapsed(Math.min(totalDuration, tSec))
            setExportProgress(Math.min(99, Math.round((tSec / totalDuration) * 100)))
            if (tSec >= totalDuration) {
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
          toast.success(`Reel video downloaded (.${ext.toUpperCase()})!`)
        }
      } catch {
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
        if (audioSourceNode) {
          try { audioSourceNode.stop() } catch { /* ignore */ }
        }
        if (audioCtx) {
          try { await audioCtx.close() } catch { /* ignore */ }
        }
        setExporting(false)
        setExportProgress(0)
        lastSpokenSceneRef.current = -1
        setPlaying(true)
      }
      return
    }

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

    if (activeScene?.preview_data_url) {
      const a = document.createElement('a')
      a.href = activeScene.preview_data_url
      a.download = `${safeBiz}_${safePlat}_scene.png`
      document.body.appendChild(a)
      a.click()
      a.remove()
    }
  }

  const formatSec = (s) => {
    const whole = Math.max(0, Math.floor(s))
    return `0:${String(whole).padStart(2, '0')}`
  }

  const isLandscape = (reel?.width || 720) > (reel?.height || 1280)

  return (
    <div className="card space-y-4">
      {audioSrc && (
        <audio
          ref={audioElRef}
          src={audioSrc}
          preload="auto"
          onLoadedMetadata={(e) => {
            const d = e.currentTarget?.duration
            if (Number.isFinite(d) && d > 0) setAudioDuration(d)
          }}
          className="hidden"
        />
      )}

      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-sm font-bold text-slate-900 flex items-center gap-1.5">
            <Film size={16} className="text-primary-600" /> {reel.platform_format_label}
          </h3>
          <p className="text-[11px] text-slate-500">
            {t.styles?.[reel.style] || reel.style_label} · {Math.round(totalDuration)}s · {reel.language}
          </p>
        </div>
        <span className="px-2.5 py-1 rounded-full bg-primary-50 text-primary-700 text-[11px] font-bold">
          {t.readyBadge(reel.aspect_ratio)}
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

      {/* Playback & Voiceover Controls */}
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
        <div className="flex flex-wrap items-center gap-1.5">
          <button
            type="button"
            onClick={() => setPlaying((p) => !p)}
            disabled={exporting}
            className="btn-secondary py-1.5 px-3 text-xs"
          >
            {playing ? <Pause size={14} /> : <Play size={14} />}
            {playing ? t.pause : t.play}
          </button>
          <button
            type="button"
            onClick={() => {
              lastSpokenSceneRef.current = -1
              if (audioElRef.current) audioElRef.current.currentTime = 0
              setElapsed(0)
              setPlaying(true)
            }}
            disabled={exporting}
            className="btn-secondary py-1.5 px-2.5 text-xs"
            title={t.restart}
          >
            <RotateCcw size={14} />
          </button>
          <button
            type="button"
            onClick={() => {
              setVoiceoverEnabled((v) => {
                if (v) stopSpeech()
                return !v
              })
            }}
            disabled={exporting}
            className={`py-1.5 px-2.5 rounded-xl border text-xs font-semibold inline-flex items-center gap-1 ${
              voiceoverEnabled
                ? 'bg-emerald-50 border-emerald-300 text-emerald-800'
                : 'bg-slate-50 border-slate-200 text-slate-600'
            }`}
          >
            {voiceoverEnabled ? <Volume2 size={14} /> : <VolumeX size={14} />}
            {voiceoverEnabled ? t.voiceoverOn : t.voiceoverOff}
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
              onClick={() => {
                lastSpokenSceneRef.current = -1
                setElapsed(sc.start)
                setPlaying(true)
              }}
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
            <span className="font-bold text-slate-900">{t.activeSceneVoiceover(activeSceneIndex + 1)} </span>
            <span>{activeScene.voiceover}</span>
          </div>
        </div>
      )}

      {/* Export Progress Bar */}
      {exporting && (
        <div className="space-y-1.5">
          <div className="flex items-center justify-between text-xs font-semibold text-primary-700">
            <span>{t.renderingVideo}</span>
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
          aria-label={`Download ${reel.platform} Reel Video`}
          onClick={handleDownloadVideo}
          disabled={exporting}
          className="btn-primary flex-1 text-xs py-2.5"
        >
          <Download size={15} />
          {exporting ? t.exportingVideo(exportProgress) : t.downloadReelVideo(t.platforms?.[reel.platform] || reel.platform)}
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
            {t.cancel}
          </button>
        )}
      </div>
    </div>
  )
}
