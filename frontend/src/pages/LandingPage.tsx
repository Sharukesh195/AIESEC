import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { motion } from 'framer-motion'
import {
  ArrowRight,
  Calendar,
  ChevronDown,
  Coffee,
  Compass,
  Globe,
  HeartHandshake,
  MapPin,
  MessageCircle,
  ShieldCheck,
  Sparkles,
  Users,
} from 'lucide-react'
import { apiRequest } from '../lib/api'
import { CafeTableIllustration, CoffeeCupIllustration } from '../components/illustrations/CafeIllustrations'
import { useAuth } from '../context/AuthContext'

interface PublicEvent {
  name: string
  subtitle: string
  headline: string
  supporting_text: string
  venue_name: string
  venue_address: string
  event_date: string
  capacity: number
  round_duration_minutes: number
  raw_response_retention_days: number
}

const FAQS = [
  {
    q: 'Is Beyond the Bio a dating event?',
    a: 'No. Beyond the Bio is strictly a friendship, networking, personal development, and cultural exchange experience hosted in a relaxed café atmosphere.',
  },
  {
    q: 'Do I have to complete the personality questionnaire?',
    a: 'Personality profiling is completely voluntary. If you prefer to opt out, you can still register and be thoughtfully matched using your three selected interests, shared conversation language, and social preferences.',
  },
  {
    q: 'Is my personality result a psychological diagnosis?',
    a: 'Not at all. We use three short public-domain Mini-IPIP subscales solely as playful conversation inspiration and matching heuristics—never as a clinical assessment or gatekeeper.',
  },
  {
    q: 'Who sees my answers and scores?',
    a: 'Only you see your full personal results card. Other participants never see your email, raw answers, or personality scores. Even your chosen interests are only shared with your match if you opt in.',
  },
  {
    q: 'How are table matches created on event day?',
    a: 'Once participants check in at the café, our matching engine pairs attendees who share a common conversation language and respect any private do-not-pair requests, optimising for meaningful one-on-one chats.',
  },
]

