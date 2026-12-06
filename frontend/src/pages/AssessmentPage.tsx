import React, { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { AnimatePresence, motion } from 'framer-motion'
import {
  ArrowLeft,
  ArrowRight,
  Atom,
  BookOpen,
  Brain,
  Camera,
  Check,
  Coffee,
  Compass,
  Dumbbell,
  Film,
  Gamepad2,
  Globe,
  HeartHandshake,
  Mountain,
  Music,
  Plane,
  Rocket,
  Sparkles,
} from 'lucide-react'
import { apiRequest } from '../lib/api'
import { LIKERT_OPTIONS, MINI_IPIP_QUESTIONS, SOCIAL_PREF_QUESTIONS } from '../lib/constants'
import { useAuth } from '../context/AuthContext'

interface InterestItem {
  id: string
  slug: string
  label: string
  icon_name: string
}

const ICON_MAP: Record<string, React.ComponentType<{ className?: string }>> = {
  Music,
  Film,
  Plane,
  Dumbbell,
  Rocket,
  Gamepad2,
  Brain,
  Camera,
  BookOpen,
  Coffee,
  HeartHandshake,
  Sparkles,
  Atom,
  Compass,
  Globe,
  Mountain,
}

export function AssessmentPage() {
  const { token, participant, refreshMe } = useAuth()
  const navigate = useNavigate()

  const needsPersonality = participant?.consent_personality_profiling ?? false
  const [section, setSection] = useState<'personality' | 'preferences' | 'interests'>(
    needsPersonality ? 'personality' : 'preferences'
  )

  // Mini-IPIP state (one question at a time, preserved across navigation)
  const [qIndex, setQIndex] = useState(0)
  const [answers, setAnswers] = useState<Record<string, number>>({})

  // Social Preferences state
  const [prefs, setPrefs] = useState({
    conversation_depth: 'mix',
    initiation_style: 'depends',
    conversation_pace: 'either',
    partner_preference: 'open',
    event_goal: 'new_friendships',
    different_energy_openness: 'yes',
    talk_for_hours_topic: '',
    avoid_known_people: 'no_preference',
    private_organiser_note: '',
  })

  // Interests & optional fun questions state
  const [allInterests, setAllInterests] = useState<InterestItem[]>([])
  const [selectedSlugs, setSelectedSlugs] = useState<string[]>([])
  const [fun, setFun] = useState({
    bucket_list: '',
    unpopular_opinion: '',
    surprising_fact: '',
    three_words: '',
  })

  const [error, setError] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    if (!participant) {
      navigate('/register', { replace: true })
      return
    }
    setSection(participant.consent_personality_profiling ? 'personality' : 'preferences')
    if (participant.selected_interests?.length) {
      setSelectedSlugs(participant.selected_interests)
    }
  }, [participant, navigate])

  useEffect(() => {
    apiRequest<InterestItem[]>('/api/interests').then(setAllInterests).catch(() => {})
  }, [])

  const currentQuestion = MINI_IPIP_QUESTIONS[qIndex]

  const selectLikert = (val: number) => {
    setError(null)
    setAnswers((prev) => ({ ...prev, [currentQuestion.id]: val }))
  }

  const nextQuestion = async () => {
    if (!answers[currentQuestion.id]) {
      setError('Please select a response before continuing.')
      return
    }
    setError(null)
    if (qIndex < MINI_IPIP_QUESTIONS.length - 1) {
      setQIndex((prev) => prev + 1)
      return
    }
    // Submit all 12 Mini-IPIP items
    setSaving(true)
    try {
      await apiRequest(
        '/api/assessments/personality',
        { method: 'POST', body: JSON.stringify(answers) },
        token
      )
      setSection('preferences')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save personality responses.')
    } finally {
      setSaving(false)
    }
  }

  const handleKeyAnswer = (e: React.KeyboardEvent) => {
    if (section !== 'personality') return
    if (['1', '2', '3', '4', '5'].includes(e.key)) {
      selectLikert(Number(e.key))
    }
  }

  const submitPreferences = async (e: React.FormEvent) => {
    e.preventDefault()
    setError(null)
    setSaving(true)
    try {
      await apiRequest(
        '/api/assessments/preferences',
        {
          method: 'POST',
          body: JSON.stringify({
            ...prefs,
            ...fun,
          }),
        },
        token
      )
      setSection('interests')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not save preferences.')
    } finally {
      setSaving(false)
    }
  }

  const toggleInterest = (slug: string) => {
    setError(null)
    setSelectedSlugs((prev) => {
      if (prev.includes(slug)) return prev.filter((s) => s !== slug)
      if (prev.length >= 3) {
        setError('You can select exactly three interests. Unselect one to swap.')
        return prev
      }
      return [...prev, slug]
    })
  }

  const submitInterestsAndFinish = async (e: React.FormEvent) => {
    e.preventDefault()
    setError(null)
    if (selectedSlugs.length !== 3) {
      setError('Please select exactly 3 interests to continue.')
      return
    }
    setSaving(true)
    try {
      // Save optional fun questions along with preferences if filled
      await apiRequest(
        '/api/assessments/preferences',
        { method: 'POST', body: JSON.stringify({ ...prefs, ...fun }) },
        token
      )
      await apiRequest(
        '/api/assessments/interests',
        { method: 'POST', body: JSON.stringify({ interest_slugs: selectedSlugs }) },
        token
      )
      await refreshMe()
      navigate('/results')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not save interests.')
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="max-w-3xl mx-auto px-4 py-10 sm:py-14" onKeyDown={handleKeyAnswer}>
      {/* Stepper Header */}
      <div className="flex items-center justify-center gap-2 sm:gap-4 mb-8 text-xs font-semibold">
        {needsPersonality && (
          <button
            type="button"
            onClick={() => setSection('personality')}
            className={`px-3.5 py-1.5 rounded-full border ${
              section === 'personality'
                ? 'bg-teal-deep text-cream-50 border-teal-deep'
                : 'bg-cream-50 text-teal-deep/70 border-cream-300'
            }`}
          >
            1. Personality Reflection
          </button>
        )}
        <button
          type="button"
          onClick={() => setSection('preferences')}
          className={`px-3.5 py-1.5 rounded-full border ${
            section === 'preferences'
              ? 'bg-teal-deep text-cream-50 border-teal-deep'
              : 'bg-cream-50 text-teal-deep/70 border-cream-300'
          }`}
        >
          {needsPersonality ? '2.' : '1.'} Social Preferences
        </button>
        <button
          type="button"
          onClick={() => setSection('interests')}
          className={`px-3.5 py-1.5 rounded-full border ${
            section === 'interests'
              ? 'bg-teal-deep text-cream-50 border-teal-deep'
              : 'bg-cream-50 text-teal-deep/70 border-cream-300'
          }`}
        >
          {needsPersonality ? '3.' : '2.'} Three Interests
        </button>
      </div>

      {/* SECTION 1: MINI-IPIP ONE QUESTION AT A TIME */}
      {section === 'personality' && needsPersonality && (
        <div className="bg-cream-50 border border-cream-300 rounded-3xl p-6 sm:p-10 shadow-cafe space-y-6">
          <div className="space-y-2">
            <div className="flex items-center justify-between text-xs font-semibold text-coffee-dark">
              <span>Question {qIndex + 1} of {MINI_IPIP_QUESTIONS.length}</span>
              <span>{Math.round(((qIndex + 1) / MINI_IPIP_QUESTIONS.length) * 100)}%</span>
            </div>
            <div className="h-2 rounded-full bg-cream-200 overflow-hidden" role="progressbar" aria-valuenow={qIndex + 1} aria-valuemin={1} aria-valuemax={12}>
              <div
                className="h-full bg-teal-deep transition-all duration-300"
                style={{ width: `${((qIndex + 1) / MINI_IPIP_QUESTIONS.length) * 100}%` }}
              />
            </div>
          </div>

          <AnimatePresence mode="wait">
            <motion.div
              key={currentQuestion.id}
              initial={{ opacity: 0, x: 16 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: -16 }}
              transition={{ duration: 0.2 }}
              className="space-y-6 pt-2"
            >
              <div>
                <p className="text-xs uppercase tracking-widest text-teal-deep/60 font-semibold mb-2">
                  How accurately does this describe you in general?
                </p>
                <h2 className="font-serif text-2xl sm:text-3xl font-semibold text-teal-deep">
                  “{currentQuestion.text}”
                </h2>
              </div>

              <div className="space-y-2.5" role="radiogroup" aria-label={currentQuestion.text}>
                {LIKERT_OPTIONS.map((opt) => {
                  const selected = answers[currentQuestion.id] === opt.value
                  return (
                    <button
                      key={opt.value}
                      type="button"
                      role="radio"
                      aria-checked={selected}
                      onClick={() => selectLikert(opt.value)}
                      className={`w-full text-left px-4 py-3.5 rounded-2xl border flex items-center justify-between transition-all ${
                        selected
                          ? 'bg-teal-deep text-cream-50 border-teal-deep shadow-sm'
                          : 'bg-white text-teal-deep border-cream-300 hover:border-coffee hover:bg-cream-100'
                      }`}
                    >
                      <span className="flex items-center gap-3 text-sm font-medium">
                        <span
                          className={`w-7 h-7 rounded-full flex items-center justify-center text-xs font-bold ${
                            selected ? 'bg-cream-50 text-teal-deep' : 'bg-cream-200 text-teal-deep'
                          }`}
                        >
                          {opt.value}
                        </span>
                        {opt.label}
                      </span>
                      {selected && <Check className="w-4 h-4" />}
                    </button>
                  )
                })}
              </div>
            </motion.div>
          </AnimatePresence>

          {error && (
            <div role="alert" className="text-sm text-red-800 bg-red-50 border border-red-200 rounded-xl px-4 py-2.5">
              {error}
            </div>
          )}

          <div className="flex items-center justify-between pt-4 border-t border-cream-200">
            <button
              type="button"
              disabled={qIndex === 0}
              onClick={() => {
                setError(null)
                setQIndex((prev) => Math.max(0, prev - 1))
              }}
              className="inline-flex items-center gap-1.5 text-sm font-semibold px-4 py-2.5 rounded-xl border border-cream-300 text-teal-deep disabled:opacity-40 hover:bg-cream-100"
            >
              <ArrowLeft className="w-4 h-4" /> Back
            </button>
            <button
              type="button"
              disabled={saving}
              onClick={nextQuestion}
              className="inline-flex items-center gap-1.5 text-sm font-semibold px-6 py-2.5 rounded-xl bg-teal-deep text-cream-50 hover:bg-teal-soft disabled:opacity-60"
            >
              {qIndex === MINI_IPIP_QUESTIONS.length - 1 ? (saving ? 'Saving…' : 'Continue to Preferences') : 'Next'}
              <ArrowRight className="w-4 h-4" />
            </button>
          </div>
        </div>
      )}

      {/* SECTION 2: SOCIAL PREFERENCES */}
      {section === 'preferences' && (
        <form
          onSubmit={submitPreferences}
          className="bg-cream-50 border border-cream-300 rounded-3xl p-6 sm:p-10 shadow-cafe space-y-6"
        >
          <div>
            <h2 className="font-serif text-3xl font-semibold text-teal-deep">Social &amp; Conversation Preferences</h2>
            <p className="text-sm text-teal-deep/75 mt-1">
              These help us pair you with someone whose conversational rhythm complements yours.
            </p>
          </div>

          {(
            Object.entries(SOCIAL_PREF_QUESTIONS) as Array<
              [keyof typeof SOCIAL_PREF_QUESTIONS, (typeof SOCIAL_PREF_QUESTIONS)[keyof typeof SOCIAL_PREF_QUESTIONS]]
            >
          ).map(([field, cfg], idx) => (
            <div key={field} className="space-y-2.5 pt-2">
              <p className="text-sm font-semibold text-teal-deep">
                {idx + 1}. {cfg.question}
              </p>
              <div className="grid sm:grid-cols-3 gap-2.5">
                {cfg.options.map((opt) => {
                  const active = prefs[field] === opt.value
                  return (
                    <button
                      key={opt.value}
                      type="button"
                      onClick={() => setPrefs((p) => ({ ...p, [field]: opt.value }))}
                      aria-pressed={active}
                      className={`text-left px-3.5 py-2.5 rounded-xl border text-xs sm:text-sm font-medium transition-colors ${
                        active
                          ? 'bg-teal-deep text-cream-50 border-teal-deep'
                          : 'bg-white text-teal-deep border-cream-300 hover:bg-cream-100'
                      }`}
                    >
                      {opt.label}
                    </button>
                  )
                })}
              </div>
            </div>
          ))}

          <div className="space-y-4 pt-2 border-t border-cream-200">
            <div>
              <label htmlFor="talk-hours" className="block text-sm font-semibold text-teal-deep mb-1">
                What is something you could talk about for hours? (optional)
              </label>
              <input
                id="talk-hours"
                type="text"
                maxLength={250}
                value={prefs.talk_for_hours_topic}
                onChange={(e) => setPrefs((p) => ({ ...p, talk_for_hours_topic: e.target.value }))}
                placeholder="e.g., film soundtracks, sustainable cities, specialty coffee…"
                className="w-full px-3.5 py-2.5 rounded-xl border border-cream-300 bg-white text-sm"
              />
            </div>

            <div>
              <label htmlFor="private-note" className="block text-sm font-semibold text-teal-deep mb-1">
                Private note for organisers (optional — specific pairing restrictions)
              </label>
              <textarea
                id="private-note"
                rows={2}
                maxLength={500}
                value={prefs.private_organiser_note}
                onChange={(e) => setPrefs((p) => ({ ...p, private_organiser_note: e.target.value }))}
                placeholder="If there is someone attending whom you already know and prefer not to be paired with, share their name privately here. Never shown to participants."
                className="w-full px-3.5 py-2.5 rounded-xl border border-cream-300 bg-white text-sm"
              />
            </div>
          </div>

          {error && (
            <div role="alert" className="text-sm text-red-800 bg-red-50 border border-red-200 rounded-xl px-4 py-2.5">
              {error}
            </div>
          )}

          <div className="flex justify-end">
            <button
              type="submit"
              disabled={saving}
              className="inline-flex items-center gap-2 bg-teal-deep text-cream-50 font-semibold px-6 py-3 rounded-xl hover:bg-teal-soft disabled:opacity-60"
            >
              {saving ? 'Saving…' : 'Save & Choose Interests'}
              <ArrowRight className="w-4 h-4" />
            </button>
          </div>
        </form>
      )}

      {/* SECTION 3: INTERESTS (EXACTLY 3) + OPTIONAL FUN QUESTIONS */}
      {section === 'interests' && (
        <form
          onSubmit={submitInterestsAndFinish}
          className="bg-cream-50 border border-cream-300 rounded-3xl p-6 sm:p-10 shadow-cafe space-y-6"
        >
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="font-serif text-3xl font-semibold text-teal-deep">Choose Exactly Three Interests</h2>
              <p className="text-sm text-teal-deep/75 mt-1">
                Pick the three topics that spark your favourite café conversations.
              </p>
            </div>
            <span
              aria-live="polite"
              className={`px-3.5 py-1.5 rounded-full text-xs font-bold border ${
                selectedSlugs.length === 3
                  ? 'bg-sage-tint text-teal-deep border-sage/40'
                  : 'bg-cream-200 text-coffee-dark border-cream-300'
              }`}
            >
              {selectedSlugs.length} / 3 selected
            </span>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            {allInterests.map((item) => {
              const Icon = ICON_MAP[item.icon_name] || Sparkles
              const selected = selectedSlugs.includes(item.slug)
              return (
                <button
                  key={item.slug}
                  type="button"
                  onClick={() => toggleInterest(item.slug)}
                  aria-pressed={selected}
                  className={`p-3.5 rounded-2xl border text-left transition-all flex flex-col justify-between gap-2.5 min-h-[92px] ${
                    selected
                      ? 'bg-teal-deep text-cream-50 border-teal-deep shadow-sm'
                      : 'bg-white text-teal-deep border-cream-300 hover:border-coffee hover:bg-cream-100'
                  }`}
                >
                  <div className="flex items-center justify-between w-full">
                    <Icon className={`w-5 h-5 ${selected ? 'text-coffee-light' : 'text-coffee'}`} />
                    {selected && <Check className="w-4 h-4" />}
                  </div>
                  <span className="text-xs font-semibold leading-snug">{item.label}</span>
                </button>
              )
            })}
          </div>

          <div className="pt-4 border-t border-cream-200 space-y-4">
            <div>
              <h3 className="font-serif text-xl font-semibold text-teal-deep">Optional Icebreaker Prompts</h3>
              <p className="text-xs text-teal-deep/70">
                Completely optional—never used for automated personality inference and never shared without your permission.
              </p>
            </div>
            <div className="grid sm:grid-cols-2 gap-4">
              <div>
                <label htmlFor="bucket-list" className="block text-xs font-semibold text-teal-deep mb-1">
                  What is something on your bucket list?
                </label>
                <input
                  id="bucket-list"
                  type="text"
                  value={fun.bucket_list}
                  onChange={(e) => setFun((f) => ({ ...f, bucket_list: e.target.value }))}
                  className="w-full px-3 py-2 rounded-xl border border-cream-300 bg-white text-sm"
                />
              </div>
              <div>
                <label htmlFor="unpopular-opinion" className="block text-xs font-semibold text-teal-deep mb-1">
                  What is your most harmless unpopular opinion?
                </label>
                <input
                  id="unpopular-opinion"
                  type="text"
                  value={fun.unpopular_opinion}
                  onChange={(e) => setFun((f) => ({ ...f, unpopular_opinion: e.target.value }))}
                  className="w-full px-3 py-2 rounded-xl border border-cream-300 bg-white text-sm"
                />
              </div>
              <div>
                <label htmlFor="surprising-fact" className="block text-xs font-semibold text-teal-deep mb-1">
                  What is something people are surprised to learn about you?
                </label>
                <input
                  id="surprising-fact"
                  type="text"
                  value={fun.surprising_fact}
                  onChange={(e) => setFun((f) => ({ ...f, surprising_fact: e.target.value }))}
                  className="w-full px-3 py-2 rounded-xl border border-cream-300 bg-white text-sm"
                />
              </div>
              <div>
                <label htmlFor="three-words" className="block text-xs font-semibold text-teal-deep mb-1">
                  Describe yourself in three words
                </label>
                <input
                  id="three-words"
                  type="text"
                  value={fun.three_words}
                  onChange={(e) => setFun((f) => ({ ...f, three_words: e.target.value }))}
                  className="w-full px-3 py-2 rounded-xl border border-cream-300 bg-white text-sm"
                />
              </div>
            </div>
          </div>

          {error && (
            <div role="alert" className="text-sm text-red-800 bg-red-50 border border-red-200 rounded-xl px-4 py-2.5">
              {error}
            </div>
          )}

          <div className="flex items-center justify-between pt-2">
            <button
              type="button"
              onClick={() => setSection('preferences')}
              className="inline-flex items-center gap-1.5 text-sm font-semibold px-4 py-2.5 rounded-xl border border-cream-300 text-teal-deep hover:bg-cream-100"
            >
              <ArrowLeft className="w-4 h-4" /> Back
            </button>
            <button
              type="submit"
              disabled={saving || selectedSlugs.length !== 3}
              className="inline-flex items-center gap-2 bg-aiesec-blue text-white font-semibold px-6 py-3 rounded-xl hover:bg-aiesec-dark disabled:opacity-50"
            >
              {saving ? 'Generating Profile…' : 'View My Café Profile'}
              <ArrowRight className="w-4 h-4" />
            </button>
          </div>
        </form>
      )}
    </div>
  )
}
