import React from 'react'
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import Receipts from '../pages/Receipts'

const mockPost = vi.fn()
const mockGet = vi.fn()

vi.mock('../services/api', () => ({
  default: {
    get: (...args) => mockGet(...args),
    post: (...args) => mockPost(...args),
    put: vi.fn(),
    delete: vi.fn(),
  },
}))

vi.mock('../context/BusinessContext', () => ({
  useBusiness: () => ({
    activeBusiness: { id: 1, business_name: 'Demo Mart', business_type: 'grocery', currency: 'INR' },
    currencySymbol: '₹',
  }),
}))

describe('Receipts OCR & Confirmation Workflow', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    mockGet.mockImplementation((url) => {
      if (url === '/receipts/ocr-status') {
        return Promise.resolve({
          data: {
            gemini_vision: { configured: false, model: 'gemini-3.5-flash-lite' },
            tesseract: { available: false },
            pdf_support: true,
          },
        })
      }
      if (url === '/receipts') {
        return Promise.resolve({ data: [] })
      }
      return Promise.resolve({ data: [] })
    })
  })

  it('renders upload dropzone and OCR diagnostics', async () => {
    render(
      <MemoryRouter>
        <Receipts />
      </MemoryRouter>
    )
    expect(await screen.findByText(/Drag & Drop Receipt Images or PDFs/i)).toBeInTheDocument()
    expect(await screen.findByText(/No Confirmed Receipts Yet/i)).toBeInTheDocument()
  })

  it('processes an uploaded receipt and allows editing & confirming line items', async () => {
    mockPost.mockImplementation((url) => {
      if (url === '/receipts/process') {
        return Promise.resolve({
          data: {
            success: true,
            upload_id: '11111111-1111-1111-1111-111111111111',
            file_hash: 'abc123',
            filename: 'receipt.png',
            duplicate_warning: { is_duplicate: false },
            structured_data: {
              merchant_name: 'Sunrise Store',
              receipt_number: 'INV-88',
              transaction_date: '2026-11-28',
              transaction_time: '12:30',
              transaction_type: 'sale',
              currency: 'INR',
              subtotal: 120,
              tax: 6,
              discount: 0,
              total_amount: 126,
              payment_method: 'UPI',
              items: [
                {
                  product_name: 'Basmati Rice',
                  category: 'Grains',
                  quantity: 2,
                  unit_price: 60,
                  total_price: 120,
                  confidence: 92,
                  uncertain: false,
                },
              ],
              raw_ocr_text: 'Sunrise Store Basmati Rice 2 x 60 = 120',
              overall_confidence: 92,
              uncertain_fields: [],
              ocr_engine: 'gemini:gemini--flash',
            },
          },
        })
      }
      if (url === '/receipts/confirm') {
        return Promise.resolve({ data: { id: 10 } })
      }
      return Promise.resolve({ data: {} })
    })

    const { container } = render(
      <MemoryRouter>
        <Receipts />
      </MemoryRouter>
    )

    const input = container.querySelector('input[type="file"]')
    const file = new File([new Uint8Array([137, 80, 78, 71])], 'receipt.png', { type: 'image/png' })
    fireEvent.change(input, { target: { files: [file] } })

    expect(await screen.findByDisplayValue('Sunrise Store')).toBeInTheDocument()
    expect(screen.getByDisplayValue('Basmati Rice')).toBeInTheDocument()

    const confirmBtn = screen.getByRole('button', { name: /Confirm & Save to Database/i })
    fireEvent.click(confirmBtn)

    await waitFor(() => {
      expect(mockPost).toHaveBeenCalledWith(
        '/receipts/confirm',
        expect.objectContaining({
          merchant_name: 'Sunrise Store',
          receipt_number: 'INV-88',
          total_amount: 126,
        })
      )
    })
  })
})
