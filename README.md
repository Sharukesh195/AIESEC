# Beyond the Bio — An AIESEC Experience

Welcome to **Beyond the Bio**! This guide explains what the project is, the theory and math behind how it matches people, and how to set it up on your computer step by step—even if this is your first full-stack project.

> **Branch `fixed-tables-36`:** this branch adapts the app to a **36-guest dinner with fixed tables of 4** (no rotating rounds). See [Fixed dinner seating](#fixed-dinner-seating-branch-fixed-tables-36) below.

---

## 1. What Is This Project?

**Beyond the Bio** is a web application built for an AIESEC café-based social networking event for about **60 adults (18+)**.

Instead of asking guests to awkwardly mingle or write short dating-style bios, participants:
1. **Register** online and choose their preferred conversation languages and privacy consents.
2. **Answer a short personality reflection** (optional—guests can opt out!), **social preferences** (conversation pace, depth, goals), and **pick 3 interests** (such as Music, Travel, or Books).
3. **Receive a café profile card** showing their conversation strengths and one of 8 playful event archetypes (like *The Deep Thinker* or *The Social Butterfly*).
4. **Get matched at the café** into one-on-one tables (or small circles in Round 3) by an optimisation algorithm that respects everyone's boundaries, languages, and privacy.

> **Important:** This is strictly a **friendship, networking, personal development, and cultural exchange** event—not a dating app. Event archetypes are playful conversation starters, never psychological diagnoses.

---

## 2. How It Works (The Theory Explained Simply)

### A. The Personality Questionnaire (Mini-IPIP)
If a participant consents to personality profiling, they answer **12 short statements** on a 1–5 scale (`1 = Very inaccurate` to `5 = Very accurate`).

These 12 items come from the public-domain **Mini-IPIP** (Donnellan et al., 2006) and measure **3 traits** (4 questions each)—not all 5 Big Five traits:
- **Extraversion (E):** Social energy and comfort initiating conversations.
- **Agreeableness (A):** Warmth, empathy, and interest in others.
- **Intellect / Imagination (O):** Curiosity for abstract ideas and creativity.

#### Why "Reverse Scoring"?
Some questions are worded positively (e.g., *"Am the life of the party"*) and some negatively (e.g., *"Don't talk a lot"*).
For negatively worded items (`Q4, Q5, Q6, Q9, Q10, Q11, Q12`), the backend flips the score using:
```text
Reverse score = 6 - original answer
```
So a `5` (very accurate for *"Don't talk a lot"*) becomes `6 - 5 = 1` on Extraversion.

Each trait score (from `1` to `5`) is then converted to a `0%–100%` scale for charts:
```text
Normalised score = ((trait score - 1) / 4) × 100
```

#### The 8 Event Archetypes
Using deterministic `if/else` rules (no AI or randomness), the backend assigns one of 8 archetypes:
*The Social Butterfly, The Deep Thinker, The Explorer, The Empath, The Observer, The Connector, The Adventurer,* or *The Chameleon*. Participants can hide or change their displayed archetype anytime.

---

### B. How Compatibility Is Calculated (`0` to `100`)
For every eligible pair of guests, the backend computes four scores between `0` and `1`:

1. **Shared Interests (default weight: 35%)**
   ```text
   Interest score = (Number of shared interests) / 3
   ```
2. **Conversation Preferences (default weight: 30%)**
   Compares preferred depth (*lighthearted / deep / mix*), pace (*slow / fast / either*), initiation style (*initiator / prefers other / depends*), and openness to different social energy (symmetrically averaged using Extraversion scores when available).
3. **Personality Similarity (default weight: 20%)**
   ```text
   Similarity = 1 - ((|E1 - E2| + |A1 - A2| + |O1 - O2|) / 12)
   ```
4. **Meeting Goals (default weight: 15%)**
   `1.0` if both guests share the same primary goal (e.g., *New friendships*), `0.0` otherwise.

**What if someone opts out of the personality quiz?**
They still participate normally! The system drops the 20% Personality component and proportionally rescales the remaining 80% (Interests, Conversation, Goals) so the total still adds up to `100%`.

---

### C. How the Matching Algorithm Chooses Pairs (Graph Theory!)
With 60 participants, there are `(60 × 59) / 2 = 1,770` possible pairs.

1. **Hard Rules (Never Broken):** The system **never** connects two people if:
   - Either person has withdrawn, or (for pair rounds) has not checked in at the café. Fixed dinner tables can be made before check-in; see below.
   - They do not share at least one conversation language.
   - There is a do-not-pair exclusion between them, or they registered as companions.
   - They already met in an earlier round (when repeat matching is off).
2. **Building a Graph:** Every checked-in guest is a **node** (dot), and every allowed pair is an **edge** (line) whose weight is their compatibility score (`0–100`).
3. **Maximum-Weight Matching (`NetworkX`):** Using `networkx.max_weight_matching(G, maxcardinality=True, weight="weight")`, the algorithm first guarantees the **maximum number of pairs** (30 pairs for 60 compatible guests) and then maximises the **total compatibility score**, with deterministic tie-breaking so identical inputs always give the same result.

#### The 3 Event Rounds
- **Round 1 — The Comfort Match:** Matches people with shared interests and comfortable conversation styles.
- **Round 2 — The Unexpected Match:** Excludes Round 1 pairs and rewards personality *differences*—but **only** if both guests said they are open to meeting someone different.
- **Round 3 — The Connection Circle:** Groups checked-in guests into café tables of **4 to 6 people** while still checking every pairwise rule inside each group.

---

## 3. Tech Stack & Folder Map

- **Frontend (`frontend/`):** React, Vite, TypeScript, Tailwind CSS, Framer Motion, Lucide Icons, Recharts
- **Backend (`backend/`):** Python FastAPI, Pydantic, NetworkX, Pandas, PyJWT, SlowAPI
- **Database & Auth (`supabase/`):** Supabase PostgreSQL (with Row Level Security) & Supabase Auth

```text
AIESEC/
├── README.md                  # You are here
├── supabase/
│   ├── migrations/            # SQL scripts to create database tables & security rules
│   └── seed_synthetic_60.py   # Script to generate 60 fake test participants
├── backend/
│   ├── app/                   # FastAPI server, scoring, matching & CSV exports
│   ├── tests/                 # Automated backend tests (pytest)
│   ├── .env.example           # Template for backend secret keys
│   └── requirements-dev.txt   # Python packages needed
└── frontend/
    ├── src/                   # React pages & components
    ├── tests/e2e/             # Browser end-to-end tests (Playwright)
    └── .env.example           # Template for frontend settings
```

---

## 4. Step-by-Step Setup Guide (For Beginners)

### Step 0: Install Required Tools
Make sure these two tools are installed on your computer:
1. **Python 3.11+** — Download from [python.org](https://www.python.org/downloads/) (on Windows, check **"Add Python to PATH"** during installation).
2. **Node.js 20+** — Download the LTS version from [nodejs.org](https://nodejs.org/).

Verify both work by opening a terminal (PowerShell on Windows or Terminal on Mac) in the `AIESEC` folder:
```bash
python --version
node --version
```

---

### Option A: Quick Local Setup (No Cloud Account Needed!)
Use this option if you want to run and test the entire app on your own laptop right away using a local SQLite database file.

#### Step 1: Install Backend Packages
```bash
cd backend
pip install -r requirements-dev.txt
```

#### Step 2: Create Backend `.env` File
Copy `.env.example` to `.env` inside `backend/`:
```bash
# Windows PowerShell:
Copy-Item .env.example .env

# Mac / Linux:
cp .env.example .env
```
Open `backend/.env` in any text editor and set these values:
```env
APP_ENV=development
DATABASE_BACKEND=sqlite
SQLITE_PATH=./local_dev.sqlite3
SUPABASE_JWT_SECRET=local-dev-secret-key-please-change-me-12345
ALLOWED_ORIGINS=http://localhost:5173
RAW_RESPONSE_RETENTION_DAYS=30
```

#### Step 3: Seed 60 Fictional Demo Participants (Optional)
From the main `AIESEC/` folder, run:
```bash
python supabase/seed_synthetic_60.py --sqlite backend/local_dev.sqlite3
```
This creates 60 realistic fictional guests so you can immediately test the Admin Dashboard and matching engine!

#### Step 4: Start the Backend Server
Inside `backend/`:
```bash
python -m uvicorn app.main:app --reload --port 8000
```
Open http://localhost:8000/api/health in your browser—you should see `{"status":"ok", ...}`. Keep this terminal window open!

#### Step 5: Install & Start the Frontend
Open a **second** terminal window in `AIESEC/frontend`:
```bash
npm install
```
Copy `.env.example` to `.env`:
```bash
# Windows PowerShell:
Copy-Item .env.example .env

# Mac / Linux:
cp .env.example .env
```
Open `frontend/.env` and set:
```env
VITE_API_BASE_URL=http://localhost:8000
VITE_DEV_LOCAL_AUTH=true
```
Start the website:
```bash
npm run dev
```
Open **http://localhost:5173** in your browser! On the Sign-In page (`/auth`), you will see **Quick Participant Sign-in** and **Organiser Sign-in** buttons for local testing.

---

### Option B: Full Production Setup (Supabase + Render + Vercel)

#### 1. Set Up Supabase (Database & Login)
1. Create a free account and project at [supabase.com](https://supabase.com).
2. In your Supabase project, open **SQL Editor** and run these three files from `supabase/migrations/` **in order**:
   1. `001_initial_schema.sql`
   2. `002_rls_policies.sql`
   3. `003_seed_reference_data.sql`
3. Go to **Project Settings → API** and copy:
   - **Project URL** (`SUPABASE_URL`)
   - **anon public key** (`VITE_SUPABASE_ANON_KEY` — safe for frontend)
   - **service_role secret key** (`SUPABASE_SERVICE_ROLE_KEY` — **backend only, never share!**)
   - **JWT Secret** (`SUPABASE_JWT_SECRET`)
4. Go to **Authentication → URL Configuration** and add your frontend URLs (e.g. `http://localhost:5173/register` and `https://your-app.vercel.app/register`).

#### 2. Promote an Organiser (Admin) Account
Users cannot make themselves admins from the website. After your event lead signs up once on the website, run this in the **Supabase SQL Editor**:
```sql
INSERT INTO public.user_roles (user_id, role)
VALUES (
  (SELECT id FROM auth.users WHERE email = 'organiser@yourdomain.org' LIMIT 1),
  'organiser'
)
ON CONFLICT (user_id) DO UPDATE SET role = 'organiser';
```

#### 3. Deploy Backend to Render
1. Push your code to GitHub (never commit `.env` files—`.gitignore` already excludes them).
2. On [render.com](https://render.com), create a **New Web Service** connected to your repo using `backend/render.yaml` (Root Directory: `backend`).
3. Add environment variables in Render:
   - `APP_ENV=production`
   - `DATABASE_BACKEND=supabase`
   - `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_JWT_SECRET`
   - `ALLOWED_ORIGINS=https://your-app.vercel.app`

#### 4. Deploy Frontend to Vercel
1. On [vercel.com](https://vercel.com), import the same repo and set **Root Directory** to `frontend`.
2. Add environment variables in Vercel:
   - `VITE_API_BASE_URL=https://your-render-backend.onrender.com`
   - `VITE_SUPABASE_URL`
   - `VITE_SUPABASE_ANON_KEY`
   - `VITE_DEV_LOCAL_AUTH=false`
3. Deploy! (`frontend/vercel.json` is already configured for React routing.)

---

## 5. Running Automated Tests

### Backend Tests (`pytest`)
From the `AIESEC/` root folder:
```bash
python -m pytest backend/tests -v
```
This runs 19 automated tests checking Mini-IPIP reverse scoring, compatibility math, 60-participant 30-pair matching, odd attendance, exclusions, repeat-match prevention, security/RBAC, CSV injection protection, and 30-day data purging.

### Frontend Type-Check & Browser E2E Tests
From `AIESEC/frontend/`:
```bash
npx tsc -b
npx playwright install chromium
npx playwright test
```

---

## 6. Event-Day Checklist for Organisers

1. **Before guests arrive:** Log in as organiser, open `/admin`, and verify your venue, date, and capacity.
2. **At the welcome desk:** Ask guests for their `AIE###` code and click **Check In** in **Participants & Exclusions**. Add any private do-not-pair exclusions if needed.
3. **Each round:** Go to **Matching Control**, check that weights total `100%`, click **Preview Matches**, then **Generate Matches**, **Lock Matches**, and **Publish to Participants**.
4. **Odd numbers:** If an odd guest is unmatched, use **Approve Group of 3** to place them into an eligible table.
5. **After the event:** Review attendee feedback in **Feedback & Audit**, and after 30 days click **Purge Expired Raw Responses** to clear raw personality item answers.


---

## Fixed dinner seating (branch `fixed-tables-36`)

The event is a 36-guest dinner, so guests stay at one table of 4 for the whole evening.

**What changed**
- **One round, "Dinner Tables"** (table capacity 4) replaces the three pair/circle rounds. Run migration `supabase/migrations/004_fixed_dinner_tables.sql` on Supabase. It also stops guests writing their own participant row directly with the public key (all writes go through the backend), so nobody can mark themselves checked in.
- **New engine `backend/app/services/seating.py`:** splits guests into tables of 4 (37 guests → one table of 5; 34 → two tables of 3; never a table of 1 or 2), deals talkative guests across tables first, then swaps guests between tables until no swap improves the total score. Every table gets at least one talkative guest when there are enough, and no table is all talkative.
- **Talkative** = Mini-IPIP extraversion ≥ 3.5 of 5 (62.5%). Guests who skipped the personality quiz count as talkative if they chose "I usually start conversations".
- **Companions apart:** registration asks "Coming with friends? Their emails". Those guests are never seated together (on top of organiser do-not-pair rules). Guests can change the list later (`PATCH /api/participants/me` with `companion_emails`), and generating tables warns the organiser about any listed email that no registered guest uses, since that friend can't be kept apart.
- **Other table sizes:** any capacity from 3 to 8 is spread evenly and never leaves a table of 1 or 2 (7 guests at capacity 5 → 4 + 3). Only circle rounds and rounds of 4+ per table use this engine; smaller rounds stay pair rounds.
- **Seat before arrival:** seating no longer needs check-in, so cards can be printed in advance. Guests still see their table and tablemates in the app only after they check in at the desk, so someone who registers and never comes sees nobody's name. Set `SEATING_REQUIRES_CHECK_IN=true` to bring back the old behaviour.
- **Hard rules are enforced, not just scored:** a guest who can't be seated without breaking one is left unseated and named in a warning, so an organiser can seat them by hand. Lock and publish refuse any table that breaks a rule, for example a do-not-pair added after the tables were made.
- **"Topic I could talk about for hours"** now adds a small bonus (up to 10 points) when two guests' answers share words.

**Matching quality on 36 synthetic guests (10 runs):** the worst table's score rose from 38–55 to 49–59. Tables without a talkative guest dropped from up to 4 per run to 0, except the run with only 7 talkative guests for 9 tables, where 2 tables have none (the fewest possible; each of the 7 gets their own table). It runs in under a second.
