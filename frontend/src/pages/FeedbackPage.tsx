import React, { useEffect, useState } from 'react'
import { CheckCircle2, Star } from 'lucide-react'
import { apiRequest } from '../lib/api'
import { useAuth } from '../context/AuthContext'

interface PublicRound {
  id: string
  round_number: number
  name: string
}

export function FeedbackPage() {
  const { token } = useAuth()
  const [rounds, setRounds] = useState<PublicRound[]>([])
  const [comfort, setComfort] = useState(5)
  const [quality, setQuality] = useState(5)
  const [relevance, setRelevance] = useState(4)
  const [favouriteRoundId, setFavouriteRoundId] = useState<string>('')
  const [meaningful, setMeaningful] = useState(true)
  const [attendAgain, setAttendAgain] = useState(true)
  const [suggestions, setSuggestions] = useState('')
  const [submitted, setSubmitted] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    apiRequest<PublicRound[]>('/api/rounds/public')
      .then((list) => {
        setRounds(list)
        if (list[0]) setFavouriteRoundId(list[0].id)
      })
      .catch(() => {})
  }, [])

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError(null)
    try {
      await apiRequest(
        '/api/feedback',
        {
          method: 'POST',
          body: JSON.stringify({
            comfort_rating: comfort,
            conversation_quality_rating: quality,
            shared_interests_relevance: relevance,
            favourite_round_id: favouriteRoundId || null,
            made_meaningful_connection: meaningful,
            would_attend_again: attendAgain,
            suggestions: suggestions || null,
          }),
        },
        token
      )
      setSubmitted(true)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to submit feedback.')
    }
  }

  const RatingRow = ({
    label,
    value,
    onChange,
  }: {
    label: string
    value: number
    onChange: (n: number) => void
  }) => (
    <div className="space-y-1.5">
      <p className="text-sm font-semibold text-teal-deep">{label}</p>
      <div className="flex gap-2">
        {[1, 2, 3, 4, 5].map((n) => (
          <button
            key={n}
            type="button"
            onClick={() => onChange(n)}
            aria-label={`${label}: ${n} out of 5`}
            className={`w-10 h-10 rounded-xl border flex items-center justify-center text-sm font-bold transition-colors ${
              value >= n
                ? 'bg-teal-deep text-cream-50 border-teal-deep'
                : 'bg-white text-teal-deep/60 border-cream-300'
            }`}
          >
            <Star className={`w-4 h-4 ${value >= n ? 'fill-current' : ''}`} />
          </button>
        ))}
      </div>
    </div>
  )

  if (submitted) {
    return (
      <div className="max-w-xl mx-auto px-4 py-16 text-center">
        <div className="bg-cream-50 border border-cream-300 rounded-3xl p-8 space-y-3 shadow-cafe">
          <CheckCircle2 className="w-10 h-10 text-sage mx-auto" />
          <h1 className="font-serif text-3xl font-semibold text-teal-deep">Thank You for Sharing!</h1>
          <p className="text-sm text-teal-deep/80">
            Your reflections help AIESEC organisers tune future café experiences and matching weights.
          </p>
        </div>
      </div>
    )
  }

  return (
    <div className="max-w-2xl mx-auto px-4 py-12">
      <form
        onSubmit={handleSubmit}
        className="bg-cream-50 border border-cream-300 rounded-3xl p-7 sm:p-10 shadow-cafe space-y-6"
      >
        <div>
          <span className="text-xs font-semibold uppercase tracking-widest text-coffee-dark">Post-Event Reflection</span>
          <h1 className="font-serif text-3xl font-semibold text-teal-deep mt-1">Share Your Experience</h1>
        </div>

        <RatingRow label="Comfort with your match" value={comfort} onChange={setComfort} />
        <RatingRow label="Conversation quality" value={quality} onChange={setQuality} />
        <RatingRow label="Relevance of shared interests" value={relevance} onChange={setRelevance} />

        <div>
          <label htmlFor="fav-round" className="block text-sm font-semibold text-teal-deep mb-1.5">
            Favourite event round
          </label>
          <select
            id="fav-round"
            value={favouriteRoundId}
            onChange={(e) => setFavouriteRoundId(e.target.value)}
            className="w-full px-3.5 py-2.5 rounded-xl border border-cream-300 bg-white text-sm"
          >
            {rounds.map((r) => (
              <option key={r.id} value={r.id}>
                Round {r.round_number}: {r.name}
              </option>
            ))}
          </select>
        </div>

        <div className="grid sm:grid-cols-2 gap-4">
          <label className="flex items-center gap-2.5 bg-white border border-cream-300 rounded-xl p-3.5 cursor-pointer text-sm">
            <input
              type="checkbox"
              checked={meaningful}
              onChange={(e) => setMeaningful(e.target.checked)}
              className="h-4 w-4"
            />
            <span>I made a meaningful connection</span>
          </label>
          <label className="flex items-center gap-2.5 bg-white border border-cream-300 rounded-xl p-3.5 cursor-pointer text-sm">
            <input
              type="checkbox"
              checked={attendAgain}
              onChange={(e) => setAttendAgain(e.target.checked)}
              className="h-4 w-4"
            />
            <span>I would attend another event</span>
          </label>
        </div>

        <div>
          <label htmlFor="suggestions" className="block text-sm font-semibold text-teal-deep mb-1.5">
            Suggestions for improvement (optional)
          </label>
          <textarea
            id="suggestions"
            rows={3}
            value={suggestions}
            onChange={(e) => setSuggestions(e.target.value)}
            placeholder="Ideas on café pacing, prompts, or matching…"
            className="w-full px-3.5 py-2.5 rounded-xl border border-cream-300 bg-white text-sm"
          />
        </div>

        {error && (
          <div role="alert" className="text-sm text-red-800 bg-red-50 border border-red-200 rounded-xl px-4 py-2.5">
            {error}
          </div>
        )}

        <button
          type="submit"
          className="w-full bg-teal-deep text-cream-50 font-semibold py-3.5 rounded-2xl hover:bg-teal-soft transition-colors"
        >
          Submit Feedback
        </button>
      </form>
    </div>
  )
}
