export function CoffeeCupIllustration({ className = 'w-28 h-28' }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 120 120"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={className}
      aria-hidden="true"
    >
      <ellipse cx="56" cy="96" rx="38" ry="8" fill="#E2D4BC" />
      <path
        d="M28 50C28 46.6863 30.6863 44 34 44H78C81.3137 44 84 46.6863 84 50V66C84 81.464 71.464 94 56 94C40.536 94 28 81.464 28 66V50Z"
        fill="#FFFDF9"
        stroke="#183C43"
        strokeWidth="2.5"
      />
      <path
        d="M84 53H91C96.5228 53 101 57.4772 101 63C101 68.5228 96.5228 73 91 73H83"
        stroke="#183C43"
        strokeWidth="2.5"
        strokeLinecap="round"
      />
      <ellipse cx="56" cy="48" rx="23" ry="5" fill="#A47551" />
      <path
        d="M44 34C42 29 46 25 44 20"
        stroke="#A47551"
        strokeWidth="2.2"
        strokeLinecap="round"
      />
      <path
        d="M56 32C54 26 59 22 57 16"
        stroke="#5E7C68"
        strokeWidth="2.2"
        strokeLinecap="round"
      />
      <path
        d="M68 35C66 30 70 26 68 21"
        stroke="#A47551"
        strokeWidth="2.2"
        strokeLinecap="round"
      />
    </svg>
  )
}

export function CafeTableIllustration({ className = 'w-full max-w-md h-auto' }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 380 260"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={className}
      aria-hidden="true"
    >
      {/* Warm organic backdrop */}
      <circle cx="190" cy="130" r="110" fill="#EFE6D5" />
      <circle cx="290" cy="70" r="32" fill="#E7EFE9" />
      <circle cx="88" cy="182" r="24" fill="#A47551" fillOpacity="0.14" />

      {/* Botanical sprig */}
      <path d="M72 150C74 118 90 95 110 82" stroke="#5E7C68" strokeWidth="2.5" strokeLinecap="round" />
      <ellipse cx="86" cy="116" rx="10" ry="5" transform="rotate(-35 86 116)" fill="#8BA893" />
      <ellipse cx="101" cy="96" rx="9" ry="4.5" transform="rotate(-20 101 96)" fill="#5E7C68" />

      {/* Table top */}
      <ellipse cx="190" cy="180" rx="115" ry="26" fill="#FFFDF9" stroke="#183C43" strokeWidth="2.5" />
      <path d="M190 206V240" stroke="#183C43" strokeWidth="3.5" strokeLinecap="round" />
      <ellipse cx="190" cy="242" rx="44" ry="7" fill="#183C43" fillOpacity="0.16" />

      {/* Two cups facing each other */}
      <rect x="122" y="144" width="32" height="28" rx="8" fill="#FFFDF9" stroke="#183C43" strokeWidth="2.2" />
      <path d="M154 152H159C162.314 152 165 154.686 165 158C165 161.314 162.314 164 159 164H154" stroke="#183C43" strokeWidth="2.2" />
      <ellipse cx="138" cy="147" rx="12" ry="3" fill="#A47551" />

      <rect x="226" y="144" width="32" height="28" rx="8" fill="#FFFDF9" stroke="#183C43" strokeWidth="2.2" />
      <path d="M226 152H221C217.686 152 215 154.686 215 158C215 161.314 217.686 164 221 164H226" stroke="#183C43" strokeWidth="2.2" />
      <ellipse cx="242" cy="147" rx="12" ry="3" fill="#A47551" />

      {/* Conversation prompt card on table */}
      <rect x="171" y="156" width="38" height="24" rx="5" fill="#E7EFE9" stroke="#183C43" strokeWidth="2" />
      <path d="M180 165H200M180 172H194" stroke="#183C43" strokeWidth="2" strokeLinecap="round" />

      {/* Speech bubbles */}
      <rect x="92" y="64" width="84" height="44" rx="14" fill="#FFFDF9" stroke="#183C43" strokeWidth="2.2" />
      <path d="M108 81H158M108 91H142" stroke="#A47551" strokeWidth="2.5" strokeLinecap="round" />

      <rect x="202" y="84" width="90" height="44" rx="14" fill="#183C43" />
      <path d="M218 101H272M218 111H254" stroke="#F8F3E9" strokeWidth="2.5" strokeLinecap="round" />
      <circle cx="280" cy="60" r="6" fill="#037EF3" />
    </svg>
  )
}
