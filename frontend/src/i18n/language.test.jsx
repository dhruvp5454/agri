/**
 * The interface language switch - including the bug that started this: a farmer who
 * landed on the sign-in screens in Hindi could not read their way back to English,
 * because the only language menu in the app sat inside the signed-in shell.
 *
 * These tests speak to the label text through the glossary itself rather than typed
 * strings, so a reviewed wording change updates the expectation instead of silently
 * breaking a hand-copied Devanagari literal.
 */
import { describe, expect, it } from 'vitest'
import { fireEvent, screen, waitFor } from '@testing-library/react'
import { account, renderSettled, renderWithProviders, storedLanguage } from '../test/render'
import { GLOSSARY, LANGUAGE_ORDER } from './glossary'
import LanguageMenu from './LanguageMenu'
import Login from '../pages/Login'
import Register from '../pages/Register'
import ForgotPassword from '../pages/ForgotPassword'
import ResetPassword from '../pages/ResetPassword'
import { Card } from '../components/ui'

const COLUMN = { hi: 0, gu: 1, mr: 2 }
const inLanguage = (phrase, code) => (code === 'en' ? phrase : GLOSSARY[phrase][COLUMN[code]])
const menuIn = (container) => container.querySelector('select.language-select')
const labelFor = (id) => document.getElementById(id).labels[0]

describe('the language menu before an account exists', () => {
  it.each([
    ['sign in', Login],
    ['register', Register],
    ['forgot password', ForgotPassword],
    ['reset password', ResetPassword],
  ])('is on the %s screen', (_name, Screen) => {
    const { container } = renderWithProviders(<Screen />)
    expect(menuIn(container)).toBeTruthy()
  })

  it('lets a farmer who landed in Hindi switch the form back to English', () => {
    storedLanguage('hi')
    const { container } = renderWithProviders(<Register />)

    expect(labelFor('username').textContent).toContain(inLanguage('Username', 'hi'))
    expect(labelFor('password').textContent).toContain(inLanguage('Password', 'hi'))

    fireEvent.change(menuIn(container), { target: { value: 'en' } })

    expect(labelFor('username').textContent).toContain(inLanguage('Username', 'en'))
    expect(screen.getByRole('button', { name: inLanguage('Create account', 'en') })).toBeTruthy()
    expect(window.localStorage.getItem('agrisathi.ui-language')).toBe('en')
  })

  it('names itself in the language the farmer is reading', () => {
    storedLanguage('hi')
    renderWithProviders(<LanguageMenu />)

    expect(screen.getByText(inLanguage('Interface language', 'hi'))).toBeTruthy()
  })

  it('says plainly that a signed-out choice is only kept in this browser', async () => {
    const { container } = renderWithProviders(<LanguageMenu />)

    fireEvent.change(menuIn(container), { target: { value: 'mr' } })
    await waitFor(() => expect(screen.getByText('this browser')).toBeTruthy())
    expect(window.localStorage.getItem('agrisathi.ui-language')).toBe('mr')
  })
})

describe('where the language comes from', () => {
  it('opens on the language stored on the account when this browser has no choice yet', async () => {
    const { container } = await renderSettled(<LanguageMenu />, { user: account({ language: 'gu' }) })

    // The session arrives after the first paint, so the stored preference is applied a
    // moment later rather than on the very first render.
    await waitFor(() => expect(menuIn(container).value).toBe('gu'))
    expect(document.documentElement.lang).toBe('gu')
  })

  it('follows an explicit browser choice over an older account default', async () => {
    storedLanguage('mr')
    const { container } = await renderSettled(<LanguageMenu />, { user: account({ language: 'hi' }) })

    expect(menuIn(container).value).toBe('mr')
  })

  it('covers the four languages the app claims to support', () => {
    for (const code of LANGUAGE_ORDER.filter((c) => c !== 'en')) {
      storedLanguage(code)
      // Each round is unmounted first: `labelFor` looks the field up in the live
      // document, and a leftover screen from the previous language would answer for it.
      const { container, unmount } = renderWithProviders(<Login />)
      expect(menuIn(container).value).toBe(code)
      expect(document.documentElement.lang).toBe(code)
      expect(labelFor('username').textContent).toContain(inLanguage('Username', code))
      unmount()
    }
  })

  it('leaves a sentence nobody reviewed in English instead of guessing at it', () => {
    storedLanguage('hi')
    renderWithProviders(<Card title="Ravi Keshav, Bhesan cotton lot 12" />)

    expect(screen.getByText('Ravi Keshav, Bhesan cotton lot 12')).toBeTruthy()
  })
})
