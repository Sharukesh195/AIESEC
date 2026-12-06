import type { Config } from 'tailwindcss'

export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        cream: {
          DEFAULT: '#F8F3E9',
          50: '#FFFDF9',
          100: '#F8F3E9',
          200: '#EFE6D5',
          300: '#E2D4BC',
        },
        teal: {
          deep: '#183C43',
          dark: '#112C31',
          soft: '#24545D',
        },
        coffee: {
          DEFAULT: '#A47551',
          light: '#C49A79',
          dark: '#7D5435',
        },
        aiesec: {
          blue: '#037EF3',
          dark: '#0262BD',
        },
        sage: {
          DEFAULT: '#5E7C68',
          light: '#8BA893',
          tint: '#E7EFE9',
        },
      },
      fontFamily: {
        serif: ['Fraunces', 'Georgia', 'serif'],
        sans: ['Plus Jakarta Sans', 'system-ui', 'sans-serif'],
      },
      boxShadow: {
        cafe: '0 10px 30px -10px rgba(24, 60, 67, 0.12)',
        card: '0 4px 20px -4px rgba(164, 117, 81, 0.12)',
      },
    },
  },
  plugins: [],
} satisfies Config
