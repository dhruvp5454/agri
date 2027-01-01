import { useState } from 'react'
import {
  Calendar,
  Clock,
  Filter,
  MapPin,
  Search,
  Sparkles,
  Ticket,
  Users,
  Video,
  Award,
  ChevronRight,
  ExternalLink,
} from 'lucide-react'
import EventCarousel, { DEFAULT_EVENTS } from '../../components/EventCarousel'

const ALL_EVENTS = [
  ...DEFAULT_EVENTS,
  {
    id: 'evt-5',
    title: 'State Krishi Mela & Dairy Livestock Championship',
    organizer: 'State Agriculture & Animal Husbandry Directorate',
    category: 'Government & Private Expo',
    date: '18 - 22 December 2026',
    time: '09:00 AM - 07:00 PM',
    venue: 'Agriculture University Grounds, Anand / Pune',
    badge: 'Cash Prizes for Farmers',
    badgeColor: 'bg-amber-600 text-white',
    image: 'https://images.unsplash.com/photo-1500595046743-cd271d694d30?auto=format&fit=crop&w=1200&q=80',
    description:
      'High-yield cattle breeds showcase, modern fodder harvesting equipment, silage making techniques, and dairy equipment subsidy stalls.',
    benefits: ['Free Veterinary Consultation', 'Pedigree Breed Auction', 'Direct Dairy Loan Sanctions'],
    rsvpCount: 6100,
  },
  {
    id: 'evt-6',
    title: 'Precision Drone Spraying & Variable Rate Tech Day',
    organizer: 'Bharat Drone Alliance & Agro Chemicals Guild',
    category: 'Hands-on Training',
    date: '08 January 2027',
    time: '10:30 AM - 04:00 PM',
    venue: 'District Agronomy Research Station & Live Paddy Fields',
    badge: 'DGCA Certified Pilot Demo',
    badgeColor: 'bg-teal-700 text-white',
    image: 'https://images.unsplash.com/photo-1527011046414-4781f1f94f8c?auto=format&fit=crop&w=1200&q=80',
    description:
      'Watch agriculture drones spray 1 acre in 7 minutes with 90% water savings. Hands-on controller simulator training for young farmers.',
    benefits: ['Fly a Demo Drone', 'Drone Subsidy Form Assistance (up to ₹5 Lakhs for FPOs)', 'Safety Protocols Guide'],
    rsvpCount: 2340,
  },
  {
    id: 'evt-7',
    title: 'National Pulse & Oilseed Productivity Conclave',
    organizer: 'National Agricultural Cooperative Marketing Federation (NAFED)',
    category: 'Storage & Market Linkage',
    date: '16 January 2027',
    time: '10:00 AM - 05:00 PM',
    venue: 'Central APMC Auditorium & Webcast',
    badge: 'MSP Procurement Direct',
    badgeColor: 'bg-emerald-800 text-white',
    image: 'https://images.unsplash.com/photo-1574943320219-553eb213f72d?auto=format&fit=crop&w=1200&q=80',
    description:
      'Direct purchase agreements with NAFED for Mustard, Gram (Chana) and Soybean at assured Minimum Support Price (MSP).',
    benefits: ['Instant Procurement Slot Booking', 'Direct Bank Payment Guarantee', 'Moisture Meter Testing'],
    rsvpCount: 3120,
  },
]

