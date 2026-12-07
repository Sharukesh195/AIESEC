import React, { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { motion } from 'framer-motion'
import {
  AlertCircle,
  CheckCircle2,
  Clock,
  Coffee,
  HeartHandshake,
  HelpCircle,
  MessageSquare,
  Sparkles,
  Trash2,
} from 'lucide-react'
import { apiRequest, parseEmailList } from '../lib/api'
import { useAuth } from '../context/AuthContext'

interface PartnerView {
  preferred_name: string
  archetype: string | null
  shared_interests: string[]
  mutual_contact: string | null
}

interface PublishedMatch {
  match_id: string
  round_id: string
  round_number: number
  round_name: string
  round_type: string
  duration_minutes: number
  table_number: number | null
  table_label: string | null
  partners: PartnerView[]
  explanation: string
  conversation_starters: string[]
  my_contact_consented: boolean
  mutual_contact_unlocked: boolean
}

export function DashboardPage() {
  const { token, participant, refreshMe, signOut } = useAuth()
  const navigate = useNavigate()

  const [statusMessage, setStatusMessage] = useState('Your connection is waiting to be discovered.')
  const [matches, setMatches] = useState<PublishedMatch[]>([])
  const [revealedIds, setRevealedIds] = useState<Record<string, boolean>>({})
  const [assistOpen, setAssistOpen] = useState(false)
  const [assistType, setAssistType] = useState<'assistance' | 'reassignment'>('assistance')
  const [assistMsg, setAssistMsg] = useState('')
  const [assistSent, setAssistSent] = useState<string | null>(null)
  const [deleteConfirm, setDeleteConfirm] = useState(false)
  const [companions, setCompanions] = useState('')
  const [companionMsg, setCompanionMsg] = useState<{ ok: boolean; text: string } | null>(null)

  useEffect(() => {
    setCompanions((participant?.companion_emails ?? []).join(', '))
  }, [participant])

  const loadMatches = () => {
    if (!token || !participant) return
    apiRequest<{ status_message: string; matches: PublishedMatch[] }>('/api/matches/current', {}, token)
      .then((res) => {
        setStatusMessage(res.status_message)
        setMatches(res.matches)
      })
      .catch(() => {})
  }

  useEffect(() => {
    if (!participant) {
      navigate('/register', { replace: true })
      return
    }
    loadMatches()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [participant, token])

  const submitAssistance = async (e: React.FormEvent) => {
    e.preventDefault()
    await apiRequest(
      '/api/matches/assistance',
      {
        method: 'POST',
        body: JSON.stringify({
          round_id: matches[matches.length - 1]?.round_id || null,
          request_type: assistType,
          message: assistMsg || null,
        }),
      },
      token
    )
    setAssistSent('Sent. Only AIESEC hosts can see your request.')
    setAssistMsg('')
    setAssistOpen(false)
  }

  const toggleContactConsent = async (match: PublishedMatch) => {
    await apiRequest(
      `/api/matches/${match.match_id}/contact-consent`,
      {
        method: 'POST',
        body: JSON.stringify({
          consented: !match.my_contact_consented,
          shared_contact: participant?.email,
        }),
      },
      token
    )
    loadMatches()
  }

  const saveCompanions = async (e: React.FormEvent) => {
    e.preventDefault()
    const emails = parseEmailList(companions)
    if (emails.length > 5) {
      setCompanionMsg({ ok: false, text: 'You can list up to 5 friends.' })
      return
    }
    try {
      await apiRequest('/api/participants/me', { method: 'PATCH', body: JSON.stringify({ companion_emails: emails }) }, token)
      await refreshMe()
      setCompanionMsg({ ok: true, text: 'Saved. We’ll seat you at different tables.' })
    } catch (err) {
      setCompanionMsg({ ok: false, text: err instanceof Error ? err.message : 'Could not save.' })
    }
  }

  const deleteMyRegistration = async () => {
    await apiRequest('/api/participants/me', { method: 'DELETE' }, token)
    await signOut()
    // Full page load, not navigate(): the router applies route changes as a transition, so the
    // sign-out would re-render this protected page first and its guard would send us to /auth.
    // A reload also drops the deleted guest's data from memory.
    window.location.replace('/')
  }

  if (!participant) return null

  const questionnaireComplete =
    participant.has_preferences &&
    participant.has_interests &&
    (!participant.consent_personality_profiling || participant.has_personality_profile)

  return (
    <div className="max-w-5xl mx-auto px-4 py-10 sm:py-14 space-y-8">
      {/* Header Status Banner */}
      <div className="bg-cream-50 border border-cream-300 rounded-3xl p-6 sm:p-8 shadow-cafe flex flex-wrap items-center justify-between gap-4">
        <div className="space-y-1">
          <div className="flex items-center gap-2.5">
            <span className="px-3 py-1 rounded-full bg-teal-deep text-cream-50 text-xs font-bold tracking-wider">
              {participant.participant_code}
            </span>
            <span className="px-3 py-1 rounded-full bg-sage-tint text-teal-deep text-xs font-semibold capitalize">
              {participant.checked_in ? 'Checked In at Café' : participant.status.replace('_', ' ')}
            </span>
          </div>
          <h1 className="font-serif text-3xl font-semibold text-teal-deep pt-1">
            Welcome, {participant.preferred_name}
          </h1>
          <p className="text-sm text-teal-deep/75">
            Languages: {participant.preferred_languages.join(', ')}
          </p>
        </div>

        <div className="flex flex-wrap gap-2.5">
          {!questionnaireComplete ? (
            <Link
              to="/assessment"
              className="bg-aiesec-blue text-white text-sm font-semibold px-5 py-2.5 rounded-xl hover:bg-aiesec-dark"
            >
              Finish Questionnaire
            </Link>
          ) : (
            <Link
              to="/results"
              className="bg-cream-100 text-teal-deep border border-cream-300 text-sm font-semibold px-4 py-2.5 rounded-xl hover:bg-cream-200"
            >
              View My Profile Card
            </Link>
          )}
          <button
            type="button"
            onClick={() => setAssistOpen((prev) => !prev)}
            className="inline-flex items-center gap-1.5 bg-white text-teal-deep border border-cream-300 text-sm font-semibold px-4 py-2.5 rounded-xl hover:bg-cream-100"
          >
            <HelpCircle className="w-4 h-4 text-coffee" />
            Ask for Help or a Different Table
          </button>
        </div>
      </div>

      {assistSent && (
        <div role="status" className="bg-sage-tint border border-sage/30 rounded-2xl px-5 py-3.5 text-sm text-teal-deep flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 text-sage" /> {assistSent}
        </div>
      )}

      {assistOpen && (
        <form
          onSubmit={submitAssistance}
          className="bg-cream-50 border border-coffee/40 rounded-3xl p-6 space-y-4 shadow-card"
        >
          <h2 className="font-serif text-xl font-semibold text-teal-deep">Private Request to Organisers</h2>
          <div className="flex gap-3">
            {(['assistance', 'reassignment'] as const).map((t) => (
              <button
                key={t}
                type="button"
                onClick={() => setAssistType(t)}
                className={`px-4 py-2 rounded-xl text-xs font-semibold border ${
                  assistType === t ? 'bg-teal-deep text-cream-50 border-teal-deep' : 'bg-white border-cream-300'
                }`}
              >
                {t === 'assistance' ? 'General Table Assistance' : 'Ask for a Different Table'}
              </button>
            ))}
          </div>
          <textarea
            rows={2}
            value={assistMsg}
            onChange={(e) => setAssistMsg(e.target.value)}
            placeholder="Optional details for our AIESEC hosts…"
            className="w-full px-3.5 py-2.5 rounded-xl border border-cream-300 bg-white text-sm"
          />
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setAssistOpen(false)} className="px-4 py-2 text-xs font-semibold">
              Cancel
            </button>
            <button type="submit" className="px-5 py-2 rounded-xl bg-teal-deep text-cream-50 text-xs font-semibold">
              Send Privately
            </button>
          </div>
        </form>
      )}

      {/* Match Reveal Area */}
      {matches.length === 0 ? (
        <div className="bg-cream-50 border border-cream-300 rounded-[28px] p-10 text-center space-y-4 shadow-card">
          <div className="w-14 h-14 rounded-2xl bg-sage-tint text-teal-deep flex items-center justify-center mx-auto">
            <Coffee className="w-7 h-7" />
          </div>
          <h2 className="font-serif text-2xl sm:text-3xl font-semibold text-teal-deep">{statusMessage}</h2>
          <p className="text-sm text-teal-deep/75 max-w-md mx-auto">
            When an AIESEC host publishes the tables, your table number and conversation starters will show up here.
          </p>
          <div className="pt-2">
            <button
              type="button"
              onClick={() => {
                refreshMe()
                loadMatches()
              }}
              className="text-xs font-semibold px-4 py-2 rounded-xl border border-cream-300 bg-white hover:bg-cream-100"
            >
              Check Again
            </button>
          </div>
        </div>
      ) : (
        <div className="space-y-6">
          <h2 className="font-serif text-2xl font-semibold text-teal-deep">Your Table</h2>
          {matches.map((match) => {
            const isRevealed = revealedIds[match.match_id] ?? false
            return (
              <motion.div
                key={match.match_id}
                initial={{ opacity: 0, y: 12 }}
                animate={{ opacity: 1, y: 0 }}
                className="bg-cream-50 border-2 border-teal-deep/20 rounded-[28px] p-6 sm:p-8 shadow-cafe space-y-5"
              >
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <span className="text-xs font-semibold uppercase tracking-widest text-coffee-dark">
                      Round {match.round_number} · {match.round_name}
                    </span>
                    <h3 className="font-serif text-2xl sm:text-3xl font-semibold text-teal-deep mt-0.5">
                      {match.table_label || `Table ${match.table_number}`}
                    </h3>
                  </div>
                  <span className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-full bg-cream-200 text-teal-deep text-xs font-semibold">
                    <Clock className="w-3.5 h-3.5 text-coffee" /> {match.duration_minutes} minutes
                  </span>
                </div>

                {!isRevealed ? (
                  <div className="bg-teal-deep text-cream-50 rounded-2xl p-6 text-center space-y-3">
                    <Sparkles className="w-6 h-6 text-coffee-light mx-auto" />
                    <p className="font-serif text-xl">Your table is ready.</p>
                    <button
                      type="button"
                      onClick={() => setRevealedIds((prev) => ({ ...prev, [match.match_id]: true }))}
                      className="bg-aiesec-blue text-white font-semibold px-6 py-2.5 rounded-xl text-sm hover:bg-aiesec-dark transition-colors"
                    >
                      Show My Table
                    </button>
                  </div>
                ) : (
                  <motion.div
                    initial={{ opacity: 0, scale: 0.98 }}
                    animate={{ opacity: 1, scale: 1 }}
                    transition={{ duration: 0.35 }}
                    className="space-y-5"
                  >
                    <div className="grid sm:grid-cols-2 gap-4">
                      {match.partners.map((partner, idx) => (
                        <div key={idx} className="bg-white rounded-2xl p-5 border border-cream-300 space-y-2">
                          <p className="text-xs uppercase tracking-wider text-coffee-dark font-semibold">
                            Tablemate
                          </p>
                          <p className="font-serif text-2xl font-semibold text-teal-deep">{partner.preferred_name}</p>
                          {partner.archetype && (
                            <p className="text-xs font-semibold text-aiesec-blue">{partner.archetype}</p>
                          )}
                          {partner.shared_interests.length > 0 && (
                            <div className="pt-1 flex flex-wrap gap-1.5">
                              {partner.shared_interests.map((si) => (
                                <span key={si} className="text-[11px] font-semibold px-2.5 py-1 rounded-full bg-sage-tint text-teal-deep">
                                  Shared: {si}
                                </span>
                              ))}
                            </div>
                          )}
                          {partner.mutual_contact && (
                            <div className="mt-2 pt-2 border-t border-cream-200 text-xs text-teal-deep">
                              <strong>Mutual Contact Shared:</strong> {partner.mutual_contact}
                            </div>
                          )}
                        </div>
                      ))}
                    </div>

                    <div className="bg-sage-tint/70 border border-sage/30 rounded-2xl p-5 space-y-2">
                      <p className="text-sm font-semibold text-teal-deep">{match.explanation}</p>
                      <p className="text-xs font-semibold uppercase tracking-wider text-coffee-dark pt-1 flex items-center gap-1.5">
                        <MessageSquare className="w-3.5 h-3.5" /> Conversation Starters
                      </p>
                      <ul className="space-y-1.5 text-sm text-teal-deep/85">
                        {match.conversation_starters.map((st) => (
                          <li key={st}>• {st}</li>
                        ))}
                      </ul>
                    </div>

                    <div className="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-cream-200 text-xs">
                      <span className="text-teal-deep/75 flex items-center gap-1.5">
                        <HeartHandshake className="w-4 h-4 text-coffee" />
                        {match.mutual_contact_unlocked
                          ? 'You both opted in, so you can see each other’s contacts.'
                          : 'Want to stay in touch? We share contacts only if you both opt in.'}
                      </span>
                      <button
                        type="button"
                        onClick={() => toggleContactConsent(match)}
                        className={`px-4 py-2 rounded-xl font-semibold border transition-colors ${
                          match.my_contact_consented
                            ? 'bg-teal-deep text-cream-50 border-teal-deep'
                            : 'bg-white text-teal-deep border-cream-300 hover:bg-cream-100'
                        }`}
                      >
                        {match.my_contact_consented ? 'Contact Opt-In Active ✓' : 'Opt In to Share Contact'}
                      </button>
                    </div>
                  </motion.div>
                )}
              </motion.div>
            )
          })}
        </div>
      )}

      {/* Event Instructions & Privacy Self-Service */}
      <div className="grid md:grid-cols-2 gap-6">
        <div className="bg-cream-50 border border-cream-300 rounded-3xl p-6 space-y-2 text-sm text-teal-deep/80">
          <h3 className="font-serif text-lg font-semibold text-teal-deep">Café Day Instructions</h3>
          <p>1. Show your participant code (<strong>{participant.participant_code}</strong>) at the welcome desk to check in.</p>
          <p>2. Get a drink and wait for the host’s announcement before you open your table.</p>
          <p>3. Be kind, bring everyone at the table into the conversation, and respect people’s boundaries.</p>
        </div>

        <div className="bg-cream-50 border border-cream-300 rounded-3xl p-6 space-y-3 text-sm">
          <h3 className="font-serif text-lg font-semibold text-teal-deep">Data &amp; Privacy Controls</h3>
          <form onSubmit={saveCompanions} className="space-y-2 pb-3 border-b border-cream-200">
            <label htmlFor="dashboard-companions" className="block text-xs font-medium text-teal-deep">
              Friends you’re coming with (their emails, up to 5)
            </label>
            <div className="flex gap-2">
              <input
                id="dashboard-companions"
                type="text"
                value={companions}
                onChange={(e) => {
                  setCompanions(e.target.value)
                  setCompanionMsg(null)
                }}
                placeholder="friend@example.com, another@example.com"
                className="flex-1 min-w-0 px-3 py-2 rounded-xl border border-cream-300 bg-white text-xs"
              />
              <button type="submit" className="px-3.5 py-2 rounded-xl bg-teal-deep text-cream-50 text-xs font-semibold shrink-0">
                Save
              </button>
            </div>
            {companionMsg && (
              <p role={companionMsg.ok ? 'status' : 'alert'} className={`text-xs ${companionMsg.ok ? 'text-sage' : 'text-red-700'}`}>
                {companionMsg.text}
              </p>
            )}
          </form>
          <p className="text-xs text-teal-deep/75">
            You can permanently delete your registration, responses, and profile at any time.
          </p>
          {!deleteConfirm ? (
            <button
              type="button"
              onClick={() => setDeleteConfirm(true)}
              className="inline-flex items-center gap-1.5 text-xs font-semibold text-red-700 hover:underline"
            >
              <Trash2 className="w-3.5 h-3.5" /> Delete My Data &amp; Withdraw
            </button>
          ) : (
            <div className="bg-red-50 border border-red-200 rounded-xl p-3 space-y-2">
              <p className="text-xs text-red-900 flex items-center gap-1.5 font-semibold">
                <AlertCircle className="w-4 h-4" /> This permanently removes your data. Continue?
              </p>
              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={deleteMyRegistration}
                  className="px-3 py-1.5 rounded-lg bg-red-700 text-white text-xs font-semibold"
                >
                  Confirm Delete
                </button>
                <button
                  type="button"
                  onClick={() => setDeleteConfirm(false)}
                  className="px-3 py-1.5 rounded-lg bg-white border border-cream-300 text-xs font-semibold"
                >
                  Cancel
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
