import { useState, useEffect } from 'react'
import { Link } from 'react-router-dom'
import {
  Calendar,
  ChevronLeft,
  ChevronRight,
  Clock,
  ExternalLink,
  MapPin,
  Sparkles,
  Ticket,
  Users,
} from 'lucide-react'

export const DEFAULT_EVENTS = [
  {
    id: 'evt-1',
    title: 'National AgriTech & Smart Farming Expo 2026',
    organizer: 'Ministry of Agriculture & Private Agri Consortium',
    category: 'Government & Private Expo',
    date: '15 - 18 November 2026',
    time: '09:30 AM - 06:00 PM',
    venue: 'Krishi Vigyan Mela Grounds, New Delhi (Hybrid: Live & Webcast)',
    badge: 'Featured Mega Event',
    badgeColor: 'bg-emerald-600 text-white',
    image: 'https://images.unsplash.com/photo-1592982537447-6f235b80eebe?auto=format&fit=crop&w=1200&q=80',
    description:
      'Live demonstrations of solar micro-irrigation, AI crop drones, direct subsidy counters, and hybrid seed stalls with 40% discount.',
    benefits: ['Free Entry Pass for Farmers', 'Free Soil Testing Vouchers', 'Meet Agriculture Scientists'],
    rsvpCount: 4280,
  },
  {
    id: 'evt-2',
    title: 'PM-KUSUM Solar Pump & Drip Subsidy Drive Camp',
    organizer: 'State Renewable Energy Development Agency',
    category: 'Special Subsidy Camp',
    date: '02 - 04 December 2026',
    time: '10:00 AM - 04:30 PM',
    venue: 'District APMC Yard / Krishi Bhawan Campus',
    badge: 'Up to 90% Subsidy',
    badgeColor: 'bg-forest-700 text-white',
    image: 'https://images.unsplash.com/photo-1509391365360-2e959784a276?auto=format&fit=crop&w=1200&q=80',
    description:
      'On-the-spot verification and immediate sanction for 3HP, 5HP & 7.5HP solar agricultural pumps and subsidized drip irrigation kits.',
    benefits: ['Same-day Document Verification', 'Bank Loan Assistance at 4%', 'Vendor Quotation Desk'],
    rsvpCount: 1890,
  },
  {
    id: 'evt-3',
    title: 'KVK Organic Crop Protection & IPM Workshop',
    organizer: 'Krishi Vigyan Kendra (ICAR) & State Agronomy Board',
    category: 'Hands-on Training',
    date: '20 - 21 November 2026',
    time: '11:00 AM - 03:00 PM',
    venue: 'Regional KVK Farm Campus & Virtual Audio Bridge',
    badge: 'Free Certification',
    badgeColor: 'bg-lime-700 text-white',
    image: 'https://images.unsplash.com/photo-1625246333195-78d9c38ad449?auto=format&fit=crop&w=1200&q=80',
    description:
      'Learn how to prepare organic neem formulations, bio-fertilizers, and save up to ₹15,000 per acre on chemical sprays.',
    benefits: ['Free Bio-pesticide Sample Kit', 'Official Training Certificate', 'Q&A with Plant Pathologists'],
    rsvpCount: 940,
  },
  {
    id: 'evt-4',
    title: 'Cold Chain & Post-Harvest Storage Technology Summit',
    organizer: 'National Horticulture Board (NHB) & Cold Storage League',
    category: 'Storage & Market Linkage',
    date: '10 December 2026',
    time: '10:00 AM - 05:00 PM',
    venue: 'Convention Hall & Online Stream',
    badge: 'Prevent Crop Rotting',
    badgeColor: 'bg-emerald-700 text-white',
    image: 'https://images.unsplash.com/photo-1586528116311-ad8dd3c8310d?auto=format&fit=crop&w=1200&q=80',
    description:
      'Expert insights on building low-cost on-farm mini cold rooms, warehouse receipt financing, and direct bulk buyer contracts.',
    benefits: ['Turnkey Cold Room Blueprints', 'Cold Storage Subsidy Form Guide', 'Direct Buyer Matching'],
    rsvpCount: 1250,
  },
]