export default function EventsAnnouncements() {
  const [activeTab, setActiveTab] = useState('All')
  const [searchTerm, setSearchTerm] = useState('')
  const [selectedEvent, setSelectedEvent] = useState(null)
  const [bookedEvents, setBookedEvents] = useState({})

  const categories = ['All', 'Government & Private Expo', 'Special Subsidy Camp', 'Hands-on Training', 'Storage & Market Linkage']

  const filteredEvents = ALL_EVENTS.filter((evt) => {
    const matchesTab = activeTab === 'All' || evt.category === activeTab
    const matchesSearch =
      evt.title.toLowerCase().includes(searchTerm.toLowerCase()) ||
      evt.description.toLowerCase().includes(searchTerm.toLowerCase()) ||
      evt.venue.toLowerCase().includes(searchTerm.toLowerCase())
    return matchesTab && matchesSearch
  })

  const handleBook = (event) => {
    setBookedEvents((prev) => ({ ...prev, [event.id]: true }))
    setSelectedEvent(event)
  }

  return (
    <div className="space-y-6">
      {/* Header Banner */}
      <div className="rounded-2xl bg-gradient-to-r from-forest-900 via-forest-800 to-emerald-900 p-6 md:p-8 text-white shadow-lg">
        <div className="max-w-3xl">
          <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-500/20 px-3 py-1 text-xs font-semibold text-emerald-300 backdrop-blur-xs">
            <Sparkles size={14} />
            Live Agricultural Announcements & Exhibitions
          </span>
          <h1 className="mt-3 text-2xl md:text-3xl font-extrabold tracking-tight">
            Kisan Event & Announcement Hub 🎪
          </h1>
          <p className="mt-2 text-sm md:text-base text-forest-100/90 leading-relaxed">
            Stay updated with all upcoming Government Kisan Melas, Krishi Vigyan Kendra workshops, private agro-tech exhibitions, and on-spot subsidy sanction drives across your state and country.
          </p>
        </div>
      </div>

      {/* Featured Slideshow */}
      <div>
        <div className="mb-3 flex items-center justify-between">
          <h2 className="text-base font-bold text-forest-900 dark:text-white flex items-center gap-2">
            <span className="flex h-2.5 w-2.5 rounded-full bg-emerald-500 animate-pulse" />
            Featured Announcements & Mega Drives
          </h2>
          <span className="text-xs text-forest-500">Auto-rotating slideshow</span>
        </div>
        <EventCarousel events={DEFAULT_EVENTS} />
      </div>

      {/* Filter and Search Bar */}
      <div className="flex flex-col gap-4 rounded-xl border border-forest-200 bg-white p-4 shadow-xs md:flex-row md:items-center md:justify-between dark:border-forest-800 dark:bg-forest-900">
        <div className="flex flex-wrap gap-1.5">
          {categories.map((cat) => (
            <button
              key={cat}
              type="button"
              onClick={() => setActiveTab(cat)}
              className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                activeTab === cat
                  ? 'bg-forest-700 text-white shadow-xs'
                  : 'bg-forest-50 text-forest-700 hover:bg-forest-100 dark:bg-forest-800 dark:text-forest-200 dark:hover:bg-forest-700'
              }`}
            >
              {cat}
            </button>
          ))}
        </div>

        <div className="relative w-full md:w-72">
          <Search size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-forest-400" />
          <input
            type="text"
            placeholder="Search events, cities, topics..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            className="w-full rounded-lg border border-forest-200 bg-white py-1.5 pl-9 pr-3 text-xs text-forest-900 placeholder:text-forest-400 focus:border-emerald-500 focus:outline-hidden dark:border-forest-700 dark:bg-forest-950 dark:text-white"
          />
        </div>
      </div>

      {/* Event Cards Grid */}
      <div className="grid gap-5 md:grid-cols-2 lg:grid-cols-3">
        {filteredEvents.map((event) => (
          <div
            key={event.id}
            className="flex flex-col justify-between overflow-hidden rounded-xl border border-forest-200 bg-white shadow-xs transition hover:shadow-md dark:border-forest-800 dark:bg-forest-900"
          >
            <div>
              <div className="relative h-44 overflow-hidden bg-forest-900">
                <img
                  src={event.image}
                  alt={event.title}
                  className="h-full w-full object-cover transition-transform duration-500 hover:scale-105"
                />
                <span className={`absolute top-3 left-3 rounded-md px-2.5 py-0.5 text-xs font-semibold shadow-xs ${event.badgeColor}`}>
                  {event.badge}
                </span>
                <div className="absolute bottom-2 right-2 rounded-md bg-black/60 px-2 py-0.5 text-[11px] font-medium text-white backdrop-blur-xs">
                  {event.category}
                </div>
              </div>

              <div className="p-4 space-y-2.5">
                <div className="flex items-center justify-between text-xs text-forest-600 dark:text-forest-400">
                  <span className="flex items-center gap-1 font-semibold text-emerald-700 dark:text-emerald-400">
                    <Calendar size={13} />
                    {event.date}
                  </span>
                  <span className="flex items-center gap-1">
                    <Clock size={12} />
                    {event.time}
                  </span>
                </div>

                <h3 className="text-base font-bold text-forest-900 dark:text-white line-clamp-2">
                  {event.title}
                </h3>

                <p className="text-xs text-forest-600 dark:text-forest-300 line-clamp-2">
                  {event.description}
                </p>

                <div className="flex items-start gap-1 text-xs text-forest-500 dark:text-forest-400">
                  <MapPin size={13} className="mt-0.5 shrink-0 text-emerald-600" />
                  <span className="truncate">{event.venue}</span>
                </div>

                {/* Key Benefits */}
                <div className="space-y-1 pt-1 border-t border-forest-100 dark:border-forest-800">
                  <p className="text-[11px] font-bold text-forest-700 dark:text-forest-300">Farmer Benefits:</p>
                  {event.benefits.slice(0, 2).map((b, idx) => (
                    <p key={idx} className="text-[11px] text-forest-600 dark:text-forest-400 flex items-center gap-1">
                      <span className="text-emerald-600 font-bold">✓</span> {b}
                    </p>
                  ))}
                </div>
              </div>
            </div>

            {/* Bottom Card Footer */}
            <div className="border-t border-forest-100 bg-forest-50/50 p-4 dark:border-forest-800 dark:bg-forest-950 flex items-center justify-between">
              <span className="text-xs text-forest-600 dark:text-forest-400 flex items-center gap-1">
                <Users size={13} />
                <strong>{event.rsvpCount + (bookedEvents[event.id] ? 1 : 0)}</strong> attending
              </span>

              <button
                type="button"
                onClick={() => handleBook(event)}
                className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold shadow-xs transition ${
                  bookedEvents[event.id]
                    ? 'bg-emerald-100 text-emerald-800 border border-emerald-300 dark:bg-emerald-950 dark:text-emerald-200'
                    : 'bg-emerald-600 text-white hover:bg-emerald-700'
                }`}
              >
                <Ticket size={13} />
                {bookedEvents[event.id] ? 'Pass Booked ✓' : 'Book Free Pass'}
              </button>
            </div>
          </div>
        ))}
      </div>

      {/* Booking Pass Modal */}
      {selectedEvent && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4 backdrop-blur-xs animate-in fade-in">
          <div className="w-full max-w-lg rounded-2xl bg-white p-6 shadow-2xl dark:bg-forest-900 border border-emerald-300 dark:border-forest-700">
            <div className="flex items-center justify-between border-b border-forest-100 pb-3 dark:border-forest-800">
              <div className="flex items-center gap-2 text-emerald-700 dark:text-emerald-400 font-bold text-base">
                <Ticket size={20} />
                Official Farmer E-Pass Issued
              </div>
              <span className="rounded-full bg-emerald-100 px-2.5 py-0.5 text-xs font-bold text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300">
                Confirmed ✓
              </span>
            </div>

            <div className="mt-4 space-y-3">
              <div className="rounded-xl bg-forest-50 p-4 dark:bg-forest-950 border border-forest-200 dark:border-forest-800">
                <h4 className="font-bold text-forest-900 dark:text-white text-sm">{selectedEvent.title}</h4>
                <p className="text-xs text-forest-600 dark:text-forest-400 mt-1">Organized by: {selectedEvent.organizer}</p>
                <div className="mt-3 grid grid-cols-2 gap-2 text-xs">
                  <div>
                    <span className="text-forest-400 block">Date</span>
                    <strong className="text-forest-800 dark:text-forest-200">{selectedEvent.date}</strong>
                  </div>
                  <div>
                    <span className="text-forest-400 block">Timing</span>
                    <strong className="text-forest-800 dark:text-forest-200">{selectedEvent.time}</strong>
                  </div>
                  <div className="col-span-2">
                    <span className="text-forest-400 block">Venue</span>
                    <strong className="text-forest-800 dark:text-forest-200">{selectedEvent.venue}</strong>
                  </div>
                </div>
              </div>

              <div className="rounded-lg border border-dashed border-emerald-400 bg-emerald-50/50 p-3 text-center dark:bg-emerald-950/20">
                <p className="text-xs font-mono font-bold text-emerald-800 dark:text-emerald-300">
                  PASS CODE: PASS-AGRI-{Math.floor(10000000 + Math.random() * 90000000)}
                </p>
                <p className="text-[11px] text-forest-600 dark:text-forest-400 mt-1">
                  Show this digital pass at the entrance gate for priority free entry & official kit.
                </p>
              </div>
            </div>

            <div className="mt-5 flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setSelectedEvent(null)}
                className="rounded-lg bg-emerald-600 px-5 py-2 text-xs font-semibold text-white shadow-xs hover:bg-emerald-700"
              >
                Close & Save to Phone
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
