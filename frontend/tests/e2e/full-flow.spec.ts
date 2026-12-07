import { expect, test } from '@playwright/test'

// The backend the dev frontend talks to; 127.0.0.1 because uvicorn binds IPv4 only
const API = process.env.E2E_API_URL || 'http://127.0.0.1:8000'

test('full participant journey from landing page to match reveal on desktop and mobile', async ({ page, request }) => {
  // 1. Landing Page
  await page.goto('/')
  await expect(page.getByRole('heading', { name: /Strangers today\. Stories tomorrow\./i })).toBeVisible()
  await expect(page.getByRole('link', { name: /Discover Your Personality/i }).first()).toBeVisible()

  // 2. Navigate to Auth & sign in using local dev test mode
  await page.getByRole('link', { name: /Discover Your Personality/i }).first().click()
  await expect(page).toHaveURL(/\/auth/)

  const uniqueEmail = `e2e.${Date.now()}@example.com`
  await page.getByLabel(/Email address/i).fill(uniqueEmail)
  await page.getByRole('button', { name: /Quick Participant Sign-in/i }).click()

  // 3. Registration
  await expect(page).toHaveURL(/\/register/)
  await page.getByLabel(/Full name/i).fill('Aarav Mehta')
  await page.getByLabel(/Preferred display name/i).fill('Aarav')
  await page.getByLabel(/I confirm that I am at least 18 years old/i).check()
  await page.getByLabel(/I agree to the Event Code of Conduct/i).check()
  await page.getByRole('button', { name: /Complete Registration/i }).click()

  // 4. Mini-IPIP 12 Questions (one at a time, using Back button once to verify answer preservation)
  await expect(page).toHaveURL(/\/assessment/)
  for (let i = 0; i < 12; i++) {
    await page.getByRole('radio', { name: /Moderately accurate/i }).click()
    if (i === 1) {
      await page.getByRole('button', { name: /^Back$/i }).click()
      await expect(page.getByRole('radio', { name: /Moderately accurate/i })).toHaveAttribute('aria-checked', 'true')
      await page.getByRole('button', { name: /^Next$/i }).click()
    }
    if (i < 11) {
      await page.getByRole('button', { name: /^Next$/i }).click()
    } else {
      await page.getByRole('button', { name: /Continue to Preferences/i }).click()
    }
  }

  // 5. Social Preferences
  await page.getByRole('button', { name: /Save & Choose Interests/i }).click()

  // 6. Select exactly 3 Interests
  await expect(page.getByText(/0 \/ 3 selected/i)).toBeVisible()
  await page.getByRole('button', { name: /^Music$/i }).click()
  await page.getByRole('button', { name: /^Travel$/i }).click()
  await page.getByRole('button', { name: /Books and literature/i }).click()
  await expect(page.getByText(/3 \/ 3 selected/i)).toBeVisible()
  await page.getByRole('button', { name: /View My Café Profile/i }).click()

  // 7. Results Page
  await expect(page).toHaveURL(/\/results/)
  await expect(page.getByRole('heading', { name: 'Aarav' })).toBeVisible()
  await expect(page.getByText(/Entertainment-oriented event profile/i)).toBeVisible()

  // 8. Dashboard (pre-publish waiting message)
  await page.getByRole('link', { name: /Go to Dashboard/i }).click()
  await expect(page).toHaveURL(/\/dashboard/)
  await expect(page.getByText(/Your connection is waiting to be discovered\./i)).toBeVisible()

  // 9. Add a friend's email from the dashboard
  await page.getByLabel(/Friends you’re coming with/i).fill('friend.e2e@example.com')
  await page.getByRole('button', { name: /^Save$/ }).click()
  await expect(page.getByText(/Saved\. We’ll seat you at different tables\./i)).toBeVisible()

  // 10. Organiser makes and publishes the dinner tables (through the API, as the admin page does)
  const tokenRes = await request.post(`${API}/api/dev-auth/token`, {
    data: { email: 'organiser@aiesec.example.com', role: 'organiser' },
  })
  const org = { Authorization: `Bearer ${(await tokenRes.json()).access_token}` }
  const [round] = await (await request.get(`${API}/api/admin/rounds`, { headers: org })).json()
  await request.post(`${API}/api/admin/rounds/${round.id}/unpublish`, { headers: org })
  const generated = await request.post(`${API}/api/admin/rounds/${round.id}/generate`, { headers: org, data: {} })
  expect(generated.ok(), await generated.text()).toBeTruthy()
  const published = await request.post(`${API}/api/admin/rounds/${round.id}/publish`, { headers: org })
  expect(published.ok(), await published.text()).toBeTruthy()

  // 11. Tables are published, but this guest hasn't checked in, so their table stays hidden
  await page.getByRole('button', { name: /Check Again/i }).click()
  await expect(page.getByText(/Check in at the welcome desk to see your table\./i)).toBeVisible()

  // 12. Checked in at the desk -> the table can be opened
  const guests: Array<{ id: string; email: string }> = await (
    await request.get(`${API}/api/admin/participants`, { headers: org })
  ).json()
  const me = guests.find((g) => g.email === uniqueEmail)!
  const checkIn = await request.patch(`${API}/api/admin/participants/${me.id}`, { headers: org, data: { checked_in: true } })
  expect(checkIn.ok(), await checkIn.text()).toBeTruthy()
  await page.getByRole('button', { name: /Check Again/i }).click()
  await expect(page.getByText(/Your table is ready\./i)).toBeVisible()
  await page.getByRole('button', { name: /Show My Table/i }).click()
  await expect(page.getByText(/^Tablemate$/).first()).toBeVisible()
  await expect(page.getByText(/Conversation Starters/i)).toBeVisible()

  // 13. Opt in to share contact details
  await page.getByRole('button', { name: /Opt In to Share Contact/i }).click()
  await expect(page.getByRole('button', { name: /Contact Opt-In Active/i })).toBeVisible()

  // 14. Ask the hosts for help
  await page.getByRole('button', { name: /Ask for Help or a Different Table/i }).click()
  await page.getByRole('button', { name: /Send Privately/i }).click()
  await expect(page.getByText(/Only AIESEC hosts can see your request\./i)).toBeVisible()

  // 15. Leave feedback, and the organiser sees it
  const feedbackBefore = (await (await request.get(`${API}/api/admin/feedback`, { headers: org })).json()).count
  await page.goto('/feedback')
  await page.getByRole('button', { name: /Submit Feedback/i }).click()
  await expect(page.getByRole('heading', { name: /Thank You for Sharing!/i })).toBeVisible()
  const feedbackAfter = (await (await request.get(`${API}/api/admin/feedback`, { headers: org })).json()).count
  expect(feedbackAfter).toBe(feedbackBefore + 1)

  // 16. Delete my data from the dashboard; the organiser no longer sees this guest
  await page.goto('/dashboard')
  await page.getByRole('button', { name: /Delete My Data/i }).click()
  await page.getByRole('button', { name: /Confirm Delete/i }).click()
  await expect(page).toHaveURL(/\/$/)
  const after: Array<{ email: string }> = await (await request.get(`${API}/api/admin/participants`, { headers: org })).json()
  expect(after.some((g) => g.email === uniqueEmail)).toBe(false)
})
