import React, { useEffect, useState } from 'react'
import { Bar, BarChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { Save } from 'lucide-react'
import { apiRequest } from '../../lib/api'
import { useAuth } from '../../context/AuthContext'

interface AdminOverviewData {
  event: {
    id: string
    name: string
    subtitle: string
    venue_name: string
    venue_address: string
    event_date: string
    capacity: number
    round_duration_minutes: number
    raw_response_retention_days: number
  }
  metrics: {
    total_registrations: number
    completed_questionnaires: number
    checked_in: number
    absent: number
    withdrawn: number
    awaiting_matching: number
    generated_pairs: number
    available_tables: number
    average_matching_score: number
    unmatched_participants: number
    open_assistance_requests: number
  }
  trait_averages: {
    extraversion: number
    agreeableness: number
    intellect: number
    profiled_count: number
  }
  popular_interests: Array<{ name: string; count: number }>
  conversation_preferences: {
    depth: Array<{ name: string; count: number }>
    pace: Array<{ name: string; count: number }>
    goals: Array<{ name: string; count: number }>
  }
  assistance_requests: Array<{
    id: string
    participant_code: string
    preferred_name: string
    request_type: string
    message: string | null
    status: string
    created_at: string
  }>
}

export function AdminOverviewPage() {
  const { token } = useAuth()
  const [data, setData] = useState<AdminOverviewData | null>(null)
  const [eventForm, setEventForm] = useState({
    venue_name: '',
    venue_address: '',
    event_date: '',
    capacity: 60,
    round_duration_minutes: 20,
    raw_response_retention_days: 30,
  })
  const [savedMsg, setSavedMsg] = useState<string | null>(null)

  const load = () => {
    apiRequest<AdminOverviewData>('/api/admin/overview', {}, token).then((res) => {
      setData(res)
      setEventForm({
        venue_name: res.event.venue_name,
        venue_address: res.event.venue_address,
        event_date: res.event.event_date,
        capacity: res.event.capacity,
        round_duration_minutes: res.event.round_duration_minutes,
        raw_response_retention_days: res.event.raw_response_retention_days,
      })
    })
  }

  useEffect(() => {
    if (token) load()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token])

  const saveEventConfig = async (e: React.FormEvent) => {
    e.preventDefault()
    setSavedMsg(null)
    await apiRequest('/api/admin/event', { method: 'PATCH', body: JSON.stringify(eventForm) }, token)
    setSavedMsg('Event configuration updated.')
    load()
  }

  if (!data) return <div className="text-sm text-teal-deep/70 py-10">Loading overview…</div>

  const traitChartData = [
    { name: 'Extraversion', avg: data.trait_averages.extraversion },
    { name: 'Agreeableness', avg: data.trait_averages.agreeableness },
    { name: 'Intellect / Imag.', avg: data.trait_averages.intellect },
  ]

  const kpis = [
    { label: 'Total Registrations', value: data.metrics.total_registrations },
    { label: 'Completed Questionnaires', value: data.metrics.completed_questionnaires },
    { label: 'Checked-In', value: data.metrics.checked_in },
    { label: 'Absent / Not Checked-In', value: data.metrics.absent },
    { label: 'Awaiting Matching', value: data.metrics.awaiting_matching },
    { label: 'Generated Pairs / Groups', value: data.metrics.generated_pairs },
    { label: 'Available Tables', value: data.metrics.available_tables },
    { label: 'Avg Internal Score', value: `${data.metrics.average_matching_score}%` },
  ]

  return (
    <div className="space-y-8">
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        {kpis.map((k) => (
          <div key={k.label} className="bg-cream-50 border border-cream-300 rounded-2xl p-5 shadow-card">
            <p className="text-xs font-semibold text-teal-deep/70">{k.label}</p>
            <p className="font-serif text-3xl font-semibold text-teal-deep mt-1">{k.value}</p>
          </div>
        ))}
      </div>

      {/* Charts */}
      <div className="grid lg:grid-cols-2 gap-6">
        <div className="bg-cream-50 border border-cream-300 rounded-3xl p-6 h-80">
          <h2 className="font-serif text-lg font-semibold text-teal-deep mb-1">
            Aggregate Personality Trait Averages ({data.trait_averages.profiled_count} profiled)
          </h2>
          <ResponsiveContainer width="100%" height="85%">
            <BarChart data={traitChartData}>
              <XAxis dataKey="name" tick={{ fontSize: 12, fill: '#183C43' }} />
              <YAxis domain={[0, 100]} tick={{ fontSize: 12, fill: '#183C43' }} />
              <Tooltip />
              <Bar dataKey="avg" fill="#183C43" radius={[8, 8, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>

        <div className="bg-cream-50 border border-cream-300 rounded-3xl p-6 h-80">
          <h2 className="font-serif text-lg font-semibold text-teal-deep mb-1">Popular Interests</h2>
          <ResponsiveContainer width="100%" height="85%">
            <BarChart data={data.popular_interests.slice(0, 8)} layout="vertical" margin={{ left: 10 }}>
              <XAxis type="number" hide />
              <YAxis type="category" dataKey="name" width={155} tick={{ fontSize: 11, fill: '#183C43' }} />
              <Tooltip />
              <Bar dataKey="count" fill="#A47551" radius={[0, 8, 8, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Conversation Preferences & Assistance Requests */}
      <div className="grid lg:grid-cols-2 gap-6">
        <div className="bg-cream-50 border border-cream-300 rounded-3xl p-6 space-y-4">
          <h2 className="font-serif text-xl font-semibold text-teal-deep">Conversation Preferences</h2>
          <div className="grid sm:grid-cols-3 gap-4 text-xs">
            <div>
              <p className="font-bold text-coffee-dark uppercase mb-2">Depth</p>
              {data.conversation_preferences.depth.map((d) => (
                <div key={d.name} className="flex justify-between py-1 border-b border-cream-200">
                  <span className="capitalize">{d.name}</span>
                  <strong>{d.count}</strong>
                </div>
              ))}
            </div>
            <div>
              <p className="font-bold text-coffee-dark uppercase mb-2">Pace</p>
              {data.conversation_preferences.pace.map((d) => (
                <div key={d.name} className="flex justify-between py-1 border-b border-cream-200">
                  <span className="capitalize">{d.name}</span>
                  <strong>{d.count}</strong>
                </div>
              ))}
            </div>
            <div>
              <p className="font-bold text-coffee-dark uppercase mb-2">Goals</p>
              {data.conversation_preferences.goals.map((d) => (
                <div key={d.name} className="flex justify-between py-1 border-b border-cream-200">
                  <span className="capitalize">{d.name.replace('_', ' ')}</span>
                  <strong>{d.count}</strong>
                </div>
              ))}
            </div>
          </div>
        </div>

        <div className="bg-cream-50 border border-cream-300 rounded-3xl p-6 space-y-3">
          <h2 className="font-serif text-xl font-semibold text-teal-deep">
            Assistance &amp; Reassignment Requests ({data.metrics.open_assistance_requests} open)
          </h2>
          {data.assistance_requests.length === 0 ? (
            <p className="text-xs text-teal-deep/70">No participant assistance requests yet.</p>
          ) : (
            <ul className="space-y-2 max-h-48 overflow-y-auto text-xs">
              {data.assistance_requests.map((req) => (
                <li key={req.id} className="bg-white border border-cream-300 rounded-xl p-3">
                  <div className="flex justify-between font-semibold text-teal-deep">
                    <span>
                      {req.participant_code} ({req.preferred_name}) — {req.request_type}
                    </span>
                    <span className="uppercase text-aiesec-blue">{req.status}</span>
                  </div>
                  {req.message && <p className="text-teal-deep/75 mt-1">{req.message}</p>}
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>

      {/* Configurable Event Details */}
      <form onSubmit={saveEventConfig} className="bg-cream-50 border border-cream-300 rounded-3xl p-6 space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="font-serif text-xl font-semibold text-teal-deep">Configurable Event Information</h2>
          {savedMsg && <span className="text-xs font-semibold text-sage">{savedMsg}</span>}
        </div>
        <div className="grid sm:grid-cols-3 gap-4 text-sm">
          <div>
            <label className="block text-xs font-semibold mb-1">Venue Name</label>
            <input
              type="text"
              value={eventForm.venue_name}
              onChange={(e) => setEventForm((f) => ({ ...f, venue_name: e.target.value }))}
              className="w-full px-3 py-2 rounded-xl border border-cream-300 bg-white"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">Venue Address</label>
            <input
              type="text"
              value={eventForm.venue_address}
              onChange={(e) => setEventForm((f) => ({ ...f, venue_address: e.target.value }))}
              className="w-full px-3 py-2 rounded-xl border border-cream-300 bg-white"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">Event Date &amp; Time</label>
            <input
              type="text"
              value={eventForm.event_date}
              onChange={(e) => setEventForm((f) => ({ ...f, event_date: e.target.value }))}
              className="w-full px-3 py-2 rounded-xl border border-cream-300 bg-white"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">Event Capacity</label>
            <input
              type="number"
              min={2}
              max={500}
              value={eventForm.capacity}
              onChange={(e) => setEventForm((f) => ({ ...f, capacity: Number(e.target.value) }))}
              className="w-full px-3 py-2 rounded-xl border border-cream-300 bg-white"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">Default Round Duration (min)</label>
            <input
              type="number"
              min={5}
              max={120}
              value={eventForm.round_duration_minutes}
              onChange={(e) => setEventForm((f) => ({ ...f, round_duration_minutes: Number(e.target.value) }))}
              className="w-full px-3 py-2 rounded-xl border border-cream-300 bg-white"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">Raw Response Retention (days)</label>
            <input
              type="number"
              min={1}
              max={365}
              value={eventForm.raw_response_retention_days}
              onChange={(e) => setEventForm((f) => ({ ...f, raw_response_retention_days: Number(e.target.value) }))}
              className="w-full px-3 py-2 rounded-xl border border-cream-300 bg-white"
            />
          </div>
        </div>
        <button
          type="submit"
          className="inline-flex items-center gap-1.5 bg-teal-deep text-cream-50 text-xs font-semibold px-5 py-2.5 rounded-xl hover:bg-teal-soft"
        >
          <Save className="w-4 h-4" /> Save Event Settings
        </button>
      </form>
    </div>
  )
}
