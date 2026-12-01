// import React, { useState } from 'react'
// import { Link, useNavigate } from 'react-router-dom'
// import { useAuth } from '../context/AuthContext'
// import toast from 'react-hot-toast'

// export default function Register() {
//   const { register } = useAuth()
//   const navigate = useNavigate()
//   const [name, setName] = useState('')
//   const [email, setEmail] = useState('')
//   const [password, setPassword] = useState('')
//   const [loading, setLoading] = useState(false)

//   const handleSubmit = async (e) => {
//     e.preventDefault()
//     if (password.length < 6) {
//       toast.error('Password must be at least 6 characters')
//       return
//     }
//     setLoading(true)
//     try {
//       await register(name, email, password)
//       toast.success('Account created!')
//       navigate('/app/setup')
//     } catch (err) {
//       toast.error(err.response?.data?.detail || 'Registration failed')
//     } finally {
//       setLoading(false)
//     }
//   }

//   return (
//     <div className="min-h-screen flex items-center justify-center bg-slate-50 px-4">
//       <div className="card w-full max-w-md p-7">
//         <h1 className="text-2xl font-bold text-slate-900">Create Account</h1>
//         <p className="text-sm text-slate-500 mt-1">Set up your small-business operations assistant</p>

//         <form onSubmit={handleSubmit} className="space-y-4 mt-6">
//           <div>
//             <label className="block text-xs font-semibold text-slate-700 mb-1">Full Name</label>
//             <input
//               type="text"
//               required
//               className="input-field"
//               value={name}
//               onChange={(e) => setName(e.target.value)}
//               placeholder="Aarav Sharma"
//             />
//           </div>
//           <div>
//             <label className="block text-xs font-semibold text-slate-700 mb-1">Email</label>
//             <input
//               type="email"
//               required
//               className="input-field"
//               value={email}
//               onChange={(e) => setEmail(e.target.value)}
//               placeholder="owner@store.com"
//             />
//           </div>
//           <div>
//             <label className="block text-xs font-semibold text-slate-700 mb-1">Password (min 6 chars)</label>
//             <input
//               type="password"
//               required
//               minLength={6}
//               className="input-field"
//               value={password}
//               onChange={(e) => setPassword(e.target.value)}
//               placeholder="••••••••"
//             />
//           </div>
//           <button type="submit" disabled={loading} className="btn-primary w-full">
//             {loading ? 'Creating account...' : 'Create Account'}
//           </button>
//         </form>

//         <p className="text-xs text-slate-500 text-center mt-5">
//           Already have an account? <Link to="/login" className="text-primary-600 font-semibold hover:underline">Sign In</Link>
//         </p>
//       </div>
//     </div>
//   )
// }

