import { ShieldCheck, Trash2, Lock } from 'lucide-react'
import { Link } from 'react-router-dom'

export function PrivacyCodePage() {
  return (
    <div className="max-w-3xl mx-auto px-4 py-12 space-y-8">
      <div className="bg-cream-50 border border-cream-300 rounded-3xl p-7 sm:p-10 shadow-cafe space-y-6">
        <div className="flex items-center gap-3">
          <span className="w-10 h-10 rounded-xl bg-sage-tint text-teal-deep flex items-center justify-center">
            <ShieldCheck className="w-5 h-5" />
          </span>
          <div>
            <h1 className="font-serif text-3xl font-semibold text-teal-deep">Privacy Notice &amp; Code of Conduct</h1>
            <p className="text-xs text-teal-deep/70">Version 1.0 · Beyond the Bio · An AIESEC Experience</p>
          </div>
        </div>

        <section className="space-y-2 text-sm text-teal-deep/85 leading-relaxed">
          <h2 className="font-serif text-xl font-semibold text-teal-deep flex items-center gap-2">
            <Lock className="w-4 h-4 text-coffee" /> How Your Data Is Used
          </h2>
          <p>
            We collect your registration details, conversation preferences and three interests, plus your answers to the 12 Mini-IPIP questions if you agree to answer them. We use this only to organise seating and accessibility for this event.
          </p>
          <ul className="list-disc pl-5 space-y-1.5">
            <li><strong>Personality questions are optional:</strong> Skipping them never stops you from coming. We seat you using your interests, languages and conversation preferences.</li>
            <li><strong>No diagnostic claims:</strong> Event archetypes and trait summaries are playful conversation prompts, not psychological diagnoses or scientific predictions of friendship.</li>
            <li><strong>Strict confidentiality:</strong> Other attendees never see your email address, raw questionnaire answers, personality trait scores, or private organiser notes.</li>
            <li><strong>Raw answers deleted after 30 days:</strong> Your answers to the 12 Mini-IPIP questions are scheduled for deletion 30 days after you submit them.</li>
            <li><strong>Friends you list:</strong> If you give the emails of friends you're coming with, we use them only to seat you at different tables. Other guests never see them, and if one of those friends deletes their registration, their email is removed from your list.</li>
            <li><strong>No third-party AI sharing:</strong> Participant responses are never sent to external AI APIs.</li>
            <li><strong>Contacts only by mutual consent:</strong> We share contact details between two guests only if both opt in.</li>
          </ul>
        </section>

        <section id="conduct" className="space-y-2 text-sm text-teal-deep/85 leading-relaxed pt-4 border-t border-cream-200">
          <h2 className="font-serif text-xl font-semibold text-teal-deep">Event Code of Conduct</h2>
          <ul className="list-disc pl-5 space-y-1.5">
            <li><strong>Friendship &amp; exchange first:</strong> Beyond the Bio is for friendship, networking, personal growth and cultural exchange. It is not a dating event.</li>
            <li><strong>Respect &amp; inclusion:</strong> Welcome diverse backgrounds, languages, and perspectives. Harassment, discrimination, or unsolicited advances will result in immediate removal.</li>
            <li><strong>Right to step away:</strong> If you feel uncomfortable at your table at any point, use the "Ask for Help or a Different Table" button on your dashboard or talk to an AIESEC host.</li>
          </ul>
        </section>

        <section className="space-y-2 text-sm text-teal-deep/85 leading-relaxed pt-4 border-t border-cream-200">
          <h2 className="font-serif text-xl font-semibold text-teal-deep flex items-center gap-2">
            <Trash2 className="w-4 h-4 text-coffee" /> Your Rights &amp; Data Deletion
          </h2>
          <p>
            You can update your sharing permissions, hide or change your displayed archetype, or permanently delete your participant record at any time from your{' '}
            <Link to="/dashboard" className="text-aiesec-blue underline font-medium">
              Participant Dashboard
            </Link>
            .
          </p>
        </section>
      </div>
    </div>
  )
}
