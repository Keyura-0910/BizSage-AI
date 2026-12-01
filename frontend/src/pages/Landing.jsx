import React from 'react'
import { Link } from 'react-router-dom'
import { Receipt, BarChart3, Package, MessageSquare, ArrowRight, ShieldCheck } from 'lucide-react'

export default function Landing() {
  return (
    <div className="min-h-screen bg-gradient-to-b from-slate-50 via-white to-primary-50/30">
      <nav className="max-w-6xl mx-auto px-6 py-5 flex items-center justify-between">
        <div className="flex items-center gap-2.5">
          <div className="w-9 h-9 rounded-xl bg-primary-600 text-white flex items-center justify-center font-bold">
            B
          </div>
          <span className="font-bold text-lg text-slate-900">BizSage AI</span>
        </div>
        <div className="flex items-center gap-3">
          <Link to="/login" className="btn-secondary">Sign In</Link>
          <Link to="/register" className="btn-primary">Get Started</Link>
        </div>
      </nav>

      <main className="max-w-6xl mx-auto px-6 py-14 sm:py-20">
        <div className="max-w-3xl">
          <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-primary-50 text-primary-700 text-xs font-bold mb-5">
            <ShieldCheck size={14} /> Verified Receipt OCR & Deterministic Analytics
          </span>
          <h1 className="text-4xl sm:text-5xl font-extrabold text-slate-900 tracking-tight leading-tight">
            Turn Business Receipts Into Live Sales, Inventory & AI Decisions
          </h1>
          <p className="text-lg text-slate-600 mt-4 leading-relaxed">
            Upload JPG, PNG, or PDF receipts. Extract line items with OpenCV + Gemini Vision / Tesseract,
            review every price before saving, and track real-time stock, revenue, and forecasts.
          </p>
          <div className="flex flex-wrap gap-3 mt-8">
            <Link to="/register" className="btn-primary px-6 py-3 text-base">
              Launch Workspace <ArrowRight size={18} />
            </Link>
            <Link to="/login" className="btn-secondary px-6 py-3 text-base">
              Sign In to Dashboard
            </Link>
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5 mt-16">
          {[
            { icon: Receipt, title: 'Smart Receipt OCR', desc: 'OpenCV preprocessing, PDF support, Gemini Vision & Tesseract fallback with editable review.' },
            { icon: BarChart3, title: 'Live BI Dashboard', desc: 'Daily, weekly & monthly revenue, top & slow products, and category breakdowns.' },
            { icon: Package, title: 'Inventory Control', desc: 'Auto stock updates on confirmed receipts plus physical audit verification & stock-out alerts.' },
            { icon: MessageSquare, title: 'Grounded AI Advisor', desc: 'Ask questions backed strictly by your SQLite database records—never invented numbers.' },
          ].map((f) => (
            <div key={f.title} className="card">
              <div className="w-10 h-10 rounded-xl bg-primary-50 text-primary-600 flex items-center justify-center mb-3">
                <f.icon size={20} />
              </div>
              <h3 className="font-bold text-slate-900 text-sm">{f.title}</h3>
              <p className="text-xs text-slate-500 mt-1.5 leading-relaxed">{f.desc}</p>
            </div>
          ))}
        </div>
      </main>
    </div>
  )
}