export default function EventCarousel({ events = DEFAULT_EVENTS, autoPlay = true, interval = 6000 }) {
  const [current, setCurrent] = useState(0)
  const [isPaused, setIsPaused] = useState(false)
  const [registered, setRegistered] = useState({})
  const [activeModal, setActiveModal] = useState(null)

  useEffect(() => {
    if (!autoPlay || isPaused || events.length <= 1) return undefined
    const timer = setInterval(() => {
      setCurrent((prev) => (prev + 1) % events.length)
    }, interval)
    return () => clearInterval(timer)
  }, [autoPlay, isPaused, interval, events.length])

  const prevSlide = () => {
    setCurrent((prev) => (prev - 1 + events.length) % events.length)
  }

  const nextSlide = () => {
    setCurrent((prev) => (prev + 1) % events.length)
  }

  const handleRegister = (evt) => {
    setRegistered((prev) => ({ ...prev, [evt.id]: true }))
    setActiveModal(evt)
  }

  const currentEvent = events[current] || events[0]

  return (
    <div
      className="relative overflow-hidden rounded-2xl border border-forest-200 bg-white shadow-md dark:border-forest-800 dark:bg-forest-950"
      onMouseEnter={() => setIsPaused(true)}
      onMouseLeave={() => setIsPaused(false)}
    >
      {/* Slide Content */}
      <div className="relative min-h-[380px] sm:min-h-[320px] md:min-h-[290px] flex flex-col md:flex-row">
        {/* Visual Banner side */}
        <div className="relative h-48 md:h-auto md:w-2/5 overflow-hidden bg-forest-900">
          <img
            src={currentEvent.image}
            alt={currentEvent.title}
            className="h-full w-full object-cover opacity-90 transition-all duration-700 hover:scale-105"
          />
          <div className="absolute inset-0 bg-gradient-to-t from-forest-950/90 via-forest-950/30 to-transparent md:bg-gradient-to-r md:from-transparent md:to-forest-950/90" />
          <div className="absolute top-3 left-3 flex flex-wrap gap-2">
            <span className={`inline-flex items-center gap-1 rounded-full px-3 py-1 text-xs font-semibold shadow-sm ${currentEvent.badgeColor}`}>
              <Sparkles size={13} />
              {currentEvent.badge}
            </span>
          </div>
          <div className="absolute bottom-3 left-3 right-3 text-white">
            <p className="text-xs font-medium text-emerald-300">{currentEvent.category}</p>
            <p className="text-xs text-forest-200 truncate">{currentEvent.organizer}</p>
          </div>
        </div>

        {/* Text & Action side */}
        <div className="flex flex-1 flex-col justify-between p-5 md:p-6 bg-gradient-to-b from-white to-forest-50/40 dark:from-forest-900/40 dark:to-forest-950">
          <div>
            <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
              <span className="inline-flex items-center gap-1.5 rounded-md bg-forest-100 px-2.5 py-0.5 text-xs font-semibold text-forest-800 dark:bg-forest-800 dark:text-forest-100">
                <Calendar size={13} className="text-forest-600 dark:text-forest-300" />
                {currentEvent.date}
              </span>
              <span className="inline-flex items-center gap-1 text-xs text-forest-600 dark:text-forest-400">
                <Clock size={12} />
                {currentEvent.time}
              </span>
            </div>

            <h3 className="text-lg md:text-xl font-bold text-forest-900 dark:text-white line-clamp-2">
              {currentEvent.title}
            </h3>

            <p className="mt-2 text-xs md:text-sm text-forest-700 dark:text-forest-300 line-clamp-2 leading-relaxed">
              {currentEvent.description}
            </p>

            <div className="mt-3 flex items-start gap-1.5 text-xs text-forest-600 dark:text-forest-400">
              <MapPin size={14} className="mt-0.5 shrink-0 text-emerald-600" />
              <span className="truncate">{currentEvent.venue}</span>
            </div>

            {/* Highlights pills */}
            <div className="mt-3 flex flex-wrap gap-1.5">
              {currentEvent.benefits.map((b, idx) => (
                <span
                  key={idx}
                  className="rounded-full border border-forest-200 bg-white px-2.5 py-0.5 text-[11px] font-medium text-forest-700 shadow-2xs dark:border-forest-700 dark:bg-forest-800 dark:text-forest-200"
                >
                  ✓ {b}
                </span>
              ))}
            </div>
          </div>

          {/* Bottom Bar: RSVP and Action */}
          <div className="mt-4 pt-3 border-t border-forest-100 dark:border-forest-800 flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2 text-xs text-forest-600 dark:text-forest-400">
              <Users size={14} className="text-forest-500" />
              <span>
                <strong className="text-forest-800 dark:text-forest-200">{currentEvent.rsvpCount + (registered[currentEvent.id] ? 1 : 0)}</strong> farmers attending
              </span>
            </div>

            <div className="flex items-center gap-2">
              <Link
                to="/events"
                className="text-xs font-semibold text-forest-700 hover:text-forest-900 dark:text-forest-300 dark:hover:text-white"
              >
                All Events →
              </Link>
              <button
                type="button"
                onClick={() => handleRegister(currentEvent)}
                className={`inline-flex items-center gap-1.5 rounded-lg px-4 py-2 text-xs font-semibold shadow-xs transition-colors ${
                  registered[currentEvent.id]
                    ? 'bg-emerald-100 text-emerald-800 border border-emerald-300 dark:bg-emerald-950 dark:text-emerald-200'
                    : 'bg-emerald-600 text-white hover:bg-emerald-700 dark:bg-emerald-600 dark:hover:bg-emerald-500'
                }`}
              >
                <Ticket size={14} />
                {registered[currentEvent.id] ? 'Pass Confirmed ✓' : 'Book Free Pass'}
              </button>
            </div>
          </div>
        </div>
      </div>

      {/* Navigation Arrows */}
      <button
        type="button"
        onClick={prevSlide}
        aria-label="Previous event"
        className="absolute left-2 top-1/2 -translate-y-1/2 rounded-full bg-white/90 p-1.5 text-forest-800 shadow-md backdrop-blur-xs transition hover:bg-white dark:bg-forest-900/90 dark:text-forest-100"
      >
        <ChevronLeft size={18} />
      </button>
      <button
        type="button"
        onClick={nextSlide}
        aria-label="Next event"
        className="absolute right-2 top-1/2 -translate-y-1/2 rounded-full bg-white/90 p-1.5 text-forest-800 shadow-md backdrop-blur-xs transition hover:bg-white dark:bg-forest-900/90 dark:text-forest-100"
      >
        <ChevronRight size={18} />
      </button>

      {/* Dot Indicators */}
      <div className="absolute bottom-2 left-1/2 -translate-x-1/2 flex items-center gap-1.5 bg-forest-900/40 px-2 py-1 rounded-full backdrop-blur-xs">
        {events.map((_, idx) => (
          <button
            key={idx}
            type="button"
            onClick={() => setCurrent(idx)}
            aria-label={`Go to slide ${idx + 1}`}
            className={`h-2 rounded-full transition-all ${
              current === idx ? 'w-6 bg-emerald-400' : 'w-2 bg-white/60 hover:bg-white'
            }`}
          />
        ))}
      </div>

      {/* Confirmation Modal */}
      {activeModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4 backdrop-blur-xs animate-in fade-in">
          <div className="w-full max-w-md rounded-2xl bg-white p-6 shadow-2xl dark:bg-forest-900 border border-emerald-200 dark:border-forest-700">
            <div className="flex items-center gap-3">
              <div className="flex h-12 w-12 items-center justify-center rounded-full bg-emerald-100 text-emerald-700 dark:bg-emerald-900 dark:text-emerald-300">
                <Ticket size={24} />
              </div>
              <div>
                <h4 className="text-base font-bold text-forest-900 dark:text-white">Free Entry Pass Confirmed!</h4>
                <p className="text-xs text-forest-600 dark:text-forest-400">Pass ID: AGRI-EVT-{Math.floor(100000 + Math.random() * 900000)}</p>
              </div>
            </div>

            <div className="mt-4 rounded-xl bg-forest-50 p-4 text-xs dark:bg-forest-950 border border-forest-100 dark:border-forest-800 space-y-2">
              <p className="font-semibold text-forest-900 dark:text-white">{activeModal.title}</p>
              <p className="text-forest-600 dark:text-forest-400">📅 Date: {activeModal.date}</p>
              <p className="text-forest-600 dark:text-forest-400">📍 Venue: {activeModal.venue}</p>
              <p className="text-emerald-700 dark:text-emerald-400 font-medium">✓ SMS confirmation sent to your registered mobile number.</p>
            </div>

            <div className="mt-5 flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setActiveModal(null)}
                className="rounded-lg bg-emerald-600 px-4 py-2 text-xs font-semibold text-white shadow-xs hover:bg-emerald-700"
              >
                Done
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
