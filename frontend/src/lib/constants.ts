export const LIKERT_OPTIONS = [
  { value: 1, label: 'Very inaccurate' },
  { value: 2, label: 'Moderately inaccurate' },
  { value: 3, label: 'Neither accurate nor inaccurate' },
  { value: 4, label: 'Moderately accurate' },
  { value: 5, label: 'Very accurate' },
] as const

// Exact 12 Mini-IPIP items in exact order; trait labels intentionally omitted during completion
export const MINI_IPIP_QUESTIONS = [
  { id: 'q1', text: 'Am the life of the party.' },
  { id: 'q2', text: "Sympathize with others' feelings." },
  { id: 'q3', text: 'Have a vivid imagination.' },
  { id: 'q4', text: "Don't talk a lot." },
  { id: 'q5', text: 'Am not really interested in others.' },
  { id: 'q6', text: 'Have difficulty understanding abstract ideas.' },
  { id: 'q7', text: 'Talk to a lot of different people at parties.' },
  { id: 'q8', text: "Feel others' emotions." },
  { id: 'q9', text: 'Am not interested in abstract ideas.' },
  { id: 'q10', text: 'Keep in the background.' },
  { id: 'q11', text: "Am not interested in other people's problems." },
  { id: 'q12', text: 'Do not have a good imagination.' },
] as const

export const LANGUAGE_OPTIONS = [
  'English',
  'Hindi',
  'Tamil',
  'Spanish',
  'French',
  'Mandarin',
  'Arabic',
  'German',
  'Portuguese',
  'Japanese',
] as const

export const ARCHETYPE_NAMES = [
  'The Social Butterfly',
  'The Deep Thinker',
  'The Explorer',
  'The Empath',
  'The Observer',
  'The Connector',
  'The Adventurer',
  'The Chameleon',
] as const

export const SOCIAL_PREF_QUESTIONS = {
  conversation_depth: {
    question: 'What kind of conversations do you enjoy?',
    options: [
      { value: 'lighthearted', label: 'Lighthearted and funny' },
      { value: 'deep', label: 'Deep and meaningful' },
      { value: 'mix', label: 'A mix of both' },
    ],
  },
  initiation_style: {
    question: 'When meeting someone new, what do you usually do?',
    options: [
      { value: 'initiate', label: 'Initiate the conversation' },
      { value: 'prefer_other', label: 'Prefer the other person to initiate' },
      { value: 'depends', label: 'Depends on the situation' },
    ],
  },
  conversation_pace: {
    question: 'What conversation pace do you prefer?',
    options: [
      { value: 'slow', label: 'Slow and relaxed' },
      { value: 'fast', label: 'Fast and energetic' },
      { value: 'either', label: 'Either' },
    ],
  },
  partner_preference: {
    question: 'What kind of person would you like to meet?',
    options: [
      { value: 'similar', label: 'Someone similar to me' },
      { value: 'different', label: 'Someone different from me' },
      { value: 'open', label: 'Open to anyone' },
    ],
  },
  event_goal: {
    question: 'What are you hoping to gain from this event?',
    options: [
      { value: 'new_friendships', label: 'New friendships' },
      { value: 'professional_networking', label: 'Professional networking' },
      { value: 'new_perspectives', label: 'New perspectives' },
      { value: 'comfort_zone', label: 'Stepping outside my comfort zone' },
      { value: 'having_fun', label: 'Having fun' },
    ],
  },
  different_energy_openness: {
    question: 'Would you enjoy meeting someone with a different social energy from yours?',
    options: [
      { value: 'yes', label: 'Yes' },
      { value: 'no_preference', label: 'No preference' },
      { value: 'prefer_similar', label: 'Prefer similar social energy' },
    ],
  },
  avoid_known_people: {
    question: 'Would you prefer not to be paired with someone you already know?',
    options: [
      { value: 'yes', label: 'Yes' },
      { value: 'no_preference', label: 'No preference' },
    ],
  },
} as const
