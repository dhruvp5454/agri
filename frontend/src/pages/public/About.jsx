import { useState } from 'react'
import { Link } from 'react-router-dom'
import {
  Sprout,
  CheckCircle2,
  Play,
  Volume2,
  Pause,
  Award,
  Users,
  Building2,
  ShieldCheck,
  TrendingUp,
  ArrowRight,
  Sparkles,
} from 'lucide-react'
import PublicNavbar from '../../components/public/PublicNavbar'
import PublicFooter from '../../components/public/PublicFooter'

export default function About() {
  const [playingAudio, setPlayingAudio] = useState(null)

  const toggleAudio = (id) => {
    if (playingAudio === id) {
      setPlayingAudio(null)
    } else {
      setPlayingAudio(id)
    }
  }

  return (
    <div className="min-h-screen bg-cream-50 text-forest-900 dark:bg-forest-950 dark:text-white">
      <PublicNavbar />

      <main className="mx-auto max-w-7xl px-4 py-8 sm:px-6 space-y-10">
        {/* Hero Section */}
        <div className="overflow-hidden rounded-2xl bg-gradient-to-r from-emerald-50 via-white to-forest-50 p-6 md:p-10 border border-forest-200/80 dark:border-forest-800 dark:bg-forest-900 shadow-xs flex flex-col md:flex-row items-center justify-between gap-6">
          <div className="max-w-xl space-y-3">
            <h1 className="text-3xl md:text-4xl font-extrabold tracking-tight text-forest-900 dark:text-white leading-tight">
              Empowering Farmers, <br />
              <span className="text-emerald-700 dark:text-emerald-400">Enriching Lives</span>
            </h1>
            <p className="text-sm md:text-base text-forest-700 dark:text-forest-300 leading-relaxed">
              We connect farmers with the right information, transparent markets, and certified agricultural experts to make farming profitable, sustainable, and reliable.
            </p>
          </div>

          <div className="relative h-56 w-full md:w-80 overflow-hidden rounded-2xl border border-forest-200 shadow-md">
            <img
              src="https://images.unsplash.com/photo-1592982537447-6f235b80eebe?auto=format&fit=crop&w=600&q=80"
              alt="Farmer using technology"
              className="h-full w-full object-cover"
            />
            <div className="absolute inset-0 bg-gradient-to-t from-forest-950/70 to-transparent" />
            <span className="absolute bottom-3 left-3 text-xs font-bold text-white bg-black/40 px-2.5 py-1 rounded-md backdrop-blur-xs">
              Gujarat & Across India 🇮🇳
            </span>
          </div>
        </div>

        {/* Our Story */}
        <div className="rounded-2xl border border-forest-200 bg-white p-6 md:p-8 shadow-xs dark:border-forest-800 dark:bg-forest-900 space-y-3">
          <span className="text-xs font-bold uppercase tracking-wider text-emerald-700 dark:text-emerald-400">
            About Our Mission
          </span>
          <h2 className="text-xl md:text-2xl font-bold text-forest-900 dark:text-white">
            Our Story
          </h2>
          <p className="text-sm text-forest-700 dark:text-forest-300 leading-relaxed max-w-4xl">
            AgriSathi started with one simple idea — to close the information and middleman gap farmers face every season. Smallholder farmers often struggle with erratic rainfall, unseasonal pest outbreaks, opaque mandi prices, and complicated government subsidy paperwork. Today, AgriSathi is a complete digital companion bringing together smart planning tools, trained AI disease models, full turnkey irrigation and well planning, cold storage networks, and government disaster relief under one unified login.
          </p>
        </div>

        {/* Timeline */}
        <div className="rounded-2xl border border-forest-200 bg-white p-6 shadow-xs dark:border-forest-800 dark:bg-forest-900 space-y-4">
          <h2 className="text-lg font-bold text-forest-900 dark:text-white">Our Journey</h2>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            {[
              { year: '2023', title: 'Idea & field research', desc: 'Surveyed 1,200+ farmers across Anand, Rajkot, and Mehsana.' },
              { year: '2024', title: 'Mandi price pilot', desc: 'Launched live APMC market tracker and trained crop model.' },
              { year: '2025', title: 'Voice assistant in Gujarati', desc: 'Introduced voice-first multilingual advisory in Gujarati and Hindi.' },
              { year: '2026', title: 'Farm tools & community', desc: 'Complete 27-tool operating system with subsidies, cold rooms, and insurance.' },
            ].map((step) => (
              <div key={step.year} className="rounded-xl bg-forest-50/70 p-4 dark:bg-forest-950 border border-forest-100 dark:border-forest-800">
                <span className="text-xl font-extrabold text-emerald-700 dark:text-emerald-400">{step.year}</span>
                <h3 className="mt-1 font-bold text-forest-900 dark:text-white text-xs">{step.title}</h3>
                <p className="mt-1 text-[11px] text-forest-600 dark:text-forest-400 leading-normal">{step.desc}</p>
              </div>
            ))}
          </div>
        </div>

        {/* Farmer Impact by Region */}
        <div className="rounded-2xl border border-forest-200 bg-white p-6 shadow-xs dark:border-forest-800 dark:bg-forest-900 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-lg font-bold text-forest-900 dark:text-white">Farmer Impact by Region</h2>
            <span className="text-xs text-forest-500">Active user adoption</span>
          </div>

          <div className="grid gap-4 sm:grid-cols-2 md:grid-cols-4">
            {[
              { region: 'Saurashtra', pct: 85, color: 'bg-emerald-600' },
              { region: 'North Gujarat', pct: 65, color: 'bg-teal-600' },
              { region: 'South Gujarat', pct: 50, color: 'bg-forest-600' },
              { region: 'Kutch', pct: 40, color: 'bg-green-700' },
            ].map((reg) => (
              <div key={reg.region} className="space-y-1.5">
                <div className="flex justify-between text-xs font-semibold text-forest-800 dark:text-forest-200">
                  <span>{reg.region}</span>
                  <span>{reg.pct}%</span>
                </div>
                <div className="h-2 w-full rounded-full bg-forest-100 dark:bg-forest-800 overflow-hidden">
                  <div className={`h-full ${reg.color}`} style={{ width: `${reg.pct}%` }} />
                </div>
              </div>
            ))}
          </div>
          <p className="text-[11px] text-forest-500 pt-1">Field cluster distribution — based on registered farmer land parcels.</p>
        </div>

        {/* Transparent Sustainability */}
        <div className="rounded-2xl border border-forest-200 bg-white p-6 shadow-xs dark:border-forest-800 dark:bg-forest-900 space-y-4">
          <h2 className="text-lg font-bold text-forest-900 dark:text-white">Transparent Sustainability</h2>
          <div className="grid gap-4 sm:grid-cols-3">
            <div className="rounded-xl border border-forest-100 bg-forest-50/50 p-4 dark:border-forest-800 dark:bg-forest-950 space-y-2">
              <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-emerald-100 text-emerald-700">
                <Sprout size={18} />
              </span>
              <h3 className="text-sm font-bold text-forest-900 dark:text-white">20. Water & Soil Sustainability Scorecard</h3>
              <p className="text-xs text-forest-600 dark:text-forest-400">
                Show real measurements and organic practices, not an unexplained greenwashing score.
              </p>
              <div className="flex gap-1.5 pt-1">
                <span className="rounded-md bg-white dark:bg-forest-900 px-2 py-0.5 text-[10px] font-semibold text-forest-700 border">Records</span>
                <span className="rounded-md bg-white dark:bg-forest-900 px-2 py-0.5 text-[10px] font-semibold text-forest-700 border">Intermediate</span>
              </div>
            </div>

            <div className="rounded-xl border border-forest-100 bg-forest-50/50 p-4 dark:border-forest-800 dark:bg-forest-950 space-y-2">
              <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-teal-100 text-teal-700">
                <CheckCircle2 size={18} />
              </span>
              <h3 className="text-sm font-bold text-forest-900 dark:text-white">10. Soil Passport</h3>
              <p className="text-xs text-forest-600 dark:text-forest-400">
                Digital soil history: pH, NPK nutrients, organic amendments, and multi-year fertility trends.
              </p>
              <div className="flex gap-1.5 pt-1">
                <span className="rounded-md bg-white dark:bg-forest-900 px-2 py-0.5 text-[10px] font-semibold text-forest-700 border">Records</span>
                <span className="rounded-md bg-white dark:bg-forest-900 px-2 py-0.5 text-[10px] font-semibold text-forest-700 border">Intermediate</span>
              </div>
            </div>

            <div className="rounded-xl border border-forest-100 bg-forest-50/50 p-4 dark:border-forest-800 dark:bg-forest-950 space-y-2">
              <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-forest-100 text-forest-700">
                <Award size={18} />
              </span>
              <h3 className="text-sm font-bold text-forest-900 dark:text-white">14. Produce Quality Passport</h3>
              <p className="text-xs text-forest-600 dark:text-forest-400">
                Harvest date, cold storage records, and pesticide residue compliance log for buyers.
              </p>
              <div className="flex gap-1.5 pt-1">
                <span className="rounded-md bg-white dark:bg-forest-900 px-2 py-0.5 text-[10px] font-semibold text-forest-700 border">Market</span>
                <span className="rounded-md bg-white dark:bg-forest-900 px-2 py-0.5 text-[10px] font-semibold text-forest-700 border">Intermediate</span>
              </div>
            </div>
          </div>
        </div>

        {/* Testimonials with Audio Listen button */}
        <div className="rounded-2xl border border-forest-200 bg-white p-6 shadow-xs dark:border-forest-800 dark:bg-forest-900 space-y-4">
          <h2 className="text-lg font-bold text-forest-900 dark:text-white">Farmer Voices (Testimonials)</h2>
          <div className="grid gap-4 sm:grid-cols-3">
            {[
              { id: 't1', name: 'Shila Patel', village: 'Anand', quote: 'The voice assistant answers in Gujarati and helped me spot cotton pests early before any major damage.', avatar: 'https://images.unsplash.com/photo-1544005313-94ddf0286df2?auto=format&fit=crop&w=150&q=80' },
              { id: 't2', name: 'Amit Solanki', village: 'Rajkot', quote: 'I compared selling now vs cold storage using the tool, and earned ₹45,000 extra on my cumin harvest.', avatar: 'https://images.unsplash.com/photo-1507003211169-0a1dd7228f2d?auto=format&fit=crop&w=150&q=80' },
              { id: 't3', name: 'Falguni Ben', village: 'Mehsana', quote: 'Applied for PM-KUSUM 90% solar pump subsidy through the portal; document verification completed in 15 days.', avatar: 'https://images.unsplash.com/photo-1573496359142-b8d87734a5a2?auto=format&fit=crop&w=150&q=80' },
            ].map((t) => (
              <div key={t.id} className="rounded-xl border border-forest-100 bg-forest-50/40 p-4 dark:border-forest-800 dark:bg-forest-950 flex flex-col justify-between">
                <div>
                  <div className="flex items-center gap-3 mb-2">
                    <img src={t.avatar} alt={t.name} className="h-10 w-10 rounded-full object-cover border-2 border-emerald-500 shadow-xs" />
                    <div>
                      <h3 className="font-bold text-forest-900 dark:text-white text-sm">{t.name}</h3>
                      <p className="text-[11px] text-forest-500 font-normal">{t.village}, Gujarat</p>
                    </div>
                  </div>
                  <p className="mt-2 text-xs text-forest-700 dark:text-forest-300 italic leading-relaxed">
                    "{t.quote}"
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => toggleAudio(t.id)}
                  className={`mt-4 inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold transition ${
                    playingAudio === t.id
                      ? 'bg-emerald-600 text-white shadow-xs'
                      : 'border border-forest-200 bg-white text-forest-700 hover:bg-forest-50 dark:border-forest-700 dark:bg-forest-900 dark:text-forest-200'
                  }`}
                >
                  {playingAudio === t.id ? <Pause size={12} /> : <Play size={12} />}
                  <span>{playingAudio === t.id ? 'Playing audio…' : '▶ Listen voice note'}</span>
                </button>
              </div>
            ))}
          </div>
        </div>

        {/* Certifications & Recognition */}
        <div className="rounded-2xl border border-forest-200 bg-white p-6 shadow-xs dark:border-forest-800 dark:bg-forest-900 space-y-3">
          <h2 className="text-sm font-bold uppercase tracking-wider text-forest-800 dark:text-forest-200">
            Trust & Certifications
          </h2>
          <div className="flex flex-wrap gap-2">
            <span className="rounded-lg border border-forest-200 bg-forest-50 px-3 py-1.5 text-xs font-semibold text-forest-800 dark:border-forest-700 dark:bg-forest-950 dark:text-forest-300">
              ✓ ISO 9001:2015 (Quality Agriculture Systems)
            </span>
            <span className="rounded-lg border border-forest-200 bg-forest-50 px-3 py-1.5 text-xs font-semibold text-forest-800 dark:border-forest-700 dark:bg-forest-950 dark:text-forest-300">
              ✓ ISO 27001 (Farmer Data Privacy & Encryption)
            </span>
            <span className="rounded-lg border border-forest-200 bg-forest-50 px-3 py-1.5 text-xs font-semibold text-forest-800 dark:border-forest-700 dark:bg-forest-950 dark:text-forest-300">
              ✓ Recognized by Startup India & Digital Krishi Mission
            </span>
          </div>
        </div>

        {/* Careers Card with Photo */}
        <div className="relative overflow-hidden rounded-2xl bg-gradient-to-r from-forest-900 via-forest-800 to-emerald-950 p-6 md:p-8 text-white shadow-sm flex flex-col md:flex-row items-center justify-between gap-6">
          <div className="max-w-xl space-y-2 z-10">
            <span className="rounded-full bg-emerald-500/20 px-3 py-0.5 text-[10px] font-bold text-emerald-300 border border-emerald-400/30">
              Field Opportunities
            </span>
            <h2 className="text-xl md:text-2xl font-black">Careers & Rural Partner Network</h2>
            <p className="text-xs md:text-sm text-forest-200 leading-relaxed">
              Join as an AgriSathi Mitra or Village Krishi Coordinator. Earn dignified income by helping local farmers digitize their soil tests, apply for solar subsidies, and upload disaster crop photos.
            </p>
            <div className="pt-2">
              <Link
                to="/contact"
                className="inline-flex items-center gap-1.5 rounded-xl bg-white px-5 py-2.5 text-xs font-bold text-forest-900 hover:bg-forest-50 shadow-md transition"
              >
                Join as AgriSathi Mitra →
              </Link>
            </div>
          </div>
          <div className="relative h-44 w-full md:w-64 rounded-xl overflow-hidden border border-emerald-500/30 shadow-md shrink-0">
            <img
              src="https://images.unsplash.com/photo-1595278069441-2cf29f8005a4?auto=format&fit=crop&w=400&q=80"
              alt="AgriSathi Mitra in field"
              className="h-full w-full object-cover"
            />
            <div className="absolute inset-0 bg-gradient-to-t from-black/60 to-transparent" />
            <span className="absolute bottom-2.5 left-2.5 text-[10px] font-bold text-white bg-emerald-900/80 px-2 py-0.5 rounded">
              AgriSathi Mitra Community
            </span>
          </div>
        </div>
      </main>

      <PublicFooter />
    </div>
  )
}
