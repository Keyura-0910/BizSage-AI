import React from 'react'
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import CampaignPlanner from '../pages/CampaignPlanner'
import SocialGenerator from '../pages/SocialGenerator'
import Settings from '../pages/Settings'

const mockGet = vi.fn()
const mockPost = vi.fn()
const mockDelete = vi.fn()

vi.mock('../services/api', () => ({
  default: {
    get: (...args) => mockGet(...args),
    post: (...args) => mockPost(...args),
    delete: (...args) => mockDelete(...args),
  },
}))

vi.mock('../context/AuthContext', () => ({
  useAuth: () => ({ user: { name: 'Shweta', email: 'owner@example.com' }, logout: vi.fn() }),
}))

vi.mock('../context/BusinessContext', () => ({
  useBusiness: () => ({
    activeBusiness: { id: 1, business_name: 'Sahyadri Mart', business_type: 'grocery', currency: 'INR' },
    currencySymbol: '₹',
  }),
}))

describe('Additional Features UI', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    mockGet.mockResolvedValue({
      data: [{ id: 10, name: 'Indrayani Rice', current_stock: 25, unit: 'kg' }],
    })
  })

  it('generates an advisory campaign and shows validation', async () => {
    mockPost.mockResolvedValueOnce({
      data: {
        campaign_title: 'Sahyadri Mart — Indrayani Rice Spotlight Campaign',
        campaign_objective: 'Boost sales',
        target_audience: 'Local families',
        promotional_strategy: 'Promote on Instagram',
        suggested_discount: '10% off',
        recommended_channels: ['Instagram'],
        campaign_duration: '14 days',
        budget: { total: 2000, currency: 'INR' },
        estimated_impact: { summary: 'Estimated +9% lift', is_estimate: true },
        potential_risks: ['Monitor stock'],
        execution_plan: ['Step 1'],
        validation: { status: 'valid', warnings: [] },
        language: 'English',
      },
    })

    render(
      <MemoryRouter>
        <CampaignPlanner />
      </MemoryRouter>
    )

    const btn = await screen.findByRole('button', { name: /Generate Campaign Plan/i })
    fireEvent.click(btn)

    expect(await screen.findByText(/Indrayani Rice Spotlight Campaign/i)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Generate Social Media Content/i })).toBeInTheDocument()
  })

  it('generates platform-specific social content with poster and supports independent poster regeneration', async () => {
    mockPost.mockImplementation((url) => {
      if (url.includes('/social/generate')) {
        return Promise.resolve({
          data: {
            platform: 'LinkedIn',
            language: 'English',
            tone: 'Friendly',
            short_caption: 'Sahyadri Mart: Indrayani Rice available now',
            detailed_caption: 'Detailed post',
            promotional_message: 'Promo',
            advertisement_copy: 'Ad copy',
            hashtags: ['#SahyadriMart'],
            call_to_action: 'Message us now',
          },
        })
      }
      if (url.includes('/posters/generate')) {
        return Promise.resolve({
          data: {
            poster_id: '11111111-1111-1111-1111-111111111111',
            business_name: 'Sahyadri Mart',
            headline: 'Sahyadri Mart Special',
            layout_label: 'LinkedIn Post (1200×628)',
            style_label: 'Modern Indigo',
            source: 'programmatic_poster_engine',
            image_data_url: 'data:image/png;base64,iVBORw0KGgo=',
          },
        })
      }
      return Promise.resolve({ data: {} })
    })

    render(
      <MemoryRouter>
        <SocialGenerator />
      </MemoryRouter>
    )

    fireEvent.click(await screen.findByRole('button', { name: 'LinkedIn' }))
    const langSelect = screen.getByLabelText('Output Language')
    const optionValues = Array.from(langSelect.querySelectorAll('option')).map((o) => o.value)
    expect(optionValues).toEqual(['English'])
    fireEvent.click(screen.getByRole('button', { name: /Generate LinkedIn Content & Poster/i }))

    await waitFor(() => {
      expect(mockPost).toHaveBeenCalledWith(
        '/businesses/1/social/generate',
        expect.objectContaining({ platform: 'LinkedIn', language: 'English' })
      )
      expect(mockPost).toHaveBeenCalledWith(
        '/businesses/1/posters/generate',
        expect.objectContaining({ platform: 'LinkedIn', language: 'English' })
      )
    })
    expect(await screen.findByText(/Indrayani Rice available now/i)).toBeInTheDocument()
    expect(await screen.findByAltText(/Sahyadri Mart promotional poster/i)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Download PNG/i })).toBeInTheDocument()

    // Regenerate poster independently without re-calling social/generate
    fireEvent.click(screen.getByRole('button', { name: /Regenerate Poster/i }))
    await waitFor(() => {
      const socialCalls = mockPost.mock.calls.filter(([u]) => u.includes('/social/generate'))
      const posterCalls = mockPost.mock.calls.filter(([u]) => u.includes('/posters/generate'))
      expect(socialCalls).toHaveLength(1)
      expect(posterCalls).toHaveLength(2)
    })
  })

  it('switches to Reel & Video Generator tab and generates a business reel', async () => {
    mockPost.mockImplementation((url) => {
      if (url.includes('/reels/generate')) {
        return Promise.resolve({
          data: {
            reel_id: '22222222-2222-2222-2222-222222222222',
            platform: 'Facebook',
            platform_format_label: 'Facebook Reel (9:16 Vertical)',
            aspect_ratio: '9:16',
            width: 720,
            height: 1280,
            duration_seconds: 15,
            style_label: 'Modern Indigo',
            language: 'English',
            business_name: 'Sahyadri Mart',
            call_to_action: 'Shop now — DM or visit us today!',
            include_voiceover: true,
            voice_style: 'Warm & Friendly',
            voiceover_script: 'Welcome to Sahyadri Mart! Spotlight: Indrayani Rice.',
            caption: 'Upgrade your day with Indrayani Rice from Sahyadri Mart!',
            caption: 'Upgrade your day with Indrayani Rice from Sahyadri Mart!',
            hashtags: ['#Reels', '#SahyadriMart'],
            music_suggestion: 'Warm Acoustic Groove · 110 BPM',
            palette: {
              bg_top: '#1e1b4b',
              bg_bottom: '#4f46e5',
              card: '#0f172a',
              accent: '#10b981',
              badge_bg: '#f59e0b',
              badge_text: '#0f172a',
              text_main: '#ffffff',
              text_muted: '#cbd5e1',
            },
            scenes: [
              {
                scene_number: 1,
                title: 'STOP & LOOK',
                overlay_text: 'Spotlight: Indrayani Rice',
                subtext: 'Sahyadri Mart · Grocery',
                voiceover: 'Upgrade your day with Indrayani Rice!',
                duration_sec: 7.5,
                animation: 'zoom_in',
              },
              {
                scene_number: 2,
                title: 'CLAIM YOURS TODAY',
                overlay_text: 'Shop now — DM or visit us today!',
                subtext: 'Sahyadri Mart',
                voiceover: 'Visit us today!',
                duration_sec: 7.5,
                animation: 'cta_pop',
              },
            ],
          },
        })
      }
      return Promise.resolve({ data: {} })
    })

    render(
      <MemoryRouter>
        <SocialGenerator />
      </MemoryRouter>
    )

    fireEvent.click(await screen.findByRole('tab', { name: /Reel & Video Generator/i }))
    fireEvent.click(screen.getByRole('button', { name: /Facebook Reels/i }))
    fireEvent.click(screen.getByRole('button', { name: /Generate Facebook Reel Video/i }))

    await waitFor(() => {
      expect(mockPost).toHaveBeenCalledWith(
        '/businesses/1/reels/generate',
        expect.objectContaining({ platform: 'Facebook', duration_seconds: 20 })
      )
    })

    expect(await screen.findByText(/Ready-to-Post Facebook Caption/i)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Download Facebook Reel Video/i })).toBeInTheDocument()
    expect(screen.getByText(/Business-Specific Voiceover Script/i)).toBeInTheDocument()
    expect(screen.getByText(/Reel Storyboard & Scene Voiceover/i)).toBeInTheDocument()
  })

  it('shows multilingual Hindi UI and loads social generation history', async () => {
    mockGet.mockImplementation((url) => {
      if (url.includes('/social/history')) {
        return Promise.resolve({
          data: [
            {
              id: 99,
              generation_type: 'caption',
              platform: 'Instagram',
              language: 'Hindi',
              title: 'Instagram · Indrayani Rice',
              summary: 'Sahyadri Mart पर Indrayani Rice उपलब्ध है',
              created_at: '2026-12-01T12:00:00',
              payload: {
                platform: 'Instagram',
                language: 'Hindi',
                tone: 'Friendly',
                short_caption: 'Sahyadri Mart पर Indrayani Rice उपलब्ध है',
                detailed_caption: 'विस्तृत कैप्शन',
                promotional_message: 'प्रचार संदेश',
                advertisement_copy: 'विज्ञापन कॉपी',
                hashtags: ['#SahyadriMart'],
                call_to_action: 'अभी ऑर्डर करें',
              },
            },
          ],
        })
      }
      return Promise.resolve({ data: [{ id: 10, name: 'Indrayani Rice', current_stock: 25, unit: 'kg' }] })
    })

    render(
      <MemoryRouter>
        <SocialGenerator />
      </MemoryRouter>
    )

    fireEvent.click(await screen.findByRole('tab', { name: /Reel & Video Generator/i }))
    fireEvent.change(await screen.findByLabelText('Output Language'), { target: { value: 'Hindi' } })
    expect(screen.getByText(/पोस्टर और कैप्शन जनरेटर/i)).toBeInTheDocument()

    fireEvent.click(screen.getByRole('tab', { name: /Generation History/i }))
    expect(await screen.findByText(/Instagram · Indrayani Rice/i)).toBeInTheDocument()
  })

  it('renders Settings page without any AI-related diagnostics', async () => {
    mockGet.mockResolvedValueOnce({
      data: {
        status: 'ok',
        database: 'connected',
        ocr: { gemini_vision: { configured: true, model: 'gemini-3.5-flash-lite' }, tesseract: { available: true, version: '5.3' }, pdf_support: true },
      },
    })

    render(
      <MemoryRouter>
        <Settings />
      </MemoryRouter>
    )

    expect(await screen.findByText('Online')).toBeInTheDocument()
    expect(screen.getByText('Sahyadri Mart')).toBeInTheDocument()
    expect(screen.queryByText(/Gemini/i)).not.toBeInTheDocument()
    expect(screen.queryByText(/Tesseract/i)).not.toBeInTheDocument()
    expect(screen.queryByText(/OCR/i)).not.toBeInTheDocument()
  })
})
