import { useState } from 'react'
import { Link } from 'react-router-dom'
import {
  Search,
  Mic,
  AlertTriangle,
  ArrowRight,
  TrendingUp,
  Warehouse,
  Map,
  Bot,
  Droplets,
  CalendarDays,
  Sparkles,
  Users,
  Compass,
  FileCheck2,
  Umbrella,
  ShieldAlert,
  Sprout,
  CheckCircle2,
  ChevronRight,
  Send,
  HelpCircle,
} from 'lucide-react'
import PublicNavbar from '../components/public/PublicNavbar'
import PublicFooter from '../components/public/PublicFooter'
import EventCarousel from '../components/EventCarousel'
import { useAuth } from '../context/AuthContext'

export default function Landing() {
  const { isAuthenticated } = useAuth()
  // Search input & voice
  const [searchQuery, setSearchQuery] = useState('')
  const [isListening, setIsListening] = useState(false)

  // Sell or Store tool states
  const [priceNow, setPriceNow] = useState(2275)
  const [expectedLater, setExpectedLater] = useState(2400)
  const [storageCost, setStorageCost] = useState(60)
  const [qualityLossPct, setQualityLossPct] = useState(2)
  const [sellStoreResult, setSellStoreResult] = useState(null)

  // Crop stress map selected zone
  const [selectedZone, setSelectedZone] = useState(5)

  // Digital twin what if
  const [delayDays, setDelayDays] = useState(0)
  const [twinResult, setTwinResult] = useState(null)

  // Voice assistant chat
  const [voiceInput, setVoiceInput] = useState('')
  const [voiceReply, setVoiceReply] = useState(null)

  const handleVoiceSearch = () => {
    setIsListening(true)
    setTimeout(() => {
      setSearchQuery('Cotton pink bollworm prevention')
      setIsListening(false)
    }, 1500)
  }

  const handleCompareSellOrStore = (e) => {
    e.preventDefault()
    const lossValue = (expectedLater * qualityLossPct) / 100
    const netFuturePrice = expectedLater - storageCost - lossValue
    const difference = netFuturePrice - priceNow

    if (difference > 0) {
      setSellStoreResult({
        decision: 'STORE IN COLD STORAGE',
        color: 'text-emerald-700 dark:text-emerald-400 bg-emerald-50 dark:bg-emerald-950/40 border-emerald-300',
        detail: `Expected Net Gain: +₹${Math.round(difference)}/qtl after storage & quality margin. Holding recommended.`,
      })
    } else {
      setSellStoreResult({
        decision: 'SELL NOW IN MANDI',
        color: 'text-amber-800 dark:text-amber-300 bg-amber-50 dark:bg-amber-950/40 border-amber-300',
        detail: `Net Loss by waiting: -₹${Math.abs(Math.round(difference))}/qtl. Current mandi price is favorable.`,
      })
    }
  }

  const handleSimulateTwin = (e) => {
    e.preventDefault()
    if (delayDays === 0) {
      setTwinResult('Moisture level: 68% (Optimal). Soil stress index is zero.')
    } else if (delayDays === 2) {
      setTwinResult('Moisture drops to 45%. Mild vegetative stress. Yield impact: -2%.')
    } else {
      setTwinResult('⚠️ Critical Moisture: 28%. Terminal flower drop risk. Yield impact: -8% to -12%.')
    }
  }

  const handleVoiceAssistantSend = (e) => {
    e.preventDefault()
    if (!voiceInput.trim()) return

    const input = voiceInput
    setVoiceInput('')

    setTimeout(() => {
      let reply = 'ગુલાબી ઇયળ (Pink Bollworm) નિયંત્રણ માટે: ફેરોમોન ટ્રેપ પ્રતિ એકર ૫ લગાવો. લીમડાનું તેલ (૫% NSKE) ૧૫ લીટર પાણીમાં ૫૦ મિલી ભેળવી છંટકાવ કરવો.'
      if (input.toLowerCase().includes('wheat') || input.toLowerCase().includes('gehu')) {
        reply = 'ઘઉં ની વાવણી ૧૫ નવેમ્બર થી ૨૫ નવેમ્બર વચ્ચે કરવી. સુપર ૪૦૮ અથવા જીડબ્લ્યુ-૪૯૬ વેરાયટી અનુકૂળ રહેશે.'
      }
      setVoiceReply(reply)
    }, 600)
  }

  const zoneStatus = [
    { zone: 1, status: 'good', color: 'bg-emerald-600 text-white', text: 'Zone 1: Moisture 72%, Zero pest alert.' },
    { zone: 2, status: 'good', color: 'bg-emerald-600 text-white', text: 'Zone 2: Canopy normal, flowering healthy.' },
    { zone: 3, status: 'warn', color: 'bg-amber-500 text-white', text: 'Zone 3: Moisture 48% (Near threshold). Schedule drip cycle.' },
    { zone: 4, status: 'good', color: 'bg-emerald-600 text-white', text: 'Zone 4: Leaf health verified by sensor node.' },
    { zone: 5, status: 'stress', color: 'bg-red-600 text-white animate-pulse', text: 'Zone 5: ⚠️ Elevated whitefly risk! Inspect lower leaves immediately.' },
    { zone: 6, status: 'warn', color: 'bg-amber-500 text-white', text: 'Zone 6: Slight dry patch near field corner.' },
    { zone: 7, status: 'good', color: 'bg-emerald-600 text-white', text: 'Zone 7: Soil EC and pH 6.8 balanced.' },
    { zone: 8, status: 'good', color: 'bg-emerald-600 text-white', text: 'Zone 8: Optimal growth stage.' },
    { zone: 9, status: 'warn', color: 'bg-amber-500 text-white', text: 'Zone 9: Irrigation pressure low in lateral line.' },
  ]

  return (
    <div className="min-h-screen bg-cream-50 text-forest-900 dark:bg-forest-950 dark:text-white">
      <PublicNavbar />

      <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6 space-y-8">
        {/* Hero Section */}
        <div className="overflow-hidden rounded-2xl bg-gradient-to-r from-emerald-50 via-white to-forest-50 p-6 md:p-10 border border-forest-200/80 dark:border-forest-800 dark:bg-forest-900 shadow-xs flex flex-col md:flex-row items-center justify-between gap-6">
          <div className="max-w-xl space-y-4">
            <h1 className="text-3xl md:text-5xl font-extrabold tracking-tight text-forest-900 dark:text-white leading-tight">
              Smart Farming, <br />
              <span className="text-emerald-700 dark:text-emerald-400">Voice & AI Solutions.</span>
            </h1>
            <p className="text-sm md:text-base text-forest-700 dark:text-forest-300 leading-relaxed">
              Mandi prices, weather, expert advice, turnkey well & irrigation packages, cold storage and every farm tool in one place.
            </p>

            {/* Search Bar with Speak button */}
            <div className="relative flex items-center max-w-lg shadow-sm">
              <Search size={16} className="absolute left-3.5 text-forest-400" />
              <input
                type="text"
                placeholder="Search crops, services, market or advice..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                className="w-full rounded-full border border-forest-300 bg-white py-2.5 pl-10 pr-24 text-xs text-forest-900 placeholder:text-forest-400 focus:border-emerald-500 focus:outline-hidden dark:border-forest-700 dark:bg-forest-950 dark:text-white"
              />
              <button
                type="button"
                onClick={handleVoiceSearch}
                className={`absolute right-1.5 inline-flex items-center gap-1.5 rounded-full px-3 py-1.5 text-xs font-semibold shadow-xs transition ${
                  isListening
                    ? 'bg-red-600 text-white animate-pulse'
                    : 'bg-forest-700 text-white hover:bg-forest-800 dark:bg-emerald-600'
                }`}
              >
                <Mic size={13} />
                <span>{isListening ? 'Listening…' : '🎙️ Speak'}</span>
              </button>
            </div>
          </div>

          <div className="relative h-60 w-full md:w-80 overflow-hidden rounded-2xl border border-forest-200 shadow-md shrink-0">
            <img
              src="https://images.unsplash.com/photo-1592982537447-6f235b80eebe?auto=format&fit=crop&w=600&q=80"
              alt="Farmer using smart phone"
              className="h-full w-full object-cover"
            />
            <div className="absolute inset-0 bg-gradient-to-t from-forest-950/70 to-transparent" />
            <span className="absolute bottom-3 left-3 text-xs font-bold text-white bg-black/40 px-2.5 py-1 rounded-md backdrop-blur-xs">
              Gujarat & National Farmers Portal
            </span>
          </div>
        </div>

        {/* Amber Alert Banner */}
        <div className="rounded-xl border border-amber-300 bg-amber-50/90 p-3 text-xs text-amber-900 dark:bg-amber-950/40 dark:border-amber-700 dark:text-amber-200 flex items-center justify-between gap-3 shadow-2xs">
          <div className="flex items-center gap-2 truncate">
            <AlertTriangle size={16} className="text-amber-600 shrink-0" />
            <span className="font-semibold truncate">
              ⚠️ Alerts: Severe weather · Pest warning: Whitefly (inspect cotton) · Flood warning
            </span>
          </div>
          <Link to="/alerts" className="shrink-0 font-bold text-amber-800 dark:text-amber-300 hover:underline">
            View Alerts →
          </Link>
        </div>

        {/* Crop Recommendation Banner */}
        <div className="rounded-2xl border border-emerald-300 bg-emerald-50/60 p-4 dark:border-forest-700 dark:bg-forest-900/60 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <img
              src="https://images.unsplash.com/photo-1594771804886-a933bb2d609b?auto=format&fit=crop&w=200&q=80"
              alt="Cotton crop"
              className="h-14 w-14 shrink-0 rounded-xl object-cover shadow-2xs border border-emerald-300"
            />
            <div>
              <span className="rounded-md bg-emerald-100 px-2 py-0.5 text-[10px] font-bold text-emerald-800 dark:bg-emerald-950 dark:text-emerald-200">
                AI Crop Recommendation
              </span>
              <h3 className="font-extrabold text-forest-900 dark:text-white text-sm sm:text-base mt-0.5">
                Cotton suits your soil this season
              </h3>
              <p className="text-xs text-forest-600 dark:text-forest-400">
                Expected yield 10-12 qtl/acre (estimate). Check the Sell-or-Store tool before harvest.
              </p>
            </div>
          </div>
          <Link
            to="/recommendations"
            className="rounded-lg bg-emerald-600 px-4 py-2 text-xs font-bold text-white shadow-xs hover:bg-emerald-700 shrink-0"
          >
            View details
          </Link>
        </div>

        {/* 4 Interactive Mini Widgets in a Row */}
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {/* 1. Live Mandi Prices */}
          <div className="rounded-xl border border-forest-200 bg-white p-4 shadow-xs dark:border-forest-800 dark:bg-forest-900 space-y-3">
            <div className="flex items-center justify-between border-b border-forest-100 pb-2 dark:border-forest-800">
              <h3 className="font-bold text-forest-900 dark:text-white text-xs flex items-center gap-1.5">
                <TrendingUp size={14} className="text-emerald-600" />
                Live Mandi Prices
              </h3>
              <Link to="/mandi" className="text-[10px] text-emerald-700 font-semibold hover:underline">
                All APMC →
              </Link>
            </div>
            <table className="w-full text-xs">
              <thead>
                <tr className="text-forest-500 text-[10px] border-b border-forest-100 dark:border-forest-800">
                  <th className="pb-1 text-left">Crop</th>
                  <th className="pb-1 text-right">Today</th>
                  <th className="pb-1 text-right">Week</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-forest-50 dark:divide-forest-800 text-[11px]">
                <tr>
                  <td className="py-1.5 font-medium">Wheat</td>
                  <td className="py-1.5 text-right font-bold">₹2,275</td>
                  <td className="py-1.5 text-right text-emerald-600 font-bold">▲ 1.2%</td>
                </tr>
                <tr>
                  <td className="py-1.5 font-medium">Cotton</td>
                  <td className="py-1.5 text-right font-bold">₹7,100</td>
                  <td className="py-1.5 text-right text-red-500 font-bold">▼ 0.4%</td>
                </tr>
                <tr>
                  <td className="py-1.5 font-medium">Tomato</td>
                  <td className="py-1.5 text-right font-bold">₹1,800</td>
                  <td className="py-1.5 text-right text-emerald-600 font-bold">▲ 3%</td>
                </tr>
              </tbody>
            </table>
            <p className="text-[10px] text-forest-400">Live verified APMC modal feeds.</p>
          </div>

          {/* 2. Sell or Store? Assistant */}
          <div className="rounded-xl border border-forest-200 bg-white p-4 shadow-xs dark:border-forest-800 dark:bg-forest-900 space-y-2.5">
            <h3 className="font-bold text-forest-900 dark:text-white text-xs flex items-center gap-1.5 border-b border-forest-100 pb-2 dark:border-forest-800">
              <Warehouse size={14} className="text-teal-600" />
              Sell or Store?
            </h3>
            <form onSubmit={handleCompareSellOrStore} className="space-y-1.5 text-xs">
              <div className="flex justify-between items-center text-[11px]">
                <span className="text-forest-600 dark:text-forest-400">Price now ₹/qtl</span>
                <input
                  type="number"
                  value={priceNow}
                  onChange={(e) => setPriceNow(Number(e.target.value))}
                  className="w-20 rounded border border-forest-200 p-1 text-right text-xs"
                />
              </div>
              <div className="flex justify-between items-center text-[11px]">
                <span className="text-forest-600 dark:text-forest-400">Expected later ₹/qtl</span>
                <input
                  type="number"
                  value={expectedLater}
                  onChange={(e) => setExpectedLater(Number(e.target.value))}
                  className="w-20 rounded border border-forest-200 p-1 text-right text-xs"
                />
              </div>
              <div className="flex justify-between items-center text-[11px]">
                <span className="text-forest-600 dark:text-forest-400">Storage + transport</span>
                <input
                  type="number"
                  value={storageCost}
                  onChange={(e) => setStorageCost(Number(e.target.value))}
                  className="w-20 rounded border border-forest-200 p-1 text-right text-xs"
                />
              </div>
              <div className="flex justify-between items-center text-[11px]">
                <span className="text-forest-600 dark:text-forest-400">Quality loss %</span>
                <input
                  type="number"
                  value={qualityLossPct}
                  onChange={(e) => setQualityLossPct(Number(e.target.value))}
                  className="w-20 rounded border border-forest-200 p-1 text-right text-xs"
                />
              </div>
              <button
                type="submit"
                className="w-full mt-2 rounded bg-forest-700 py-1 text-center text-xs font-semibold text-white hover:bg-forest-800"
              >
                Compare
              </button>
            </form>
            {sellStoreResult && (
              <div className={`rounded p-1.5 text-[10px] border ${sellStoreResult.color} space-y-0.5`}>
                <p className="font-bold">{sellStoreResult.decision}</p>
                <p>{sellStoreResult.detail}</p>
              </div>
            )}
          </div>

          {/* 3. Crop Stress Map */}
          <div className="rounded-xl border border-forest-200 bg-white p-4 shadow-xs dark:border-forest-800 dark:bg-forest-900 space-y-2.5">
            <h3 className="font-bold text-forest-900 dark:text-white text-xs flex items-center gap-1.5 border-b border-forest-100 pb-2 dark:border-forest-800">
              <Map size={14} className="text-emerald-600" />
              Crop Stress Map
            </h3>
            <div className="grid grid-cols-3 gap-1.5 py-1">
              {zoneStatus.map((z) => (
                <button
                  key={z.zone}
                  type="button"
                  onClick={() => setSelectedZone(z.zone)}
                  className={`flex h-8 items-center justify-center rounded font-bold text-xs transition ${z.color} ${
                    selectedZone === z.zone ? 'ring-2 ring-forest-900 dark:ring-white scale-105' : ''
                  }`}
                >
                  {z.zone}
                </button>
              ))}
            </div>
            <div className="rounded bg-forest-50 p-1.5 text-[10px] text-forest-700 dark:bg-forest-950 dark:text-forest-300">
              {zoneStatus.find((z) => z.zone === selectedZone)?.text}
            </div>
            <p className="text-[10px] text-forest-400">Tap a zone to see what to inspect.</p>
          </div>

          {/* 4. Digital Twin - What if? */}
          <div className="rounded-xl border border-forest-200 bg-white p-4 shadow-xs dark:border-forest-800 dark:bg-forest-900 space-y-2.5">
            <h3 className="font-bold text-forest-900 dark:text-white text-xs flex items-center gap-1.5 border-b border-forest-100 pb-2 dark:border-forest-800">
              <Bot size={14} className="text-teal-600" />
              Digital Twin — What if?
            </h3>
            <p className="text-[11px] text-forest-600 dark:text-forest-400">
              North field · Cotton · flowering
            </p>
            <form onSubmit={handleSimulateTwin} className="space-y-2 text-xs">
              <div>
                <label className="block text-[10px] font-semibold text-forest-600 mb-1">Delay irrigation by</label>
                <select
                  value={delayDays}
                  onChange={(e) => setDelayDays(Number(e.target.value))}
                  className="w-full rounded border border-forest-200 p-1.5 text-xs text-forest-900"
                >
                  <option value={0}>0 days (On schedule)</option>
                  <option value={2}>2 days delay</option>
                  <option value={4}>4 days delay (Water cut)</option>
                </select>
              </div>
              <button
                type="submit"
                className="w-full rounded bg-forest-700 py-1 text-center text-xs font-semibold text-white hover:bg-forest-800"
              >
                Simulate
              </button>
            </form>
            {twinResult && (
              <div className="rounded bg-emerald-50 p-1.5 text-[10px] text-emerald-900 border border-emerald-200">
                {twinResult}
              </div>
            )}
          </div>
        </div>

        {/* Gujarati & Hindi Voice Assistant Speech Card */}
        <div className="rounded-2xl border border-forest-200 bg-white p-5 shadow-xs dark:border-forest-800 dark:bg-forest-900 space-y-3">
          <div className="flex items-center justify-between border-b border-forest-100 pb-2 dark:border-forest-800">
            <h3 className="text-sm font-bold text-forest-900 dark:text-white flex items-center gap-2">
              <Bot size={18} className="text-emerald-600" />
              Voice-First Gujarati & Hindi Assistant
            </h3>
            <span className="text-[11px] text-emerald-700 dark:text-emerald-400 font-semibold">
              Speak or Type · Free AI
            </span>
          </div>

          <div className="rounded-xl bg-forest-50 p-3 text-xs text-forest-800 dark:bg-forest-950 dark:text-forest-200 border border-forest-100 dark:border-forest-800">
            <p className="font-medium text-emerald-800 dark:text-emerald-300">
              "કપાસ માં ગુલાબી ઇયળ નિયંત્રણ માટે શું કરવું? ask me like this."
            </p>
          </div>

          {voiceReply && (
            <div className="rounded-xl bg-emerald-50 p-3 text-xs text-emerald-900 dark:bg-emerald-950/40 dark:text-emerald-200 border border-emerald-300 dark:border-emerald-700 leading-relaxed">
              <strong>જવાબ:</strong> {voiceReply}
            </div>
          )}

          <form onSubmit={handleVoiceAssistantSend} className="flex gap-2">
            <input
              type="text"
              placeholder="Type or speak (e.g. કપાસ માં રોગ, wheat sowing dates)..."
              value={voiceInput}
              onChange={(e) => setVoiceInput(e.target.value)}
              className="flex-1 rounded-lg border border-forest-200 bg-white p-2 text-xs text-forest-900 dark:border-forest-700 dark:bg-forest-950 dark:text-white"
            />
            <button
              type="submit"
              className="rounded-lg bg-emerald-600 px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-700 shadow-xs"
            >
              Send
            </button>
          </form>
        </div>

        {/* 🎪 Event Announcements Auto-Rotating Carousel */}
        <div>
          <div className="mb-2 flex items-center justify-between">
            <h2 className="text-sm font-bold text-forest-900 dark:text-white flex items-center gap-1.5">
              <span className="flex h-2 w-2 rounded-full bg-emerald-500 animate-pulse" />
              Live Agricultural Event Announcements & Melas
            </h2>
            <Link to="/events" className="text-xs font-semibold text-emerald-700 hover:text-emerald-800 dark:text-emerald-400">
              View All Events & Camps →
            </Link>
          </div>
          <EventCarousel />
        </div>

        {/* 🌟 New Flagship Solutions & Turnkey Packages */}
        <div className="space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-forest-200/80 pb-3 dark:border-forest-800">
            <div>
              <span className="text-[11px] font-bold uppercase tracking-wider text-emerald-700 dark:text-emerald-400">
                New Turnkey Farm Solutions
              </span>
              <h2 className="text-xl md:text-2xl font-extrabold text-forest-900 dark:text-white">
                Everything for Water, Storage, Subsidies & Relief
              </h2>
            </div>
            <Link
              to="/services"
              className="inline-flex items-center gap-1 text-xs font-bold text-emerald-700 hover:text-emerald-800 dark:text-emerald-400"
            >
              View all 27 Smart Tools <ArrowRight size={14} />
            </Link>
          </div>

          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {/* 1. Smart Irrigation Packages */}
            <Link
              to="/irrigation-packages"
              className="group flex flex-col justify-between overflow-hidden rounded-2xl border border-forest-200 bg-white shadow-xs hover:border-emerald-500 hover:shadow-md transition dark:border-forest-800 dark:bg-forest-900"
            >
              <div>
                <div className="relative h-40 w-full overflow-hidden bg-forest-950">
                  <img
                    src="https://images.unsplash.com/photo-1563514227147-6d2ff665a6a0?auto=format&fit=crop&w=600&q=80"
                    alt="Inline Drip Irrigation System"
                    className="h-full w-full object-cover group-hover:scale-105 transition duration-500"
                  />
                  <div className="absolute inset-0 bg-gradient-to-t from-black/60 via-transparent to-transparent" />
                  <span className="absolute top-3 left-3 flex h-8 w-8 items-center justify-center rounded-xl bg-blue-600/90 text-white backdrop-blur-xs shadow-xs">
                    <Droplets size={16} />
                  </span>
                  <span className="absolute bottom-2.5 right-2.5 rounded-full bg-emerald-600 px-2.5 py-0.5 text-[10px] font-bold text-white shadow-xs">
                    55% PMKSY Subsidy
                  </span>
                </div>
                <div className="p-4 space-y-2">
                  <h3 className="font-extrabold text-forest-900 dark:text-white text-sm group-hover:text-emerald-600 transition">
                    1. Smart Irrigation Turnkey Packages
                  </h3>
                  <p className="text-xs text-forest-600 dark:text-forest-400 leading-relaxed">
                    Drip, Sprinkler, Rain Gun & Solar Drip. Complete package with pipes, drippers, filters, labour, water & electric/solar connection.
                  </p>
                </div>
              </div>
              <div className="px-4 pb-3.5 pt-2 flex items-center justify-between border-t border-forest-100 text-xs font-semibold text-emerald-700 dark:border-forest-800 dark:text-emerald-400">
                <span>View turnkey packages</span>
                <ChevronRight size={15} className="group-hover:translate-x-1 transition" />
              </div>
            </Link>

            {/* 2. Well Construction (Kuvo) */}
            <Link
              to="/well-construction"
              className="group flex flex-col justify-between overflow-hidden rounded-2xl border border-forest-200 bg-white shadow-xs hover:border-emerald-500 hover:shadow-md transition dark:border-forest-800 dark:bg-forest-900"
            >
              <div>
                <div className="relative h-40 w-full overflow-hidden bg-forest-950">
                  <img
                    src="https://images.unsplash.com/photo-1500595046743-cd271d694d30?auto=format&fit=crop&w=600&q=80"
                    alt="Well Kuvo Construction"
                    className="h-full w-full object-cover group-hover:scale-105 transition duration-500"
                  />
                  <div className="absolute inset-0 bg-gradient-to-t from-black/60 via-transparent to-transparent" />
                  <span className="absolute top-3 left-3 flex h-8 w-8 items-center justify-center rounded-xl bg-teal-600/90 text-white backdrop-blur-xs shadow-xs">
                    <Compass size={16} />
                  </span>
                  <span className="absolute bottom-2.5 right-2.5 rounded-full bg-teal-700 px-2.5 py-0.5 text-[10px] font-bold text-white shadow-xs">
                    Water Independence
                  </span>
                </div>
                <div className="p-4 space-y-2">
                  <h3 className="font-extrabold text-forest-900 dark:text-white text-sm group-hover:text-emerald-600 transition">
                    2. Well Construction (Kuvo) Estimator
                  </h3>
                  <p className="text-xs text-forest-600 dark:text-forest-400 leading-relaxed">
                    Enter diameter & depth to calculate water storage in Litres, RCC rings/bricks count, excavation & labour cost, and timeline in days.
                  </p>
                </div>
              </div>
              <div className="px-4 pb-3.5 pt-2 flex items-center justify-between border-t border-forest-100 text-xs font-semibold text-emerald-700 dark:border-forest-800 dark:text-emerald-400">
                <span>Calculate well cost</span>
                <ChevronRight size={15} className="group-hover:translate-x-1 transition" />
              </div>
            </Link>

            {/* 3. A-to-Z Subsidies Portal */}
            <Link
              to="/subsidies"
              className="group flex flex-col justify-between overflow-hidden rounded-2xl border border-forest-200 bg-white shadow-xs hover:border-emerald-500 hover:shadow-md transition dark:border-forest-800 dark:bg-forest-900"
            >
              <div>
                <div className="relative h-40 w-full overflow-hidden bg-forest-950">
                  <img
                    src="https://images.unsplash.com/photo-1509391365360-2e959784a276?auto=format&fit=crop&w=600&q=80"
                    alt="Solar Agriculture Pump Subsidy"
                    className="h-full w-full object-cover group-hover:scale-105 transition duration-500"
                  />
                  <div className="absolute inset-0 bg-gradient-to-t from-black/60 via-transparent to-transparent" />
                  <span className="absolute top-3 left-3 flex h-8 w-8 items-center justify-center rounded-xl bg-emerald-600/90 text-white backdrop-blur-xs shadow-xs">
                    <FileCheck2 size={16} />
                  </span>
                  <span className="absolute bottom-2.5 right-2.5 rounded-full bg-emerald-700 px-2.5 py-0.5 text-[10px] font-bold text-white shadow-xs">
                    PM-KUSUM 90%
                  </span>
                </div>
                <div className="p-4 space-y-2">
                  <h3 className="font-extrabold text-forest-900 dark:text-white text-sm group-hover:text-emerald-600 transition">
                    3. A-to-Z Central & State Subsidies
                  </h3>
                  <p className="text-xs text-forest-600 dark:text-forest-400 leading-relaxed">
                    No offices or phone calls needed. Central, Gujarat State & Private grants with 1-click application form and live 4-step DBT tracking.
                  </p>
                </div>
              </div>
              <div className="px-4 pb-3.5 pt-2 flex items-center justify-between border-t border-forest-100 text-xs font-semibold text-emerald-700 dark:border-forest-800 dark:text-emerald-400">
                <span>Explore subsidies</span>
                <ChevronRight size={15} className="group-hover:translate-x-1 transition" />
              </div>
            </Link>

            {/* 4. Multi-Crop Insurance Plans */}
            <Link
              to="/crop-insurance-plans"
              className="group flex flex-col justify-between overflow-hidden rounded-2xl border border-forest-200 bg-white shadow-xs hover:border-emerald-500 hover:shadow-md transition dark:border-forest-800 dark:bg-forest-900"
            >
              <div>
                <div className="relative h-40 w-full overflow-hidden bg-forest-950">
                  <img
                    src="https://images.unsplash.com/photo-1500937386664-56d1dfef3854?auto=format&fit=crop&w=600&q=80"
                    alt="Crop Insurance Coverage"
                    className="h-full w-full object-cover group-hover:scale-105 transition duration-500"
                  />
                  <div className="absolute inset-0 bg-gradient-to-t from-black/60 via-transparent to-transparent" />
                  <span className="absolute top-3 left-3 flex h-8 w-8 items-center justify-center rounded-xl bg-purple-600/90 text-white backdrop-blur-xs shadow-xs">
                    <Umbrella size={16} />
                  </span>
                  <span className="absolute bottom-2.5 right-2.5 rounded-full bg-purple-700 px-2.5 py-0.5 text-[10px] font-bold text-white shadow-xs">
                    Only 1.5% - 2% Premium
                  </span>
                </div>
                <div className="p-4 space-y-2">
                  <h3 className="font-extrabold text-forest-900 dark:text-white text-sm group-hover:text-emerald-600 transition">
                    4. Multi-Crop Insurance Explorer
                  </h3>
                  <p className="text-xs text-forest-600 dark:text-forest-400 leading-relaxed">
                    Compare insurance plans for every Kharif, Rabi & Horticulture crop. Government bears up to 90% premium under PMFBY & AIC.
                  </p>
                </div>
              </div>
              <div className="px-4 pb-3.5 pt-2 flex items-center justify-between border-t border-forest-100 text-xs font-semibold text-emerald-700 dark:border-forest-800 dark:text-emerald-400">
                <span>Compare insurance</span>
                <ChevronRight size={15} className="group-hover:translate-x-1 transition" />
              </div>
            </Link>

            {/* 5. Cold Storage & On-Farm Room Builder */}
            <Link
              to="/cold-storage-solutions"
              className="group flex flex-col justify-between overflow-hidden rounded-2xl border border-forest-200 bg-white shadow-xs hover:border-emerald-500 hover:shadow-md transition dark:border-forest-800 dark:bg-forest-900"
            >
              <div>
                <div className="relative h-40 w-full overflow-hidden bg-forest-950">
                  <img
                    src="https://images.unsplash.com/photo-1586528116311-ad8dd3c8310d?auto=format&fit=crop&w=600&q=80"
                    alt="Cold Storage and On-Farm Builder"
                    className="h-full w-full object-cover group-hover:scale-105 transition duration-500"
                  />
                  <div className="absolute inset-0 bg-gradient-to-t from-black/60 via-transparent to-transparent" />
                  <span className="absolute top-3 left-3 flex h-8 w-8 items-center justify-center rounded-xl bg-cyan-600/90 text-white backdrop-blur-xs shadow-xs">
                    <Warehouse size={16} />
                  </span>
                  <span className="absolute bottom-2.5 right-2.5 rounded-full bg-cyan-700 px-2.5 py-0.5 text-[10px] font-bold text-white shadow-xs">
                    40% NHB Subsidy
                  </span>
                </div>
                <div className="p-4 space-y-2">
                  <h3 className="font-extrabold text-forest-900 dark:text-white text-sm group-hover:text-emerald-600 transition">
                    5. Cold Storage & On-Farm Builder
                  </h3>
                  <p className="text-xs text-forest-600 dark:text-forest-400 leading-relaxed">
                    Prevent crop rotting. Enter dimensions to get complete package (PUF panels, compressor HP, labour) or book nearby cold rooms.
                  </p>
                </div>
              </div>
              <div className="px-4 pb-3.5 pt-2 flex items-center justify-between border-t border-forest-100 text-xs font-semibold text-emerald-700 dark:border-forest-800 dark:text-emerald-400">
                <span>Build cold storage</span>
                <ChevronRight size={15} className="group-hover:translate-x-1 transition" />
              </div>
            </Link>

            {/* 6. Destroyed Crop Relief */}
            <Link
              to="/crop-relief"
              className="group flex flex-col justify-between overflow-hidden rounded-2xl border border-forest-200 bg-white shadow-xs hover:border-red-500 hover:shadow-md transition dark:border-forest-800 dark:bg-forest-900"
            >
              <div>
                <div className="relative h-40 w-full overflow-hidden bg-forest-950">
                  <img
                    src="https://images.unsplash.com/photo-1625246333195-78d9c38ad449?auto=format&fit=crop&w=600&q=80"
                    alt="Destroyed Crop Relief & Survey"
                    className="h-full w-full object-cover group-hover:scale-105 transition duration-500"
                  />
                  <div className="absolute inset-0 bg-gradient-to-t from-black/60 via-transparent to-transparent" />
                  <span className="absolute top-3 left-3 flex h-8 w-8 items-center justify-center rounded-xl bg-red-600/90 text-white backdrop-blur-xs shadow-xs">
                    <ShieldAlert size={16} />
                  </span>
                  <span className="absolute bottom-2.5 right-2.5 rounded-full bg-red-600 px-2.5 py-0.5 text-[10px] font-bold text-white shadow-xs">
                    72h SDRF Compensation
                  </span>
                </div>
                <div className="p-4 space-y-2">
                  <h3 className="font-extrabold text-forest-900 dark:text-white text-sm group-hover:text-red-600 transition">
                    6. Destroyed Crop Relief & Aid
                  </h3>
                  <p className="text-xs text-forest-600 dark:text-forest-400 leading-relaxed">
                    Upload photos of destroyed crops from floods, hail, or pests. Automated loss estimation, fast SDRF disaster aid & NGO support.
                  </p>
                </div>
              </div>
              <div className="px-4 pb-3.5 pt-2 flex items-center justify-between border-t border-forest-100 text-xs font-semibold text-red-700 dark:border-forest-800 dark:text-red-400">
                <span>Report damaged crop</span>
                <ChevronRight size={15} className="group-hover:translate-x-1 transition" />
              </div>
            </Link>
          </div>
        </div>

        {/* Join 10,000+ Farmers Banner */}
        <div
          className="relative overflow-hidden rounded-2xl p-6 md:p-10 text-white shadow-md flex flex-col sm:flex-row items-center justify-between gap-4"
          style={{
            backgroundImage: `linear-gradient(to right, rgba(20, 83, 45, 0.92), rgba(6, 78, 59, 0.88)), url('https://images.unsplash.com/photo-1523348837708-15d4a09cfac2?auto=format&fit=crop&w=1200&q=80')`,
            backgroundSize: 'cover',
            backgroundPosition: 'center',
          }}
        >
          <div className="z-10">
            <h2 className="text-xl md:text-3xl font-black">Join 10,000+ Farmers</h2>
            <p className="mt-1 text-xs md:text-sm text-forest-100 max-w-xl">
              Building a stronger agricultural community across Gujarat and India. Real-time advisories, subsidized packages, and direct market access.
            </p>
          </div>
          <Link
            to={isAuthenticated ? '/dashboard' : '/register'}
            className="z-10 rounded-xl bg-white px-5 py-2.5 text-xs font-bold text-forest-900 hover:bg-forest-50 shadow-md transition shrink-0"
          >
            {isAuthenticated ? 'Open My Account →' : 'Become a member →'}
          </Link>
        </div>

        {/* Featured Services (Cards with Photos) */}
        <div>
          <h2 className="text-lg font-bold text-forest-900 dark:text-white mb-4">Featured Services</h2>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Link to="/marketplace" className="overflow-hidden rounded-xl border border-forest-200 bg-white shadow-xs dark:border-forest-800 dark:bg-forest-900 group">
              <div className="h-32 overflow-hidden bg-forest-950">
                <img src="https://images.unsplash.com/photo-1574943320219-553eb213f72d?auto=format&fit=crop&w=400&q=80" alt="Crop marketplace" className="h-full w-full object-cover group-hover:scale-105 transition" />
              </div>
              <div className="p-3">
                <h3 className="font-bold text-forest-900 dark:text-white text-xs">Crop marketplace</h3>
                <p className="text-[11px] text-forest-500">Connect with buyers directly</p>
              </div>
            </Link>

            <Link to="/equipment" className="overflow-hidden rounded-xl border border-forest-200 bg-white shadow-xs dark:border-forest-800 dark:bg-forest-900 group">
              <div className="h-32 overflow-hidden bg-forest-950">
                <img src="https://images.unsplash.com/photo-1589923188900-85dae523342b?auto=format&fit=crop&w=400&q=80" alt="Equipment rental" className="h-full w-full object-cover group-hover:scale-105 transition" />
              </div>
              <div className="p-3">
                <h3 className="font-bold text-forest-900 dark:text-white text-xs">Equipment rental</h3>
                <p className="text-[11px] text-forest-500">Tractors & machinery</p>
              </div>
            </Link>

            <Link to="/well-construction" className="overflow-hidden rounded-xl border border-forest-200 bg-white shadow-xs dark:border-forest-800 dark:bg-forest-900 group">
              <div className="h-32 overflow-hidden bg-forest-950">
                <img src="https://images.unsplash.com/photo-1500595046743-cd271d694d30?auto=format&fit=crop&w=400&q=80" alt="Well Construction" className="h-full w-full object-cover group-hover:scale-105 transition" />
              </div>
              <div className="p-3">
                <h3 className="font-bold text-forest-900 dark:text-white text-xs">Well Construction (Kuvo)</h3>
                <p className="text-[11px] text-forest-500">Water capacity & cost estimator</p>
              </div>
            </Link>

            <Link to="/consultations" className="overflow-hidden rounded-xl border border-forest-200 bg-white shadow-xs dark:border-forest-800 dark:bg-forest-900 group">
              <div className="h-32 overflow-hidden bg-forest-950">
                <img src="https://images.unsplash.com/photo-1625246333195-78d9c38ad449?auto=format&fit=crop&w=400&q=80" alt="Expert consultation" className="h-full w-full object-cover group-hover:scale-105 transition" />
              </div>
              <div className="p-3">
                <h3 className="font-bold text-forest-900 dark:text-white text-xs">Expert consultation</h3>
                <p className="text-[11px] text-forest-500">Advice from agri scientists</p>
              </div>
            </Link>
          </div>
        </div>

        {/* Quick Access Grid (Tools from 20 smart tools + new additions) */}
        <div className="space-y-4">
          <h2 className="text-lg font-bold text-forest-900 dark:text-white">Quick Access</h2>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {[
              { id: '1. Digital Twin of a Farm', desc: 'See crops, soil, sensors and compare decisions.', tag1: 'Plan', tag2: 'Advanced', to: '/twin' },
              { id: '4. Sell-or-Store Decision Assistant', desc: 'Compare selling now vs storing with quality loss.', tag1: 'Market', tag2: 'Advanced', to: '/cold-storage-solutions' },
              { id: '6. Water Budget for Every Field', desc: 'Estimated demand vs actual irrigation & rain.', tag1: 'Plan', tag2: 'Intermediate', to: '/irrigation-packages' },
              { id: '7. Pest Risk Forecast', desc: 'Explains why risk is elevated and scout check advice.', tag1: 'Monitor', tag2: 'Advanced', to: '/alerts' },
              { id: '9. Smart Input Planner', desc: 'Seed and fertilizer quantities from acreage.', tag1: 'Plan', tag2: 'Intermediate', to: '/planner' },
              { id: '11. Harvest Readiness Planner', desc: 'Estimated window; plan labor, crates, buyers.', tag1: 'Plan', tag2: 'Intermediate', to: '/planning' },
              { id: '19. Scheme & Deadline Tracker', desc: 'Match schemes, list documents, track deadlines.', tag1: 'Support', tag2: 'Intermediate', to: '/subsidies' },
              { id: '21. Well Construction (Kuvo)', desc: 'Water Liters, RCC rings, bricks & timeline.', tag1: 'Water', tag2: 'Turnkey', to: '/well-construction' },
            ].map((tool) => (
              <Link
                key={tool.id}
                to={tool.to}
                className="flex flex-col justify-between rounded-xl border border-forest-200 bg-white p-3.5 shadow-2xs hover:border-emerald-500 transition"
              >
                <div>
                  <h3 className="font-bold text-forest-900 dark:text-white text-xs">{tool.id}</h3>
                  <p className="mt-1 text-[11px] text-forest-600 dark:text-forest-400 line-clamp-2">{tool.desc}</p>
                </div>
                <div className="mt-2.5 flex items-center justify-between text-[10px]">
                  <span className="rounded bg-forest-100 px-1.5 py-0.5 text-forest-700 font-semibold">{tool.tag1}</span>
                  <span className="rounded bg-emerald-50 px-1.5 py-0.5 text-emerald-800 font-bold border border-emerald-200">{tool.tag2}</span>
                </div>
              </Link>
            ))}
          </div>
        </div>

        {/* Success Story & News */}
        <div className="grid gap-6 md:grid-cols-12">
          <div className="md:col-span-6 rounded-2xl border border-forest-200 bg-white p-5 shadow-xs dark:border-forest-800 dark:bg-forest-900 flex items-center gap-4">
            <img
              src="https://images.unsplash.com/photo-1500937386664-56d1dfef3854?auto=format&fit=crop&w=180&q=80"
              alt="Farmer success story"
              className="h-20 w-20 rounded-full object-cover shrink-0 border-2 border-emerald-500"
            />
            <div>
              <span className="text-[10px] uppercase font-bold text-emerald-700">Success Story</span>
              <p className="text-xs text-forest-800 dark:text-forest-200 italic mt-1 leading-relaxed">
                "With AgriSathi I compared selling and storing in cold rooms and earned more from my cumin harvest."
              </p>
              <p className="text-[11px] font-bold text-forest-900 dark:text-white mt-1">— Farmer, Gujarat</p>
            </div>
          </div>

          <div className="md:col-span-6 rounded-2xl border border-forest-200 bg-white p-5 shadow-xs dark:border-forest-800 dark:bg-forest-900 space-y-3">
            <h3 className="text-xs font-bold uppercase tracking-wider text-forest-700 dark:text-forest-300">
              Latest News & Tips
            </h3>
            <div className="grid grid-cols-2 gap-3 text-xs">
              <div className="rounded-xl bg-forest-50/70 p-3 dark:bg-forest-950 border border-forest-100 dark:border-forest-800">
                <h4 className="font-bold text-forest-900 dark:text-white text-xs">Check cotton leaves twice this week</h4>
                <p className="mt-1 text-[11px] text-forest-600 dark:text-forest-400">Humid weather raises whitefly inspection need.</p>
              </div>
              <div className="rounded-xl bg-forest-50/70 p-3 dark:bg-forest-950 border border-forest-100 dark:border-forest-800">
                <h4 className="font-bold text-forest-900 dark:text-white text-xs">PM Fasal Bima deadline reminder</h4>
                <p className="mt-1 text-[11px] text-forest-600 dark:text-forest-400">Track official dates in the Scheme Tracker.</p>
              </div>
            </div>
          </div>
        </div>
      </main>

      <PublicFooter />
    </div>
  )
}
