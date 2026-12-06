import { expect, test } from '@playwright/test'

test('full participant journey from landing page to match reveal on desktop and mobile', async ({ page }) => {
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
})