export function LandingPage() {
  const { user, participant } = useAuth()
  const [eventInfo, setEventInfo] = useState<PublicEvent | null>(null)
  const [openFaq, setOpenFaq] = useState<number | null>(0)

  useEffect(() => {
    apiRequest<PublicEvent>('/api/event')
      .then(setEventInfo)
      .catch(() => {
        // Fallback defaults aligned with configurable schema
        setEventInfo({
          name: 'Beyond the Bio',
          subtitle: 'An AIESEC Experience',
          headline: 'Strangers today. Stories tomorrow.',
          supporting_text: '60 people. Meaningful conversations. Connections beyond the ordinary.',
          venue_name: 'Venue Configurable by Organiser',
          venue_address: 'Details shared upon confirmation',
          event_date: 'Date Configurable by Organiser',
          capacity: 60,
          round_duration_minutes: 20,
          raw_response_retention_days: 30,
        })
      })
  }, [])

  const primaryCtaTarget = !user ? '/auth' : !participant ? '/register' : '/assessment'

  return (
    <div className="overflow-x-hidden">
      {/* Hero Section */}
      <section className="max-w-6xl mx-auto px-4 sm:px-6 pt-12 pb-16 md:pt-20 md:pb-24">
        <div className="grid lg:grid-cols-12 gap-10 items-center">
          <motion.div
            initial={{ opacity: 0, y: 14 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.45 }}
            className="lg:col-span-7 space-y-6"
          >
            <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-sage-tint border border-sage/30 text-teal-deep text-xs font-semibold tracking-wide uppercase">
              <span className="w-2 h-2 rounded-full bg-aiesec-blue" />
              {eventInfo?.subtitle || 'An AIESEC Experience'} · 18+ Social Café Event
            </div>

            <div>
              <p className="text-sm font-semibold uppercase tracking-widest text-coffee-dark mb-2">
                {eventInfo?.name || 'Beyond the Bio'}
              </p>
              <h1 className="font-serif text-4xl sm:text-5xl lg:text-[54px] font-semibold text-teal-deep leading-[1.1] tracking-tight">
                {eventInfo?.headline || 'Strangers today. Stories tomorrow.'}
              </h1>
            </div>

            <p className="text-lg sm:text-xl text-teal-deep/80 max-w-xl leading-relaxed">
              {eventInfo?.supporting_text ||
                '60 people. Meaningful conversations. Connections beyond the ordinary.'}
            </p>

            <div className="flex flex-col sm:flex-row gap-3.5 pt-2">
              <Link
                to={primaryCtaTarget}
                className="inline-flex items-center justify-center gap-2 bg-teal-deep text-cream-50 font-semibold px-6 py-3.5 rounded-2xl shadow-cafe hover:bg-teal-soft transition-colors"
              >
                Discover Your Personality
                <ArrowRight className="w-4 h-4" />
              </Link>
              <a
                href="#how-it-works"
                className="inline-flex items-center justify-center gap-2 bg-cream-50 text-teal-deep font-semibold px-6 py-3.5 rounded-2xl border border-cream-300 hover:bg-cream-200 transition-colors"
              >
                How It Works
              </a>
            </div>

            <div className="flex flex-wrap items-center gap-6 pt-3 text-xs sm:text-sm text-teal-deep/75">
              <span className="inline-flex items-center gap-1.5">
                <Users className="w-4 h-4 text-coffee" /> ~{eventInfo?.capacity || 60} Curated Guests
              </span>
              <span className="inline-flex items-center gap-1.5">
                <Coffee className="w-4 h-4 text-coffee" /> Guided Café Rounds
              </span>
              <span className="inline-flex items-center gap-1.5">
                <ShieldCheck className="w-4 h-4 text-sage" /> Friendship &amp; Exchange (Not Dating)
              </span>
            </div>
          </motion.div>

          <motion.div
            initial={{ opacity: 0, scale: 0.97 }}
            animate={{ opacity: 1, scale: 1 }}
            transition={{ duration: 0.5, delay: 0.1 }}
            className="lg:col-span-5 flex justify-center"
          >
            <div className="bg-cream-50 border border-cream-300 rounded-[28px] p-6 sm:p-8 shadow-cafe w-full max-w-md">
              <CafeTableIllustration />
              <div className="mt-4 pt-4 border-t border-cream-200 flex items-center justify-between text-xs text-teal-deep/75">
                <span className="font-medium">Warm conversations, thoughtfully paired</span>
                <span className="px-2.5 py-1 rounded-full bg-cream-200 font-semibold text-coffee-dark">
                  {eventInfo?.round_duration_minutes || 20} min / round
                </span>
              </div>
            </div>
          </motion.div>
        </div>
      </section>

      {/* About the Experience */}
      <section className="bg-cream-50 border-y border-cream-300/70 py-16">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 grid md:grid-cols-12 gap-10 items-center">
          <div className="md:col-span-4 flex justify-center">
            <div className="bg-cream-100 rounded-3xl p-8 border border-cream-300/70 flex flex-col items-center text-center">
              <CoffeeCupIllustration className="w-28 h-28 mb-4" />
              <p className="font-serif text-lg font-semibold text-teal-deep">Skip the Small Talk</p>
              <p className="text-xs text-teal-deep/70 mt-1">
                Leave behind awkward networking rooms and surface-level bios.
              </p>
            </div>
          </div>
          <div className="md:col-span-8 space-y-4">
            <span className="text-xs font-semibold uppercase tracking-widest text-aiesec-blue">
              About the Experience
            </span>
            <h2 className="font-serif text-3xl sm:text-4xl font-semibold text-teal-deep">
              Real conversations deserve better than a two-line bio.
            </h2>
            <p className="text-teal-deep/80 leading-relaxed">
              <strong>Beyond the Bio</strong> brings together around 60 curious young adults (18+) in a welcoming local café. Instead of leaving you to wander the room wondering who to talk to, we thoughtfully pair you for relaxed one-on-one chats across themed rounds—built around shared interests, conversation pace, and cultural curiosity.
            </p>
            <p className="text-teal-deep/80 leading-relaxed">
              Whether you are here to make genuine friends, exchange global perspectives, or step gently outside your comfort zone, every table comes with tailored conversation starters so you can dive straight into stories that matter.
            </p>
          </div>
        </div>
      </section>

      {/* How Matching Works */}
      <section id="how-it-works" className="max-w-6xl mx-auto px-4 sm:px-6 py-16 sm:py-20">
        <div className="max-w-2xl mb-12">
          <span className="text-xs font-semibold uppercase tracking-widest text-coffee-dark">
            How Personality-Based Matching Works
          </span>
          <h2 className="font-serif text-3xl sm:text-4xl font-semibold text-teal-deep mt-2">
            Thoughtful, transparent pairing—never a black box.
          </h2>
        </div>

        <div className="grid md:grid-cols-4 gap-5">
          {[
            {
              icon: Sparkles,
              title: '1. Share Your Rhythm',
              text: 'Complete a 12-item Mini-IPIP reflection (optional), your conversation style preferences, and pick 3 core interests.',
            },
            {
              icon: Compass,
              title: '2. Discover Your Card',
              text: 'Unlock an illustrated café profile card with your conversation strengths—or an interests-first profile if you opt out.',
            },
            {
              icon: MessageCircle,
              title: '3. Smart Compatibility',
              text: 'Our server-side NetworkX optimiser pairs checked-in guests who share a language, weighing interests, conversation pace, and goals.',
            },
            {
              icon: HeartHandshake,
              title: '4. Meet at Your Table',
              text: 'When a round opens, reveal your table number, partner’s preferred name, and tailored conversation starters.',
            },
          ].map((step) => (
            <div
              key={step.title}
              className="bg-cream-50 rounded-3xl p-6 border border-cream-300/80 shadow-card flex flex-col justify-between"
            >
              <div>
                <div className="w-11 h-11 rounded-2xl bg-sage-tint text-teal-deep flex items-center justify-center mb-4">
                  <step.icon className="w-5 h-5" />
                </div>
                <h3 className="font-serif text-xl font-semibold text-teal-deep mb-2">{step.title}</h3>
                <p className="text-sm text-teal-deep/75 leading-relaxed">{step.text}</p>
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* What Participants Can Expect + Event Journey */}
      <section className="bg-teal-deep text-cream-50 py-16 sm:py-20">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 grid lg:grid-cols-2 gap-12">
          <div className="space-y-6">
            <span className="text-xs font-semibold uppercase tracking-widest text-coffee-light">
              What You Can Expect
            </span>
            <h2 className="font-serif text-3xl sm:text-4xl font-semibold">
              Designed for warmth, psychological safety, and curiosity.
            </h2>
            <ul className="space-y-4 text-sm sm:text-base text-cream-100/85">
              <li className="flex gap-3">
                <span className="w-6 h-6 rounded-full bg-aiesec-blue/20 text-aiesec-blue flex items-center justify-center shrink-0 mt-0.5 font-bold text-xs">
                  ✓
                </span>
                <span>
                  <strong>No awkward cold approaches:</strong> Every round assigns clear table numbers and gentle icebreakers.
                </span>
              </li>
              <li className="flex gap-3">
                <span className="w-6 h-6 rounded-full bg-aiesec-blue/20 text-aiesec-blue flex items-center justify-center shrink-0 mt-0.5 font-bold text-xs">
                  ✓
                </span>
                <span>
                  <strong>Respect for your boundaries:</strong> Request not to be paired with people you already know or share private pairing notes with organisers.
                </span>
              </li>
              <li className="flex gap-3">
                <span className="w-6 h-6 rounded-full bg-aiesec-blue/20 text-aiesec-blue flex items-center justify-center shrink-0 mt-0.5 font-bold text-xs">
                  ✓
                </span>
                <span>
                  <strong>Mutual-consent contact sharing:</strong> Contacts are never auto-disclosed; exchange handles only if both of you opt in.
                </span>
              </li>
            </ul>
          </div>

          <div className="bg-teal-dark/70 border border-white/10 rounded-3xl p-6 sm:p-8 space-y-5">
            <h3 className="font-serif text-2xl font-semibold text-cream-50">The Event Journey</h3>
            <div className="space-y-4">
              {[
                {
                  badge: 'Round 1',
                  name: 'The Comfort Match',
                  desc: 'Ease into the café with someone who shares your interests and conversational cadence.',
                },
                {
                  badge: 'Round 2',
                  name: 'The Unexpected Match',
                  desc: 'Fresh pairings with complementary perspectives (when both guests welcome variety) and zero repeat matches.',
                },
                {
                  badge: 'Round 3',
                  name: 'The Connection Circle',
                  desc: 'Small café table circles of 4–6 guests to weave stories together before wrapping up.',
                },
              ].map((r) => (
                <div key={r.badge} className="flex gap-4 items-start bg-white/5 rounded-2xl p-4">
                  <span className="px-2.5 py-1 rounded-lg bg-coffee text-cream-50 text-xs font-semibold shrink-0">
                    {r.badge}
                  </span>
                  <div>
                    <h4 className="font-serif text-lg font-medium text-cream-50">{r.name}</h4>
                    <p className="text-xs sm:text-sm text-cream-200/80 mt-0.5">{r.desc}</p>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </section>

      {/* Event Information & About AIESEC */}
      <section className="max-w-6xl mx-auto px-4 sm:px-6 py-16 sm:py-20 grid md:grid-cols-2 gap-8">
        <div className="bg-cream-50 rounded-3xl p-7 border border-cream-300 shadow-card space-y-4">
          <span className="text-xs font-semibold uppercase tracking-widest text-coffee-dark">
            Event Information
          </span>
          <h2 className="font-serif text-2xl sm:text-3xl font-semibold text-teal-deep">
            Café Logistics &amp; Capacity
          </h2>
          <div className="space-y-3 text-sm text-teal-deep/85 pt-2">
            <div className="flex items-start gap-3">
              <MapPin className="w-5 h-5 text-coffee shrink-0 mt-0.5" />
              <div>
                <p className="font-semibold">{eventInfo?.venue_name || 'Configurable Venue'}</p>
                <p className="text-teal-deep/70">{eventInfo?.venue_address || 'Configured by Organiser'}</p>
              </div>
            </div>
            <div className="flex items-start gap-3">
              <Calendar className="w-5 h-5 text-coffee shrink-0 mt-0.5" />
              <div>
                <p className="font-semibold">{eventInfo?.event_date || 'Date Configurable'}</p>
                <p className="text-teal-deep/70">
                  {eventInfo?.capacity || 60} seats · {eventInfo?.round_duration_minutes || 20}-minute guided rounds
                </p>
              </div>
            </div>
          </div>
          <p className="text-xs text-teal-deep/65 pt-2">
            Event details are managed directly by AIESEC organisers and update automatically once confirmed.
          </p>
        </div>

        <div className="bg-sage-tint rounded-3xl p-7 border border-sage/30 space-y-4">
          <span className="text-xs font-semibold uppercase tracking-widest text-aiesec-blue">
            About AIESEC
          </span>
          <h2 className="font-serif text-2xl sm:text-3xl font-semibold text-teal-deep">
            Connecting youth across cultures since 1948.
          </h2>
          <p className="text-sm text-teal-deep/80 leading-relaxed">
            AIESEC is a global, non-political, independent, not-for-profit youth-run organisation dedicated to developing leadership potential through cross-cultural exchange and practical experiences.
          </p>
          <p className="text-sm text-teal-deep/80 leading-relaxed">
            <strong>Beyond the Bio</strong> brings AIESEC’s spirit of open dialogue into a local café—creating space for young adults from diverse backgrounds to listen, learn, and build authentic friendships.
          </p>
          <div className="flex items-center gap-2 text-xs font-semibold text-teal-deep pt-1">
            <Globe className="w-4 h-4 text-aiesec-blue" /> Youth Leadership · Cultural Exchange · Friendship
          </div>
        </div>
      </section>

      {/* FAQ */}
      <section className="max-w-4xl mx-auto px-4 sm:px-6 pb-16">
        <div className="text-center mb-10">
          <span className="text-xs font-semibold uppercase tracking-widest text-coffee-dark">FAQ</span>
          <h2 className="font-serif text-3xl font-semibold text-teal-deep mt-2">
            Frequently Asked Questions
          </h2>
        </div>

        <div className="space-y-3">
          {FAQS.map((item, idx) => {
            const isOpen = openFaq === idx
            return (
              <div key={item.q} className="bg-cream-50 rounded-2xl border border-cream-300 overflow-hidden">
                <button
                  type="button"
                  onClick={() => setOpenFaq(isOpen ? null : idx)}
                  aria-expanded={isOpen}
                  className="w-full px-6 py-4 text-left flex items-center justify-between gap-4 font-semibold text-teal-deep hover:bg-cream-100 transition-colors"
                >
                  <span>{item.q}</span>
                  <ChevronDown className={`w-5 h-5 shrink-0 transition-transform ${isOpen ? 'rotate-180' : ''}`} />
                </button>
                {isOpen && (
                  <div className="px-6 pb-5 text-sm text-teal-deep/80 leading-relaxed border-t border-cream-200 pt-3">
                    {item.a}
                  </div>
                )}
              </div>
            )
          })}
        </div>
      </section>

      {/* Registration CTA + Privacy & Code of Conduct Summary */}
      <section className="max-w-6xl mx-auto px-4 sm:px-6 pb-8">
        <div className="bg-cream-50 rounded-[32px] border border-cream-300 p-8 sm:p-12 shadow-cafe text-center space-y-6">
          <h2 className="font-serif text-3xl sm:text-4xl font-semibold text-teal-deep">
            Ready to pull up a chair?
          </h2>
          <p className="text-teal-deep/80 max-w-xl mx-auto">
            Reserve your spot, share your conversation style, and discover your café profile in under five minutes.
          </p>
          <div className="flex flex-col sm:flex-row justify-center gap-3">
            <Link
              to={primaryCtaTarget}
              className="inline-flex items-center justify-center gap-2 bg-aiesec-blue text-white font-semibold px-7 py-3.5 rounded-2xl hover:bg-aiesec-dark transition-colors shadow-sm"
            >
              Discover Your Personality
              <ArrowRight className="w-4 h-4" />
            </Link>
            <Link
              to="/privacy"
              className="inline-flex items-center justify-center gap-2 bg-cream-100 text-teal-deep font-semibold px-6 py-3.5 rounded-2xl border border-cream-300 hover:bg-cream-200 transition-colors"
            >
              Read Privacy Notice &amp; Code of Conduct
            </Link>
          </div>
          <p className="text-xs text-teal-deep/65 max-w-2xl mx-auto">
            Privacy &amp; Consent: Raw personality questionnaire responses are automatically scheduled for deletion after{' '}
            {eventInfo?.raw_response_retention_days || 30} days. You may opt out of personality profiling, update your sharing permissions, or delete your registration data at any time.
          </p>
        </div>
      </section>
    </div>
  )
}
