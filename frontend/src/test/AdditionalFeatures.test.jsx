import React from 'react'
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import CampaignPlanner from '../pages/CampaignPlanner'
import SocialGenerator from '../pages/SocialGenerator'

const mockGet = vi.fn()
const mockPost = vi.fn()

vi.mock('../services/api', () => ({
  default: {
    get: (...args) => mockGet(...args),
    post: (...args) => mockPost(...args),
  },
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
            language: 'Hindi',
            tone: 'Friendly',
            short_caption: 'Sahyadri Mart: Indrayani Rice उपलब्ध है',
            detailed_caption: 'Detailed post',
            promotional_message: 'Promo',
            advertisement_copy: 'Ad copy',
            hashtags: ['#SahyadriMart'],
            call_to_action: 'संपर्क करें',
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
    fireEvent.change(screen.getByLabelText('Output Language'), { target: { value: 'Hindi' } })
    fireEvent.click(screen.getByRole('button', { name: /Generate LinkedIn Content & Poster/i }))

    await waitFor(() => {
      expect(mockPost).toHaveBeenCalledWith(
        '/businesses/1/social/generate',
        expect.objectContaining({ platform: 'LinkedIn', language: 'Hindi' })
      )
      expect(mockPost).toHaveBeenCalledWith(
        '/businesses/1/posters/generate',
        expect.objectContaining({ platform: 'LinkedIn', language: 'Hindi' })
      )
    })
    expect(await screen.findByText(/Indrayani Rice उपलब्ध है/i)).toBeInTheDocument()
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
})
