import React, { useState } from 'react'
import { Send, Bot, User as UserIcon } from 'lucide-react'
import api from '../services/api'
import { useBusiness } from '../context/BusinessContext'
import NoBusiness from '../components/NoBusiness'
import PageHeader from '../components/PageHeader'
import LanguageSelector from '../components/LanguageSelector'
import toast from 'react-hot-toast'

const SUGGESTED_QUESTIONS = [
  'Which products generated the highest revenue?',
  'Which products sold the most this month?',
  'Which products are selling slowly?',
  'Which products may run out of stock?',
  'What was the revenue last week?',
  'Which product category is performing best?',
  'What business actions should I consider?',
]

export default function AskAI() {
  const { activeBusiness } = useBusiness()
  const [messages, setMessages] = useState([
    {
      role: 'assistant',
      text: 'Ask me any question about your revenue, top/slow products, stock-out risks, or category performance. Every answer is grounded in your database.',
    },
  ])
  const [input, setInput] = useState('')
  const [language, setLanguage] = useState('English')
  const [loading, setLoading] = useState(false)

  if (!activeBusiness) return <NoBusiness />

  const sendMessage = async (textToSend) => {
    const msg = (textToSend ?? input).trim()
    if (!msg || loading) return
    setMessages((prev) => [...prev, { role: 'user', text: msg }])
    if (!textToSend) setInput('')
    setLoading(true)
    try {
      const res = await api.post('/chat', { business_id: activeBusiness.id, message: msg, language })
      setMessages((prev) => [...prev, { role: 'assistant', text: res.data.reply }])
    } catch {
      toast.error('Failed to get AI response')
      setMessages((prev) => [...prev, { role: 'assistant', text: 'Unable to reach the AI assistant right now.' }])
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="space-y-4 max-w-4xl">
      <PageHeader
        title="Ask Business Assistant"
        subtitle="Answers are strictly computed from your verified SQLite database metrics."
        actions={<LanguageSelector value={language} onChange={setLanguage} />}
      />

      <div className="flex flex-wrap gap-2">
        {SUGGESTED_QUESTIONS.map((q) => (
          <button
            key={q}
            onClick={() => sendMessage(q)}
            className="px-3 py-1.5 rounded-full bg-white border border-slate-200 text-xs font-medium text-slate-700 hover:border-primary-400 hover:text-primary-700 transition-colors"
          >
            {q}
          </button>
        ))}
      </div>

      <div className="card flex flex-col h-[500px]">
        <div className="flex-1 overflow-y-auto space-y-4 pr-1">
          {messages.map((m, i) => (
            <div key={i} className={`flex gap-3 ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}>
              {m.role === 'assistant' && (
                <div className="w-8 h-8 rounded-xl bg-primary-50 text-primary-600 flex items-center justify-center shrink-0">
                  <Bot size={16} />
                </div>
              )}
              <div
                className={`max-w-[80%] rounded-2xl px-4 py-2.5 text-sm whitespace-pre-line ${
                  m.role === 'user'
                    ? 'bg-primary-600 text-white'
                    : 'bg-slate-100 text-slate-800'
                }`}
              >
                {m.text}
              </div>
              {m.role === 'user' && (
                <div className="w-8 h-8 rounded-xl bg-slate-200 text-slate-700 flex items-center justify-center shrink-0">
                  <UserIcon size={16} />
                </div>
              )}
            </div>
          ))}
          {loading && <p className="text-xs text-slate-400 italic">Analyzing business records...</p>}
        </div>

        <form
          onSubmit={(e) => { e.preventDefault(); sendMessage() }}
          className="flex gap-2 pt-3 mt-3 border-t border-slate-100"
        >
          <input
            className="input-field"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask about revenue, stock-out risks, slow products..."
          />
          <button type="submit" disabled={loading || !input.trim()} className="btn-primary">
            <Send size={16} />
          </button>
        </form>
      </div>
    </div>
  )
}
