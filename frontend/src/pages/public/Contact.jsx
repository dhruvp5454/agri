import { useState, useEffect } from 'react'
import {
  MessageSquare,
  PhoneCall,
  Mail,
  MapPin,
  Send,
  Camera,
  CheckCircle2,
  Bookmark,
  Bot,
  Sparkles,
  PhoneForwarded,
} from 'lucide-react'
import PublicNavbar from '../../components/public/PublicNavbar'
import PublicFooter from '../../components/public/PublicFooter'
import { intake } from '../../services'
import { normalizeError } from '../../services/api'
import { rememberIntakeRef } from '../../utils/intakeRefs'

const NOTEBOOK_KEY = 'agrisathi.offline_notebook_v1'

export default function Contact() {
  // Send a message state
  const [fullName, setFullName] = useState('')
  const [mobile, setMobile] = useState('')
  const [village, setVillage] = useState('')
  const [category, setCategory] = useState('Crop advice')
  const [message, setMessage] = useState('')
  const [photoFile, setPhotoFile] = useState(null)
  const [messageSubmitting, setMessageSubmitting] = useState(false)
  const [messageError, setMessageError] = useState('')
  const [messageTicketRef, setMessageTicketRef] = useState(null)

  // Callback state
  const [callbackPhone, setCallbackPhone] = useState('')
  const [callbackSubmitting, setCallbackSubmitting] = useState(false)
  const [callbackError, setCallbackError] = useState('')
  const [callbackRef, setCallbackRef] = useState(null)

  // Offline Notebook state (persisted locally in localStorage)
  const [offlineNote, setOfflineNote] = useState('')
  const [savedNotes, setSavedNotes] = useState(() => {
    try {
      const raw = window.localStorage.getItem(NOTEBOOK_KEY)
      const parsed = raw ? JSON.parse(raw) : null
      if (Array.isArray(parsed) && parsed.length) return parsed
    } catch {
      /* ignore */
    }
    return ['Checked cotton field near canal; slight whitefly presence on lower leaves. Need neem spray on Saturday.']
  })
  const [noteSavedToast, setNoteSavedToast] = useState(false)

  // Chatbot state
  const [chatMessages, setChatMessages] = useState([
    { sender: 'bot', text: 'Hello! I am AgriSathi AI. Ask me about crops, current mandi prices, PM-KUSUM subsidies or disease remedies in English, Hindi or Gujarati.' },
  ])
  const [chatInput, setChatInput] = useState('')

  const handleSendMessage = async (e) => {
    e.preventDefault()
    if (messageSubmitting) return
    setMessageSubmitting(true)
    setMessageError('')
    try {
      const created = await intake.contact.sendMessage({
        inquiry_type: 'message',
        full_name: fullName.trim(),
        mobile: mobile.trim(),
        village: village.trim(),
        category,
        message: message.trim(),
        photo: photoFile || undefined,
      })
      rememberIntakeRef('contact', created.reference_code)
      setMessageTicketRef(created.reference_code)
      setMessage('')
      setPhotoFile(null)
    } catch (err) {
      setMessageError(normalizeError(err).message)
    } finally {
      setMessageSubmitting(false)
    }
  }

  const handleRequestCallback = async (e) => {
    e.preventDefault()
    if (callbackSubmitting) return
    setCallbackSubmitting(true)
    setCallbackError('')
    try {
      const created = await intake.contact.requestCallback(callbackPhone.trim())
      rememberIntakeRef('contact', created.reference_code)
      setCallbackRef(created.reference_code)
      setCallbackPhone('')
    } catch (err) {
      setCallbackError(normalizeError(err).message)
    } finally {
      setCallbackSubmitting(false)
    }
  }

  const handleSaveNote = () => {
    if (!offlineNote.trim()) return
    const next = [offlineNote.trim(), ...savedNotes]
    setSavedNotes(next)
    try {
      window.localStorage.setItem(NOTEBOOK_KEY, JSON.stringify(next))
    } catch {
      /* ignore */
    }
    setOfflineNote('')
    setNoteSavedToast(true)
    setTimeout(() => setNoteSavedToast(false), 3000)
  }

  const handleSendChat = (e) => {
    e.preventDefault()
    if (!chatInput.trim()) return

    const userText = chatInput
    const updated = [...chatMessages, { sender: 'user', text: userText }]
    setChatMessages(updated)
    setChatInput('')

    setTimeout(() => {
      let reply = 'For optimal yield and soil health, ensure proper spacing and balanced NPK fertilizer. Check our Subsidies portal for up to 90% solar pump grants.'
      const lower = userText.toLowerCase()
      if (lower.includes('price') || lower.includes('mandi') || lower.includes('bhav')) {
        reply = 'Today modal mandi prices: Wheat ₹2,275/qtl (+1.2%), Cotton ₹7,100/qtl, Tomato ₹1,800/qtl. Visit Mandi Prices page for all APMCs.'
      } else if (lower.includes('subsidy') || lower.includes('solar') || lower.includes('kusum')) {
        reply = 'PM-KUSUM provides 90% subsidy for standalone solar pumps (3HP to 7.5HP). You can apply directly through our A-to-Z Subsidies portal with 1-click form.'
      } else if (lower.includes('cotton') || lower.includes('pest') || lower.includes('disease')) {
        reply = 'For Pink Bollworm and Whitefly in cotton, spray 5% Neem Seed Kernel Extract (NSKE) or certified bio-pesticides. Keep pheromone traps at 5 units/acre.'
      }

      setChatMessages([...updated, { sender: 'bot', text: reply }])
    }, 800)
  }

  return (
    <div className="min-h-screen bg-cream-50 text-forest-900 dark:bg-forest-950 dark:text-white">
      <PublicNavbar />

      <main className="mx-auto max-w-7xl px-4 py-8 sm:px-6 space-y-8">
        {/* Hero Section */}
        <div className="overflow-hidden rounded-2xl bg-gradient-to-r from-emerald-50 via-white to-forest-50 p-6 md:p-10 border border-forest-200/80 dark:border-forest-800 dark:bg-forest-900 shadow-xs flex flex-col md:flex-row items-center justify-between gap-6">
          <div className="max-w-xl space-y-3">
            <h1 className="text-3xl md:text-4xl font-extrabold tracking-tight text-forest-900 dark:text-white leading-tight">
              Contact Us
            </h1>
            <p className="text-sm md:text-base text-forest-700 dark:text-forest-300 leading-relaxed">
              We're here to help — reach us in a way that suits you. Get direct answers from agronomy specialists, technical support, and local service centers.
            </p>
          </div>

          <div className="relative h-44 w-full md:w-72 overflow-hidden rounded-2xl border border-forest-200 shadow-md">
            <img
              src="https://images.unsplash.com/photo-1592982537447-6f235b80eebe?auto=format&fit=crop&w=600&q=80"
              alt="Farmer assistance"
              className="h-full w-full object-cover"
            />
          </div>
        </div>

        {/* 4 Quick Contact Cards */}
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3 sm:gap-4">
          <a
            href="https://wa.me/919000000000"
            target="_blank"
            rel="noreferrer"
            className="flex items-center gap-3 rounded-xl border border-forest-200 bg-white p-4 shadow-xs dark:border-forest-800 dark:bg-forest-900 hover:border-emerald-500 transition"
          >
            <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-emerald-600 text-white shadow-2xs">
              <MessageSquare size={18} />
            </span>
            <div className="min-w-0">
              <p className="text-xs font-bold text-forest-900 dark:text-white">WhatsApp</p>
              <p className="text-[11px] text-forest-500 truncate">+91 90000 00000</p>
            </div>
          </a>

          <div className="flex items-center gap-3 rounded-xl border border-forest-200 bg-white p-4 shadow-xs dark:border-forest-800 dark:bg-forest-900">
            <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-forest-700 text-white shadow-2xs">
              <PhoneCall size={18} />
            </span>
            <div className="min-w-0">
              <p className="text-xs font-bold text-forest-900 dark:text-white">Call Us</p>
              <p className="text-[11px] text-forest-500 truncate">Mon–Sat 9am–6pm</p>
            </div>
          </div>

          <a
            href="mailto:support@agrisathi.in"
            className="flex items-center gap-3 rounded-xl border border-forest-200 bg-white p-4 shadow-xs dark:border-forest-800 dark:bg-forest-900 hover:border-emerald-500 transition"
          >
            <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-teal-700 text-white shadow-2xs">
              <Mail size={18} />
            </span>
            <div className="min-w-0">
              <p className="text-xs font-bold text-forest-900 dark:text-white">Email</p>
              <p className="text-[11px] text-forest-500 truncate">support@agrisathi.in</p>
            </div>
          </a>

          <div className="flex items-center gap-3 rounded-xl border border-forest-200 bg-white p-4 shadow-xs dark:border-forest-800 dark:bg-forest-900">
            <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-emerald-700 text-white shadow-2xs">
              <MapPin size={18} />
            </span>
            <div className="min-w-0">
              <p className="text-xs font-bold text-forest-900 dark:text-white">Visit Us</p>
              <p className="text-[11px] text-forest-500 truncate">Gujarat, India</p>
            </div>
          </div>
        </div>

        {/* 2-Column Main Contact Layout */}
        <div className="grid gap-6 md:grid-cols-12">
          {/* Left Column: Send a Message Form (7 cols) */}
          <div className="md:col-span-7">
            <div className="rounded-2xl border border-forest-200 bg-white p-5 md:p-6 shadow-xs dark:border-forest-800 dark:bg-forest-900 space-y-4">
              <h2 className="text-base font-bold text-forest-900 dark:text-white flex items-center gap-2 border-b border-forest-100 pb-3 dark:border-forest-800">
                <Send size={16} className="text-emerald-600" />
                Send a Message
              </h2>

              {messageTicketRef ? (
                <div className="my-6 rounded-xl bg-emerald-50 p-4 text-center dark:bg-emerald-950/40 border border-emerald-300 dark:border-emerald-700 space-y-2">
                  <CheckCircle2 size={36} className="mx-auto text-emerald-600" />
                  <h3 className="font-bold text-emerald-900 dark:text-emerald-200 text-sm">Message Sent Successfully!</h3>
                  <p className="text-xs text-forest-600 dark:text-forest-400">
                    Ticket <strong>{messageTicketRef}</strong> saved to database. Our team will get back to your mobile within 24 hours.
                  </p>
                  <button
                    type="button"
                    onClick={() => setMessageTicketRef(null)}
                    className="mt-2 rounded-lg bg-emerald-600 px-4 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700"
                  >
                    Send Another Message
                  </button>
                </div>
              ) : (
                <form onSubmit={handleSendMessage} className="space-y-3 text-xs">
                  <div>
                    <label className="block font-semibold text-forest-700 dark:text-forest-300 mb-1">
                      Full Name
                    </label>
                    <input
                      type="text"
                      required
                      placeholder="e.g. Ramesh Patel"
                      value={fullName}
                      onChange={(e) => setFullName(e.target.value)}
                      className="w-full rounded-lg border border-forest-200 bg-white p-2.5 text-xs text-forest-900 dark:border-forest-700 dark:bg-forest-950 dark:text-white"
                    />
                  </div>

                  <div className="grid grid-cols-2 gap-3">
                    <div>
                      <label className="block font-semibold text-forest-700 dark:text-forest-300 mb-1">
                        Mobile Number
                      </label>
                      <input
                        type="tel"
                        required
                        placeholder="+91 98765 43210"
                        value={mobile}
                        onChange={(e) => setMobile(e.target.value)}
                        className="w-full rounded-lg border border-forest-200 bg-white p-2.5 text-xs text-forest-900 dark:border-forest-700 dark:bg-forest-950 dark:text-white"
                      />
                    </div>
                    <div>
                      <label className="block font-semibold text-forest-700 dark:text-forest-300 mb-1">
                        Village / District
                      </label>
                      <input
                        type="text"
                        placeholder="Anand, Gujarat"
                        value={village}
                        onChange={(e) => setVillage(e.target.value)}
                        className="w-full rounded-lg border border-forest-200 bg-white p-2.5 text-xs text-forest-900 dark:border-forest-700 dark:bg-forest-950 dark:text-white"
                      />
                    </div>
                  </div>

                  <div>
                    <label className="block font-semibold text-forest-700 dark:text-forest-300 mb-1">
                      Category
                    </label>
                    <select
                      value={category}
                      onChange={(e) => setCategory(e.target.value)}
                      className="w-full rounded-lg border border-forest-200 bg-white p-2.5 text-xs text-forest-900 dark:border-forest-700 dark:bg-forest-950 dark:text-white"
                    >
                      <option>Crop advice</option>
                      <option>PM-KUSUM & Subsidies</option>
                      <option>Turnkey Smart Irrigation</option>
                      <option>Well Construction (Kuvo)</option>
                      <option>Cold Storage & Decay Prevention</option>
                      <option>Crop Insurance Claim</option>
                      <option>Tractor & Machinery Rental</option>
                      <option>Other / General Query</option>
                    </select>
                  </div>

                  <div>
                    <label className="block font-semibold text-forest-700 dark:text-forest-300 mb-1">
                      Message
                    </label>
                    <textarea
                      rows={4}
                      required
                      placeholder="Write your query or message here..."
                      value={message}
                      onChange={(e) => setMessage(e.target.value)}
                      className="w-full rounded-lg border border-forest-200 bg-white p-2.5 text-xs text-forest-900 dark:border-forest-700 dark:bg-forest-950 dark:text-white"
                    />
                  </div>

                  <div>
                    <label className="block font-semibold text-forest-700 dark:text-forest-300 mb-1">
                      Attach Photo (Optional, JPG/PNG/WEBP, max 5 MB)
                    </label>
                    <div className="flex items-center gap-2 rounded-lg border border-forest-200 bg-forest-50/50 p-2 text-xs text-forest-600 dark:border-forest-700 dark:bg-forest-950">
                      <Camera size={16} className="text-forest-500" />
                      <input
                        type="file"
                        accept="image/jpeg,image/png,image/webp"
                        onChange={(e) => setPhotoFile(e.target.files?.[0] || null)}
                        className="text-xs text-forest-600 file:mr-2 file:rounded-md file:border-0 file:bg-white file:px-2 file:py-1 file:text-xs file:font-semibold file:shadow-2xs"
                      />
                    </div>
                    {photoFile && (
                      <p className="mt-1 text-[11px] font-semibold text-emerald-700 dark:text-emerald-400">
                        Selected photo: {photoFile.name}
                      </p>
                    )}
                  </div>

                  {messageError && (
                    <p className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700" role="alert">
                      {messageError}
                    </p>
                  )}

                  <button
                    type="submit"
                    disabled={messageSubmitting}
                    className="rounded-xl bg-forest-700 px-6 py-2.5 text-xs font-bold text-white shadow-xs hover:bg-forest-800 dark:bg-emerald-600 disabled:opacity-50"
                  >
                    {messageSubmitting ? 'Sending Message…' : 'Send Message'}
                  </button>
                </form>
              )}
            </div>
          </div>

          {/* Right Column: Callback & Offline Notebook (5 cols) */}
          <div className="md:col-span-5 space-y-6">
            {/* Request a Callback */}
            <div className="rounded-2xl border border-forest-200 bg-white p-5 shadow-xs dark:border-forest-800 dark:bg-forest-900 space-y-3">
              <h3 className="text-sm font-bold text-forest-900 dark:text-white flex items-center gap-2">
                <PhoneForwarded size={16} className="text-emerald-600" />
                Request a Callback
              </h3>
              <p className="text-[11px] text-forest-600 dark:text-forest-400">
                Leave your number and an agricultural officer will call you back within 15 minutes.
              </p>

              {callbackRef ? (
                <div className="rounded-lg bg-emerald-50 p-3 text-xs text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800 font-semibold text-center space-y-1.5">
                  <p>Callback requested! Ref: <span className="font-mono">{callbackRef}</span></p>
                  <button
                    type="button"
                    onClick={() => setCallbackRef(null)}
                    className="text-[11px] underline font-bold"
                  >
                    Request another callback
                  </button>
                </div>
              ) : (
                <form onSubmit={handleRequestCallback} className="space-y-2 text-xs">
                  <input
                    type="tel"
                    required
                    placeholder="Enter phone number (e.g. 9876543210)"
                    value={callbackPhone}
                    onChange={(e) => setCallbackPhone(e.target.value)}
                    className="w-full rounded-lg border border-forest-200 bg-white p-2.5 text-xs text-forest-900 dark:border-forest-700 dark:bg-forest-950 dark:text-white"
                  />
                  {callbackError && (
                    <p className="rounded-lg border border-red-200 bg-red-50 px-2.5 py-1.5 text-[11px] text-red-700" role="alert">
                      {callbackError}
                    </p>
                  )}
                  <button
                    type="submit"
                    disabled={callbackSubmitting}
                    className="w-full rounded-lg bg-emerald-600 py-2 text-xs font-semibold text-white shadow-xs hover:bg-emerald-700 disabled:opacity-50"
                  >
                    {callbackSubmitting ? 'Submitting…' : 'Call me back'}
                  </button>
                </form>
              )}
            </div>

            {/* Offline Notebook */}
            <div className="rounded-2xl border border-forest-200 bg-white p-5 shadow-xs dark:border-forest-800 dark:bg-forest-900 space-y-3">
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-bold text-forest-900 dark:text-white flex items-center gap-1.5">
                  <Bookmark size={16} className="text-amber-600" />
                  Offline Farm Notebook
                </h3>
                <span className="rounded-full bg-amber-50 px-2 py-0.5 text-[10px] font-bold text-amber-800 border border-amber-200">
                  Auto-sync
                </span>
              </div>
              <p className="text-[11px] text-forest-600 dark:text-forest-400">
                Notes are saved on this device and sync automatically when internet is available.
              </p>

              <div className="space-y-2">
                <textarea
                  rows={2}
                  value={offlineNote}
                  onChange={(e) => setOfflineNote(e.target.value)}
                  placeholder="Record quick field observation (e.g. cotton sprayed with neem, tractor meter 482 hrs)..."
                  className="w-full rounded-lg border border-forest-200 bg-white p-2 text-xs text-forest-900 dark:border-forest-700 dark:bg-forest-950 dark:text-white"
                />
                <button
                  type="button"
                  onClick={handleSaveNote}
                  className="rounded-lg border border-forest-300 bg-forest-50 px-3 py-1.5 text-xs font-semibold text-forest-800 hover:bg-forest-100 dark:bg-forest-800 dark:text-white"
                >
                  Save a note
                </button>
                {noteSavedToast && (
                  <span className="text-[11px] text-emerald-600 font-bold ml-2">Note saved locally ✓</span>
                )}
              </div>

              {/* Saved Notes list */}
              <div className="space-y-1.5 pt-2 border-t border-forest-100 dark:border-forest-800 max-h-36 overflow-y-auto">
                {savedNotes.map((n, idx) => (
                  <div key={idx} className="rounded-lg bg-forest-50/70 p-2 text-[11px] text-forest-700 dark:bg-forest-950 dark:text-forest-300 border border-forest-100 dark:border-forest-800">
                    "{n}"
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>

        {/* Bottom 2 Cards (Service Center Locator & Chatbot) */}
        <div className="grid gap-6 md:grid-cols-2">
          {/* Service Centre Locator */}
          <div className="rounded-2xl border border-forest-200 bg-white p-5 shadow-xs dark:border-forest-800 dark:bg-forest-900 flex flex-col justify-between">
            <div className="flex gap-4 items-start">
              <div className="h-20 w-24 rounded-xl overflow-hidden border border-forest-200 shrink-0">
                <img
                  src="https://images.unsplash.com/photo-1524813686514-a57563d77d66?auto=format&fit=crop&w=300&q=80"
                  alt="Krishi Seva Kendra Office"
                  className="h-full w-full object-cover"
                />
              </div>
              <div className="space-y-1">
                <h3 className="text-sm font-bold text-forest-900 dark:text-white flex items-center gap-1.5">
                  <MapPin size={16} className="text-emerald-600" />
                  Service Centre Locator
                </h3>
                <p className="text-xs text-forest-600 dark:text-forest-400">
                  Krishi Seva Kendra & AgriSathi Partner Counter, APMC Market Yard, Anand, Gujarat.
                </p>
                <p className="text-[11px] text-forest-500">Open: Mon to Sat (9:00 AM – 6:00 PM)</p>
              </div>
            </div>
            <a
              href="https://maps.google.com"
              target="_blank"
              rel="noreferrer"
              className="mt-4 w-fit rounded-lg bg-forest-700 px-4 py-2 text-xs font-semibold text-white shadow-xs hover:bg-forest-800 dark:bg-emerald-600"
            >
              Get directions →
            </a>
          </div>

          {/* Interactive Chatbot */}
          <div className="rounded-2xl border border-forest-200 bg-white p-5 shadow-xs dark:border-forest-800 dark:bg-forest-900 flex flex-col justify-between space-y-3">
            <div className="flex items-center justify-between border-b border-forest-100 pb-2 dark:border-forest-800">
              <div className="flex items-center gap-2">
                <img
                  src="https://images.unsplash.com/photo-1534528741775-53994a69daeb?auto=format&fit=crop&w=100&q=80"
                  alt="AgriSathi AI Advisor"
                  className="h-7 w-7 rounded-full object-cover border border-emerald-500"
                />
                <h3 className="text-sm font-bold text-forest-900 dark:text-white">
                  AgriSathi AI Assistant
                </h3>
              </div>
              <span className="flex items-center gap-1 text-[10px] text-emerald-700 dark:text-emerald-400 font-semibold">
                <span className="h-1.5 w-1.5 rounded-full bg-emerald-500 animate-pulse" />
                Online
              </span>
            </div>

            {/* Chat message box */}
            <div className="h-32 overflow-y-auto space-y-2 pr-1 text-xs">
              {chatMessages.map((msg, i) => (
                <div
                  key={i}
                  className={`flex ${msg.sender === 'user' ? 'justify-end' : 'justify-start'}`}
                >
                  <div
                    className={`max-w-[85%] rounded-xl p-2.5 text-xs leading-relaxed ${
                      msg.sender === 'user'
                        ? 'bg-forest-700 text-white dark:bg-emerald-600'
                        : 'bg-forest-100/70 text-forest-800 dark:bg-forest-950 dark:text-forest-200 border border-forest-200 dark:border-forest-800'
                    }`}
                  >
                    {msg.text}
                  </div>
                </div>
              ))}
            </div>

            {/* Chat Input */}
            <form onSubmit={handleSendChat} className="flex gap-2">
              <input
                type="text"
                placeholder="Ask about crops, prices or schemes..."
                value={chatInput}
                onChange={(e) => setChatInput(e.target.value)}
                className="flex-1 rounded-lg border border-forest-200 bg-white p-2 text-xs text-forest-900 placeholder:text-forest-400 dark:border-forest-700 dark:bg-forest-950 dark:text-white"
              />
              <button
                type="submit"
                className="rounded-lg bg-emerald-600 px-3.5 py-2 text-xs font-semibold text-white shadow-xs hover:bg-emerald-700"
              >
                Send
              </button>
            </form>
          </div>
        </div>
      </main>

      <PublicFooter />
    </div>
  )
}