import React, { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import toast from 'react-hot-toast'
import {
  BrainCircuit,
  User,
  Mail,
  Lock,
  ArrowRight,
  Sparkles,
  ShieldCheck
} from 'lucide-react'

export default function Register() {
  const { register } = useAuth()
  const navigate = useNavigate()

  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [loading, setLoading] = useState(false)

  const handleSubmit = async (e) => {
    e.preventDefault()

    if (password.length < 6) {
      toast.error('Password must be at least 6 characters')
      return
    }

    setLoading(true)

    try {
      await register(name, email, password)
      toast.success('Account created!')
      navigate('/app/setup')
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Registration failed')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen relative flex items-center justify-center overflow-hidden bg-gradient-to-br from-indigo-50 via-white to-purple-100 px-4 py-10">

      {/* Background decorations */}
      <div className="absolute -top-32 -right-24 w-96 h-96 bg-purple-300/30 rounded-full blur-3xl" />
      <div className="absolute -bottom-32 -left-24 w-96 h-96 bg-indigo-300/30 rounded-full blur-3xl" />

      <div className="relative w-full max-w-md">

        {/* Brand */}
        <div className="text-center mb-7">
          <div className="inline-flex items-center justify-center w-16 h-16 rounded-2xl bg-gradient-to-br from-indigo-600 to-purple-600 text-white shadow-xl shadow-indigo-200 mb-3">
            <BrainCircuit size={32} />
          </div>

          <h1 className="text-3xl font-extrabold tracking-tight text-slate-900">
            Biz<span className="text-indigo-600">Sage</span>
            <span className="text-purple-600"> AI</span>
          </h1>

          <p className="text-sm text-slate-500 mt-2">
            AI-powered Business Intelligence & Growth Platform
          </p>
        </div>

        {/* Registration Card */}
        <div className="bg-white/90 backdrop-blur-xl border border-white shadow-2xl shadow-indigo-100/70 rounded-3xl p-8 sm:p-9">

          <div className="mb-6">
            <div className="inline-flex items-center gap-1.5 text-xs font-semibold text-indigo-600 bg-indigo-50 px-3 py-1.5 rounded-full mb-4">
              <Sparkles size={13} />
              Get started for free
            </div>

            <h2 className="text-2xl font-bold text-slate-900">
              Create your account
            </h2>

            <p className="text-sm text-slate-500 mt-2">
              Start making smarter business decisions with AI.
            </p>
          </div>

          <form onSubmit={handleSubmit} className="space-y-4">

            {/* Full Name */}
            <div>
              <label className="block text-sm font-semibold text-slate-700 mb-2">
                Full Name
              </label>

              <div className="relative">
                <User className="absolute left-4 top-1/2 -translate-y-1/2 text-slate-400" size={18} />

                <input
                  type="text"
                  required
                  className="w-full pl-11 pr-4 py-3.5 rounded-xl border border-slate-200 bg-slate-50/70 text-sm outline-none transition-all focus:border-indigo-500 focus:ring-4 focus:ring-indigo-100 focus:bg-white"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="Your full name"
                />
              </div>
            </div>

            {/* Email */}
            <div>
              <label className="block text-sm font-semibold text-slate-700 mb-2">
                Email Address
              </label>

              <div className="relative">
                <Mail className="absolute left-4 top-1/2 -translate-y-1/2 text-slate-400" size={18} />

                <input
                  type="email"
                  required
                  className="w-full pl-11 pr-4 py-3.5 rounded-xl border border-slate-200 bg-slate-50/70 text-sm outline-none transition-all focus:border-indigo-500 focus:ring-4 focus:ring-indigo-100 focus:bg-white"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="owner@store.com"
                />
              </div>
            </div>

            {/* Password */}
            <div>
              <label className="block text-sm font-semibold text-slate-700 mb-2">
                Password
              </label>

              <div className="relative">
                <Lock className="absolute left-4 top-1/2 -translate-y-1/2 text-slate-400" size={18} />

                <input
                  type="password"
                  required
                  minLength={6}
                  className="w-full pl-11 pr-4 py-3.5 rounded-xl border border-slate-200 bg-slate-50/70 text-sm outline-none transition-all focus:border-indigo-500 focus:ring-4 focus:ring-indigo-100 focus:bg-white"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Create a password"
                />
              </div>

              <p className="text-xs text-slate-400 mt-2">
                Password must contain at least 6 characters.
              </p>
            </div>

            {/* Submit */}
            <button
              type="submit"
              disabled={loading}
              className="group w-full flex items-center justify-center gap-2 py-3.5 rounded-xl bg-gradient-to-r from-indigo-600 to-purple-600 text-white text-sm font-bold shadow-lg shadow-indigo-200 transition-all duration-300 hover:shadow-xl hover:shadow-purple-200 hover:-translate-y-0.5 disabled:opacity-60 disabled:cursor-not-allowed disabled:transform-none"
            >
              {loading ? 'Creating account...' : 'Create Account'}
              {!loading && (
                <ArrowRight
                  size={17}
                  className="transition-transform group-hover:translate-x-1"
                />
              )}
            </button>
          </form>

          <div className="flex items-center justify-center gap-2 mt-6 text-xs text-slate-400">
            <ShieldCheck size={15} className="text-emerald-500" />
            Your business information stays protected.
          </div>

          <div className="border-t border-slate-100 my-6" />

          <p className="text-sm text-center text-slate-500">
            Already have an account?{' '}
            <Link
              to="/login"
              className="font-bold text-indigo-600 hover:text-purple-600 transition-colors"
            >
              Sign In
            </Link>
          </p>
        </div>

        <p className="text-center text-xs text-slate-400 mt-6">
          Powered by AI. Built for smarter business decisions.
        </p>
      </div>
    </div>
  )
}
