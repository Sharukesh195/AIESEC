import React, { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Coffee, KeyRound, Mail, Shield } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { isDevLocalAuth } from '../lib/supabase'

export function AuthPage() {
  const { signInWithPassword, signUpWithPassword, sendMagicLink, devSignIn, user, participant } = useAuth()
  const navigate = useNavigate()

  const [mode, setMode] = useState<'signin' | 'signup' | 'magic'>('signin')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [statusMsg, setStatusMsg] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)

  React.useEffect(() => {
    if (user) {
      navigate(participant ? '/dashboard' : '/register', { replace: true })
    }
  }, [user, participant, navigate])

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError(null)
    setStatusMsg(null)
    setSubmitting(true)
    try {
      if (mode === 'signin') {
        await signInWithPassword(email, password)
      } else if (mode === 'signup') {
        const msg = await signUpWithPassword(email, password)
        if (msg) setStatusMsg(msg)
      } else {
        await sendMagicLink(email)
        setStatusMsg('Magic sign-in link sent! Please check your email inbox.')
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Authentication failed.')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="max-w-md mx-auto px-4 py-14">
      <div className="bg-cream-50 border border-cream-300 rounded-3xl p-7 sm:p-9 shadow-cafe space-y-6">
        <div className="text-center space-y-2">
          <div className="w-12 h-12 rounded-2xl bg-teal-deep text-cream-50 flex items-center justify-center mx-auto">
            <Coffee className="w-6 h-6" />
          </div>
          <h1 className="font-serif text-3xl font-semibold text-teal-deep">Welcome to the Café</h1>
          <p className="text-sm text-teal-deep/75">
            Sign in with your verified email to register for Beyond the Bio or view your matches.
          </p>
        </div>

        <div className="grid grid-cols-3 gap-1.5 bg-cream-200/70 p-1 rounded-xl text-xs font-semibold">
          {(['signin', 'signup', 'magic'] as const).map((tab) => (
            <button
              key={tab}
              type="button"
              onClick={() => {
                setMode(tab)
                setError(null)
                setStatusMsg(null)
              }}
              className={`py-2 rounded-lg transition-colors ${
                mode === tab ? 'bg-cream-50 text-teal-deep shadow-sm' : 'text-teal-deep/70 hover:text-teal-deep'
              }`}
            >
              {tab === 'signin' ? 'Sign in' : tab === 'signup' ? 'Create account' : 'Magic link'}
            </button>
          ))}
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label htmlFor="auth-email" className="block text-sm font-medium text-teal-deep mb-1.5">
              Email address
            </label>
            <div className="relative">
              <Mail className="w-4 h-4 text-coffee absolute left-3.5 top-3.5" />
              <input
                id="auth-email"
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@example.com"
                className="w-full pl-10 pr-4 py-2.5 rounded-xl border border-cream-300 bg-white text-sm focus:border-teal-deep focus:outline-none"
              />
            </div>
          </div>

          {mode !== 'magic' && !isDevLocalAuth && (
            <div>
              <label htmlFor="auth-password" className="block text-sm font-medium text-teal-deep mb-1.5">
                Password
              </label>
              <div className="relative">
                <KeyRound className="w-4 h-4 text-coffee absolute left-3.5 top-3.5" />
                <input
                  id="auth-password"
                  type="password"
                  required
                  minLength={6}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Minimum 6 characters"
                  className="w-full pl-10 pr-4 py-2.5 rounded-xl border border-cream-300 bg-white text-sm focus:border-teal-deep focus:outline-none"
                />
              </div>
            </div>
          )}

          {error && (
            <div role="alert" className="text-xs text-red-800 bg-red-50 border border-red-200 rounded-xl px-3.5 py-2.5">
              {error}
            </div>
          )}

          {statusMsg && (
            <div className="text-xs text-teal-deep bg-sage-tint border border-sage/30 rounded-xl px-3.5 py-2.5">
              {statusMsg}
            </div>
          )}

          <button
            type="submit"
            disabled={submitting}
            className="w-full bg-teal-deep text-cream-50 font-semibold py-3 rounded-xl hover:bg-teal-soft transition-colors disabled:opacity-60"
          >
            {submitting
              ? 'Please wait…'
              : mode === 'signin'
              ? 'Sign in'
              : mode === 'signup'
              ? 'Create account'
              : 'Send magic link'}
          </button>
        </form>

        {isDevLocalAuth && (
          <div className="pt-4 border-t border-cream-200 space-y-2.5">
            <p className="text-xs text-coffee-dark font-semibold uppercase tracking-wider text-center">
              Local Dev Test Mode
            </p>
            <div className="grid grid-cols-2 gap-2">
              <button
                type="button"
                onClick={() => devSignIn(email || 'participant.demo@example.com', 'participant')}
                className="text-xs font-semibold px-3 py-2 rounded-xl bg-sage-tint text-teal-deep hover:bg-sage/20 transition-colors"
              >
                Quick Participant Sign-in
              </button>
              <button
                type="button"
                onClick={() => devSignIn('organiser@aiesec.example.com', 'organiser')}
                className="inline-flex items-center justify-center gap-1 text-xs font-semibold px-3 py-2 rounded-xl bg-aiesec-blue/10 text-aiesec-blue hover:bg-aiesec-blue/20 transition-colors"
              >
                <Shield className="w-3.5 h-3.5" /> Organiser Sign-in
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
