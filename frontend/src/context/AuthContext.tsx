import React, { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { apiRequest } from '../lib/api'
import { isDevLocalAuth, supabase } from '../lib/supabase'

export interface AuthUser {
  id: string
  email: string
  role: 'participant' | 'organiser' | 'admin'
}

export interface ParticipantSummary {
  id: string
  event_id: string
  participant_code: string
  full_name: string
  preferred_name: string
  email: string
  is_18_plus: boolean
  organisation: string | null
  preferred_languages: string[]
  status: string
  checked_in: boolean
  consent_personality_profiling: boolean
  consent_share_interests: boolean
  consent_contact_sharing: boolean
  has_personality_profile: boolean
  has_preferences: boolean
  has_interests: boolean
  selected_interests: string[]
  companion_emails: string[]
  created_at: string
}

interface AuthContextValue {
  token: string | null
  user: AuthUser | null
  participant: ParticipantSummary | null
  loading: boolean
  signInWithPassword: (email: string, password: string) => Promise<void>
  signUpWithPassword: (email: string, password: string) => Promise<string | null>
  sendMagicLink: (email: string) => Promise<void>
  devSignIn: (email: string, role?: 'participant' | 'organiser') => Promise<void>
  signOut: () => Promise<void>
  refreshMe: () => Promise<void>
}

const AuthContext = createContext<AuthContextValue | null>(null)

const DEV_TOKEN_KEY = 'btb_dev_token'

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [token, setToken] = useState<string | null>(() =>
    isDevLocalAuth ? localStorage.getItem(DEV_TOKEN_KEY) : null
  )
  const [user, setUser] = useState<AuthUser | null>(null)
  const [participant, setParticipant] = useState<ParticipantSummary | null>(null)
  const [loading, setLoading] = useState<boolean>(true)

  const syncMe = useCallback(async (activeToken: string | null) => {
    if (!activeToken) {
      setUser(null)
      setParticipant(null)
      setLoading(false)
      return
    }
    try {
      const me = await apiRequest<{
        registered: boolean
        role: 'participant' | 'organiser' | 'admin'
        participant: ParticipantSummary | null
      }>('/api/participants/me', {}, activeToken)

      // Decode JWT payload safely for display email/id when needed
      const payloadPart = activeToken.split('.')[1]
      let decoded: { sub?: string; email?: string } = {}
      if (payloadPart) {
        try {
          decoded = JSON.parse(atob(payloadPart.replace(/-/g, '+').replace(/_/g, '/')))
        } catch {
          // ignore
        }
      }
      setUser({
        id: decoded.sub || '',
        email: me.participant?.email || decoded.email || '',
        role: me.role,
      })
      setParticipant(me.participant)
    } catch {
      if (isDevLocalAuth) {
        localStorage.removeItem(DEV_TOKEN_KEY)
      }
      setToken(null)
      setUser(null)
      setParticipant(null)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    if (isDevLocalAuth) {
      syncMe(token)
      return
    }
    if (!supabase) {
      setLoading(false)
      return
    }
    supabase.auth.getSession().then(({ data }) => {
      const accessToken = data.session?.access_token ?? null
      setToken(accessToken)
      syncMe(accessToken)
    })
    const { data: sub } = supabase.auth.onAuthStateChange((_event, session) => {
      const accessToken = session?.access_token ?? null
      setToken(accessToken)
      syncMe(accessToken)
    })
    return () => {
      sub.subscription.unsubscribe()
    }
  }, [syncMe, token])

  const signInWithPassword = async (email: string, password: string) => {
    if (isDevLocalAuth) {
      await devSignIn(email, 'participant')
      return
    }
    if (!supabase) throw new Error('Supabase Auth is not configured.')
    const { data, error } = await supabase.auth.signInWithPassword({ email, password })
    if (error) throw error
    const t = data.session?.access_token ?? null
    setToken(t)
    await syncMe(t)
  }

  const signUpWithPassword = async (email: string, password: string): Promise<string | null> => {
    if (isDevLocalAuth) {
      await devSignIn(email, 'participant')
      return null
    }
    if (!supabase) throw new Error('Supabase Auth is not configured.')
    const { data, error } = await supabase.auth.signUp({ email, password })
    if (error) throw error
    if (data.session?.access_token) {
      setToken(data.session.access_token)
      await syncMe(data.session.access_token)
      return null
    }
    return 'Check your email inbox to confirm your account, then return to sign in.'
  }

  const sendMagicLink = async (email: string) => {
    if (isDevLocalAuth) {
      await devSignIn(email, 'participant')
      return
    }
    if (!supabase) throw new Error('Supabase Auth is not configured.')
    const { error } = await supabase.auth.signInWithOtp({
      email,
      options: { emailRedirectTo: `${window.location.origin}/register` },
    })
    if (error) throw error
  }

  const devSignIn = async (email: string, role: 'participant' | 'organiser' = 'participant') => {
    const res = await apiRequest<{ access_token: string }>('/api/dev-auth/token', {
      method: 'POST',
      body: JSON.stringify({ email, role }),
    })
    localStorage.setItem(DEV_TOKEN_KEY, res.access_token)
    setToken(res.access_token)
    await syncMe(res.access_token)
  }

  const signOut = async () => {
    if (isDevLocalAuth) {
      localStorage.removeItem(DEV_TOKEN_KEY)
    } else if (supabase) {
      await supabase.auth.signOut()
    }
    setToken(null)
    setUser(null)
    setParticipant(null)
  }

  const refreshMe = async () => {
    await syncMe(token)
  }

  return (
    <AuthContext.Provider
      value={{
        token,
        user,
        participant,
        loading,
        signInWithPassword,
        signUpWithPassword,
        sendMagicLink,
        devSignIn,
        signOut,
        refreshMe,
      }}
    >
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider')
  return ctx
}
