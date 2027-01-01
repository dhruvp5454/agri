import { useState } from 'react'
import { Link } from 'react-router-dom'
import {
  Droplets,
  Package,
  Wrench,
  Headset,
  FlaskConical,
  Calculator,
  Images,
  Warehouse,
  ScrollText,
  Map,
  Compass,
  Umbrella,
  ShieldAlert,
  Sparkles,
  ArrowRight,
  Search,
  CheckCircle2,
  Calendar,
  MessageCircle,
} from 'lucide-react'
import PublicNavbar from '../../components/public/PublicNavbar'
import PublicFooter from '../../components/public/PublicFooter'

const SMART_FEATURES = [
  { id: 1, title: '1. Digital Twin of a Farm', category: 'Plan', level: 'Advanced', desc: 'See crops, soil, sensors, irrigation history and growth stage per field; compare decisions before applying.', to: '/twin' },
  { id: 2, title: '2. Crop Stress Early-Warning Map', category: 'Monitor', level: 'Advanced', desc: 'Zone map showing which area to inspect first based on moisture and NDVI canopy signals.', to: '/twin' },
  { id: 3, title: '3. Voice-First Gujarati Assistant', category: 'AI', level: 'Intermediate', desc: 'Speak in Gujarati or Hindi, hear answers, ask follow-up questions about crops and pests.', to: '/assistant' },
  { id: 4, title: '4. Sell-or-Store Decision Assistant', category: 'Market', level: 'Advanced', desc: 'Compare selling now vs storing with costs, quality loss and price uncertainty trends.', to: '/cold-storage-solutions' },
  { id: 5, title: '5. Crop Health Timeline', category: 'Monitor', level: 'Intermediate', desc: 'Upload photos over time with symptoms and automated treatment suggestions.', to: '/crops' },
  { id: 6, title: '6. Water Budget for Every Field', category: 'Plan', level: 'Intermediate', desc: 'Estimated crop water demand vs actual irrigation schedule and recorded rainfall.', to: '/irrigation-packages' },
  { id: 7, title: '7. Pest Risk Forecast', category: 'Monitor', level: 'Advanced', desc: 'Explains why pest/fungal risk is elevated and specific scout check guidelines.', to: '/alerts' },
  { id: 8, title: '8. Farm Memory & Learning', category: 'Records', level: 'Intermediate', desc: 'Searchable history of seasons, cost-split records, fertilizer doses, and yields.', to: '/learning' },
  { id: 9, title: '9. Smart Input Planner', category: 'Plan', level: 'Intermediate', desc: 'Seed and fertilizer quantities calculated from area; tracks owned inventory.', to: '/planner' },
  { id: 10, title: '10. Soil Passport', category: 'Records', level: 'Intermediate', desc: 'Digital soil test history: pH, NPK nutrients, organic carbon, and amendments.', to: '/soil' },
  { id: 11, title: '11. Harvest Readiness Planner', category: 'Plan', level: 'Intermediate', desc: 'Estimated harvest window; plan labor, transport crates, and advance buyers.', to: '/planning' },
  { id: 12, title: '12. Community Resource Sharing', category: 'Community', level: 'Intermediate', desc: 'Share machinery, labor, transport and bulk input purchases with neighboring farmers.', to: '/community' },
  { id: 13, title: '13. Storage Loss Prevention', category: 'Market', level: 'Intermediate', desc: 'Log moisture and inspections, threshold decay alerts, and nearby cold rooms.', to: '/cold-storage-solutions' },
  { id: 14, title: '14. Produce Quality Passport', category: 'Market', level: 'Intermediate', desc: 'Harvest date, grading, and storage evidence per lot for premium market buyers.', to: '/trace' },
  { id: 15, title: '15. What-If Farm Simulator', category: 'Plan', level: 'Advanced', desc: 'Simulate crop rotation, irrigation delays, and price sensitivity before investing.', to: '/twin' },
  { id: 16, title: '16. Offline Farm Notebook', category: 'Records', level: 'Intermediate', desc: 'Record without internet signal; sync automatically with conflict handling.', to: '/offline' },
  { id: 17, title: '17. Responsible Treatment Log', category: 'Records', level: 'Intermediate', desc: 'Log pesticide observations, dosage, waiting periods, and safety intervals.', to: '/tasks' },
  { id: 18, title: '18. Crop Loss Evidence Builder', category: 'Support', level: 'Intermediate', desc: 'Dated disaster photos, records, and weather into an official claim report.', to: '/crop-relief' },
  { id: 19, title: '19. Scheme & Deadline Tracker', category: 'Support', level: 'Intermediate', desc: 'Match schemes, list documents, track official application deadlines and DBT.', to: '/subsidies' },
  { id: 20, title: '20. Water & Soil Sustainability Scorecard', category: 'Records', level: 'Intermediate', desc: 'Show real measurements and conservation methods, not an unexplained score.', to: '/analytics' },
  // Brand New Additions
  { id: 21, title: '21. Smart Irrigation Turnkey Packages', category: 'New Solutions', level: 'Turnkey', desc: 'All methods (Drip, Sprinkler, Rain Gun) with pipes, labour, water & electric connection.', to: '/irrigation-packages' },
  { id: 22, title: '22. Well Construction (Kuvo) Estimator', category: 'New Solutions', level: 'Turnkey', desc: 'Enter diameter & depth to calculate water Liters, RCC rings, bricks, labour, and days.', to: '/well-construction' },
  { id: 23, title: '23. A-to-Z Subsidies 1-Click Portal', category: 'New Solutions', level: 'Government', desc: 'PM-KUSUM 90% solar, drip, tractors & polyhouses with 1-click form & DBT tracking.', to: '/subsidies' },
  { id: 24, title: '24. Multi-Crop Insurance Explorer', category: 'New Solutions', level: 'All Crops', desc: 'Subsidized risk cover for Kharif, Rabi & Horticulture crops; pay only 1.5% to 2%.', to: '/crop-insurance-plans' },
  { id: 25, title: '25. On-Farm Mini Cold Room Builder', category: 'New Solutions', level: 'Turnkey', desc: 'Stop crop decay: custom cold rooms with PUF panels, compressor HP & 40% NHB subsidy.', to: '/cold-storage-solutions' },
  { id: 26, title: '26. Destroyed Crop Relief & 72h SDRF Claim', category: 'New Solutions', level: 'Emergency', desc: 'Disaster photo upload, automated loss assessment, government SDRF & free seeds.', to: '/crop-relief' },
  { id: 27, title: '27. Live Kisan Events & Mela Slideshow', category: 'New Solutions', level: 'Live', desc: 'Upcoming government and private exhibitions, workshops and subsidy drive camps.', to: '/events' },
]

export default function Services() {
  const [activeCategory, setActiveCategory] = useState('All')

  // Interactive Water Budget state
  const [fieldArea, setFieldArea] = useState(2)
  const [cropType, setCropType] = useState('Cotton')
  const [rainThisWeek, setRainThisWeek] = useState(10)
  const [waterResult, setWaterResult] = useState(null)

  // Interactive Input Planner state
  const [inputArea, setInputArea] = useState(2)
  const [seedRate, setSeedRate] = useState(4)
  const [fertilizerRate, setFertilizerRate] = useState(50)
  const [alreadyOwned, setAlreadyOwned] = useState(20)
  const [inputResult, setInputResult] = useState(null)

  // Ask expert modal
  const [isExpertModalOpen, setIsExpertModalOpen] = useState(false)
  const [expertSubmitted, setExpertSubmitted] = useState(false)

  const categories = ['All', 'Plan', 'Monitor', 'Market', 'Records', 'Community', 'Support', 'AI', 'New Solutions']

  const filteredFeatures = SMART_FEATURES.filter(
    (f) => activeCategory === 'All' || f.category === activeCategory
  )

  const handleEstimateWater = (e) => {
    e.preventDefault()
    // 1 mm rain on 1 acre = ~4,047 Liters
    const cropDemandPerAcre = cropType === 'Cotton' ? 28000 : cropType === 'Wheat' ? 22000 : 35000 // Litres/week
    const totalDemand = cropDemandPerAcre * fieldArea
    const rainContribution = rainThisWeek * 4047 * fieldArea
    const netDeficit = Math.max(0, totalDemand - rainContribution)
    const hoursPumping = (netDeficit / 15000).toFixed(1) // 5HP pump ~15,000 LPH

    setWaterResult({
      totalDemand: Math.round(totalDemand),
      rainContribution: Math.round(rainContribution),
      netDeficit: Math.round(netDeficit),
      hoursPumping,
    })
  }

  const handleCalculateInputs = (e) => {
    e.preventDefault()
    const totalSeed = inputArea * seedRate
    const totalFertilizerGross = inputArea * fertilizerRate
    const netFertilizerPurchase = Math.max(0, totalFertilizerGross - alreadyOwned)

    setInputResult({
      totalSeed,
      totalFertilizerGross,
      netFertilizerPurchase,
      estimatedCost: totalSeed * 450 + netFertilizerPurchase * 30, // seed ₹450/kg, fert ₹30/kg
    })
  }

  const handleAskExpert = (e) => {
    e.preventDefault()
    setExpertSubmitted(true)
    setTimeout(() => {
      setExpertSubmitted(false)
      setIsExpertModalOpen(false)
    }, 2500)
  }

  return (
    <div className="min-h-screen bg-cream-50 text-forest-900 dark:bg-forest-950 dark:text-white">
      <PublicNavbar />

      <main className="mx-auto max-w-7xl px-4 py-8 sm:px-6 space-y-10">
        {/* Hero Section */}
        <div className="overflow-hidden rounded-2xl bg-gradient-to-r from-emerald-50 via-white to-forest-50 p-6 md:p-10 border border-forest-200/80 dark:border-forest-800 dark:bg-forest-900 shadow-xs flex flex-col md:flex-row items-center justify-between gap-6">
          <div className="max-w-xl space-y-3">
            <h1 className="text-3xl md:text-4xl font-extrabold tracking-tight text-forest-900 dark:text-white leading-tight">
              Services
            </h1>
            <p className="text-sm md:text-base text-forest-700 dark:text-forest-300 leading-relaxed">
              Everything you need for successful farming — all 27 smart tools to plan, monitor, sell, construct, and protect your crop.
            </p>
            <div className="flex flex-wrap gap-2 pt-1 text-xs">
              <span className="rounded-full bg-emerald-100 px-3 py-1 font-semibold text-emerald-800 dark:bg-emerald-950 dark:text-emerald-200">
                ✓ Trusted & Certified
              </span>
              <span className="rounded-full bg-forest-100 px-3 py-1 font-semibold text-forest-800 dark:bg-forest-800 dark:text-forest-200">
                ✓ Verified Services
              </span>
              <span className="rounded-full bg-teal-100 px-3 py-1 font-semibold text-teal-800 dark:bg-teal-950 dark:text-teal-200">
                ✓ Expert Agronomist Support
              </span>
            </div>
          </div>

          <div className="relative h-56 w-full md:w-80 overflow-hidden rounded-2xl border border-forest-200 shadow-md">
            <img
              src="https://images.unsplash.com/photo-1592982537447-6f235b80eebe?auto=format&fit=crop&w=600&q=80"
              alt="Farmer managing farm digitally"
              className="h-full w-full object-cover"
            />
          </div>
        </div>

        {/* Featured 8 Service Cards (2 Rows of 4) */}
        <div>
          <h2 className="text-lg font-bold text-forest-900 dark:text-white mb-4">Featured Farm Services</h2>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {[
              { title: 'Equipment rentals', desc: 'Tractors, rotavators, drone sprayers with verified rates', to: '/equipment', image: 'https://images.unsplash.com/photo-1589923188900-85dae523342b?auto=format&fit=crop&w=400&q=80' },
              { title: 'Expert consultation', desc: 'Consult registered agronomists with photo evidence', to: '/consultations', image: 'https://images.unsplash.com/photo-1625246333195-78d9c38ad449?auto=format&fit=crop&w=400&q=80' },
              { title: 'Soil & crop planning', desc: 'Lab test nutrient tracking & AI crop selection model', to: '/soil', image: 'https://images.unsplash.com/photo-1500937386664-56d1dfef3854?auto=format&fit=crop&w=400&q=80' },
              { title: 'Smart Irrigation Packages', desc: 'Turnkey Drip, Sprinkler, and Solar DC pumps setup', to: '/irrigation-packages', image: 'https://images.unsplash.com/photo-1563514227147-6d2ff665a6a0?auto=format&fit=crop&w=400&q=80' },
              { title: 'Well Construction (Kuvo)', desc: 'Water capacity in Liters, RCC rings, bricks & costs', to: '/well-construction', image: 'https://images.unsplash.com/photo-1500595046743-cd271d694d30?auto=format&fit=crop&w=400&q=80' },
              { title: 'Crop disease support', desc: 'Instant leaf photo diagnosis with 38 disease classes', to: '/disease-detection', image: 'https://images.unsplash.com/photo-1595974482597-4b8da8879bc5?auto=format&fit=crop&w=400&q=80' },
              { title: 'Cold Storage & Builder', desc: 'Prevent crop rotting + custom on-farm cold rooms', to: '/cold-storage-solutions', image: 'https://images.unsplash.com/photo-1586528116311-ad8dd3c8310d?auto=format&fit=crop&w=400&q=80' },
              { title: 'A-to-Z Govt Subsidies', desc: 'PM-KUSUM 90% solar, drip, tractors & DBT tracking', to: '/subsidies', image: 'https://images.unsplash.com/photo-1509391365360-2e959784a276?auto=format&fit=crop&w=400&q=80' },
            ].map((srv) => (
              <div key={srv.title} className="flex flex-col justify-between overflow-hidden rounded-xl border border-forest-200 bg-white shadow-xs dark:border-forest-800 dark:bg-forest-900 transition hover:shadow-md">
                <div className="h-32 overflow-hidden bg-forest-950">
                  <img src={srv.image} alt={srv.title} className="h-full w-full object-cover transition hover:scale-105" />
                </div>
                <div className="p-3.5 space-y-1.5 flex-1 flex flex-col justify-between">
                  <div>
                    <h3 className="font-bold text-forest-900 dark:text-white text-xs">{srv.title}</h3>
                    <p className="text-[11px] text-forest-600 dark:text-forest-400 mt-1 line-clamp-2">{srv.desc}</p>
                  </div>
                  <Link
                    to={srv.to}
                    className="mt-2 inline-flex items-center justify-center rounded-lg bg-forest-700 py-1.5 text-center text-xs font-semibold text-white hover:bg-forest-800 dark:bg-emerald-600"
                  >
                    Explore / Book now
                  </Link>
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* All 27 Smart Features Directory */}
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-xl font-bold text-forest-900 dark:text-white">All 27 Smart Features</h2>
              <p className="text-xs text-forest-600 dark:text-forest-400">Complete suite of digital agriculture tools</p>
            </div>

            {/* Filter Pills */}
            <div className="flex flex-wrap gap-1 rounded-xl bg-forest-50 p-1 dark:bg-forest-900 border border-forest-200 dark:border-forest-800">
              {categories.map((cat) => (
                <button
                  key={cat}
                  type="button"
                  onClick={() => setActiveCategory(cat)}
                  className={`rounded-lg px-2.5 py-1 text-xs font-semibold transition ${
                    activeCategory === cat
                      ? 'bg-forest-700 text-white shadow-2xs dark:bg-emerald-600'
                      : 'text-forest-700 hover:text-forest-900 dark:text-forest-300'
                  }`}
                >
                  {cat}
                </button>
              ))}
            </div>
          </div>

          {/* Cards Grid */}
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {filteredFeatures.map((feat) => (
              <div
                key={feat.id}
                className="flex flex-col justify-between rounded-xl border border-forest-200 bg-white p-3.5 shadow-2xs dark:border-forest-800 dark:bg-forest-900 hover:border-emerald-500 transition"
              >
                <div>
                  <div className="flex items-center justify-between">
                    <span className="flex h-7 w-7 items-center justify-center rounded-md bg-forest-100 text-forest-800 dark:bg-forest-800 dark:text-forest-200 font-bold text-xs">
                      {feat.id}
                    </span>
                    <div className="flex gap-1 text-[10px]">
                      <span className="rounded-md bg-forest-50 dark:bg-forest-950 px-1.5 py-0.5 font-semibold text-forest-700 border">
                        {feat.category}
                      </span>
                      <span className="rounded-md bg-emerald-50 dark:bg-emerald-950 px-1.5 py-0.5 font-bold text-emerald-800 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800">
                        {feat.level}
                      </span>
                    </div>
                  </div>

                  <h3 className="mt-2.5 font-bold text-forest-900 dark:text-white text-xs leading-snug">
                    {feat.title}
                  </h3>

                  <p className="mt-1.5 text-[11px] text-forest-600 dark:text-forest-400 line-clamp-3 leading-relaxed">
                    {feat.desc}
                  </p>
                </div>

                <div className="mt-3 pt-2 border-t border-forest-100 dark:border-forest-800 flex items-center justify-between text-[11px]">
                  <label className="flex items-center gap-1.5 text-forest-500 cursor-pointer text-[10px]">
                    <input type="checkbox" className="rounded-xs text-emerald-600" />
                    <span>Compare</span>
                  </label>
                  <Link to={feat.to} className="font-semibold text-emerald-700 hover:text-emerald-800 dark:text-emerald-400">
                    Open →
                  </Link>
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* 2 Interactive Mini Widgets (Water Budget & Input Planner) */}
        <div className="grid gap-6 md:grid-cols-2">
          {/* Water Budget Calculator */}
          <div className="rounded-2xl border border-forest-200 bg-white p-5 shadow-xs dark:border-forest-800 dark:bg-forest-900 space-y-4">
            <div className="flex items-center gap-2 border-b border-forest-100 pb-3 dark:border-forest-800">
              <Droplets className="text-emerald-600" size={18} />
              <div>
                <h3 className="font-bold text-forest-900 dark:text-white text-sm">💧 Water Budget for Every Field</h3>
                <p className="text-[11px] text-forest-500">Calculate net irrigation demand based on rainfall</p>
              </div>
            </div>

            <form onSubmit={handleEstimateWater} className="space-y-3 text-xs">
              <div>
                <label className="block font-semibold text-forest-700 dark:text-forest-300 mb-1">
                  Field Area (Acre)
                </label>
                <input
                  type="number"
                  step="0.5"
                  value={fieldArea}
                  onChange={(e) => setFieldArea(Number(e.target.value))}
                  className="w-full rounded-lg border border-forest-200 bg-white p-2 text-xs text-forest-900 dark:border-forest-700 dark:bg-forest-950 dark:text-white"
                />
              </div>

              <div>
                <label className="block font-semibold text-forest-700 dark:text-forest-300 mb-1">
                  Crop
                </label>
                <select
                  value={cropType}
                  onChange={(e) => setCropType(e.target.value)}
                  className="w-full rounded-lg border border-forest-200 bg-white p-2 text-xs text-forest-900 dark:border-forest-700 dark:bg-forest-950 dark:text-white"
                >
                  <option>Cotton</option>
                  <option>Wheat</option>
                  <option>Tomato</option>
                  <option>Groundnut</option>
                  <option>Paddy</option>
                </select>
              </div>

              <div>
                <label className="block font-semibold text-forest-700 dark:text-forest-300 mb-1">
                  Rain this week (mm)
                </label>
                <input
                  type="number"
                  value={rainThisWeek}
                  onChange={(e) => setRainThisWeek(Number(e.target.value))}
                  className="w-full rounded-lg border border-forest-200 bg-white p-2 text-xs text-forest-900 dark:border-forest-700 dark:bg-forest-950 dark:text-white"
                />
              </div>

              <button
                type="submit"
                className="rounded-lg bg-forest-700 px-4 py-2 text-xs font-semibold text-white shadow-xs hover:bg-forest-800 dark:bg-emerald-600"
              >
                Estimate Water Need
              </button>
            </form>

            {waterResult && (
              <div className="rounded-xl bg-forest-50 p-3 text-xs dark:bg-forest-950 space-y-1.5 border border-forest-200 dark:border-forest-800">
                <div className="flex justify-between">
                  <span>Weekly Crop Water Need:</span>
                  <strong>{waterResult.totalDemand.toLocaleString()} Litres</strong>
                </div>
                <div className="flex justify-between text-emerald-700 dark:text-emerald-400">
                  <span>Rainfall Natural Contribution:</span>
                  <strong>- {waterResult.rainContribution.toLocaleString()} Litres</strong>
                </div>
                <div className="border-t border-forest-200 pt-1 flex justify-between font-bold text-forest-900 dark:text-white">
                  <span>Net Pump Irrigation Deficit:</span>
                  <span className="text-emerald-700 dark:text-emerald-400">{waterResult.netDeficit.toLocaleString()} Litres</span>
                </div>
                <p className="text-[10px] text-forest-500 pt-1">
                  Run 5HP pump for approximately <strong>{waterResult.hoursPumping} hours</strong> this week.
                </p>
              </div>
            )}
          </div>

          {/* Smart Input Planner */}
          <div className="rounded-2xl border border-forest-200 bg-white p-5 shadow-xs dark:border-forest-800 dark:bg-forest-900 space-y-4">
            <div className="flex items-center gap-2 border-b border-forest-100 pb-3 dark:border-forest-800">
              <Package className="text-emerald-600" size={18} />
              <div>
                <h3 className="font-bold text-forest-900 dark:text-white text-sm">📦 Smart Input Planner</h3>
                <p className="text-[11px] text-forest-500">Calculate seed & fertilizer purchases without waste</p>
              </div>
            </div>

            <form onSubmit={handleCalculateInputs} className="space-y-3 text-xs">
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="block font-semibold text-forest-700 dark:text-forest-300 mb-1">
                    Area (Acre)
                  </label>
                  <input
                    type="number"
                    value={inputArea}
                    onChange={(e) => setInputArea(Number(e.target.value))}
                    className="w-full rounded-lg border border-forest-200 bg-white p-2 text-xs text-forest-900 dark:border-forest-700 dark:bg-forest-950 dark:text-white"
                  />
                </div>
                <div>
                  <label className="block font-semibold text-forest-700 dark:text-forest-300 mb-1">
                    Seed Rate (kg/acre)
                  </label>
                  <input
                    type="number"
                    value={seedRate}
                    onChange={(e) => setSeedRate(Number(e.target.value))}
                    className="w-full rounded-lg border border-forest-200 bg-white p-2 text-xs text-forest-900 dark:border-forest-700 dark:bg-forest-950 dark:text-white"
                  />
                </div>
              </div>

              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="block font-semibold text-forest-700 dark:text-forest-300 mb-1">
                    Fertilizer (kg/acre)
                  </label>
                  <input
                    type="number"
                    value={fertilizerRate}
                    onChange={(e) => setFertilizerRate(Number(e.target.value))}
                    className="w-full rounded-lg border border-forest-200 bg-white p-2 text-xs text-forest-900 dark:border-forest-700 dark:bg-forest-950 dark:text-white"
                  />
                </div>
                <div>
                  <label className="block font-semibold text-forest-700 dark:text-forest-300 mb-1">
                    Already Owned (kg)
                  </label>
                  <input
                    type="number"
                    value={alreadyOwned}
                    onChange={(e) => setAlreadyOwned(Number(e.target.value))}
                    className="w-full rounded-lg border border-forest-200 bg-white p-2 text-xs text-forest-900 dark:border-forest-700 dark:bg-forest-950 dark:text-white"
                  />
                </div>
              </div>

              <button
                type="submit"
                className="rounded-lg bg-forest-700 px-4 py-2 text-xs font-semibold text-white shadow-xs hover:bg-forest-800 dark:bg-emerald-600"
              >
                Calculate Input Quantity
              </button>
            </form>

            {inputResult && (
              <div className="rounded-xl bg-forest-50 p-3 text-xs dark:bg-forest-950 space-y-1.5 border border-forest-200 dark:border-forest-800">
                <div className="flex justify-between">
                  <span>Total Seed Required:</span>
                  <strong>{inputResult.totalSeed} kg</strong>
                </div>
                <div className="flex justify-between">
                  <span>Total Fertilizer Required:</span>
                  <strong>{inputResult.totalFertilizerGross} kg</strong>
                </div>
                <div className="border-t border-forest-200 pt-1 flex justify-between font-bold text-forest-900 dark:text-white">
                  <span>Net Fertilizer to Purchase:</span>
                  <span className="text-emerald-700 dark:text-emerald-400">{inputResult.netFertilizerPurchase} kg</span>
                </div>
                <p className="text-[10px] text-forest-500 pt-1">
                  Estimated input cost: <strong>₹{inputResult.estimatedCost.toLocaleString()}</strong>
                </p>
              </div>
            )}
          </div>
        </div>

        {/* Forum & Expert Help */}
        <div className="rounded-2xl border border-forest-200 bg-white p-6 shadow-xs dark:border-forest-800 dark:bg-forest-900 space-y-4">
          <h2 className="text-lg font-bold text-forest-900 dark:text-white">Forum & Expert Help</h2>
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="rounded-xl bg-forest-50/70 p-4 dark:bg-forest-950 border border-forest-100 dark:border-forest-800 flex flex-col justify-between">
              <div>
                <div className="flex items-center gap-2.5 mb-2">
                  <img
                    src="https://images.unsplash.com/photo-1507003211169-0a1dd7228f2d?auto=format&fit=crop&w=120&q=80"
                    alt="Ramesh Patel"
                    className="h-9 w-9 rounded-full object-cover border-2 border-emerald-500"
                  />
                  <div>
                    <span className="text-xs font-bold text-emerald-800 dark:text-emerald-300">Ramesh — Rajkot</span>
                    <p className="text-[10px] text-forest-500">Groundnut Farmer · 8 Acres</p>
                  </div>
                </div>
                <p className="mt-1 text-xs text-forest-700 dark:text-forest-300 font-medium leading-relaxed">
                  "Yellow patches on groundnut after rain - any advice?"
                </p>
                <p className="mt-2 text-[11px] text-forest-500">12 replies from agronomists and peer farmers</p>
              </div>
              <Link to="/community" className="mt-3 text-xs font-bold text-emerald-700 hover:text-emerald-800">
                View discussion thread →
              </Link>
            </div>

            <div className="rounded-xl bg-forest-50/70 p-4 dark:bg-forest-950 border border-forest-100 dark:border-forest-800 flex flex-col justify-between">
              <div>
                <div className="flex items-center gap-2.5 mb-2">
                  <img
                    src="https://images.unsplash.com/photo-1534528741775-53994a69daeb?auto=format&fit=crop&w=120&q=80"
                    alt="Dr. Patel Agronomist"
                    className="h-9 w-9 rounded-full object-cover border-2 border-teal-500"
                  />
                  <div>
                    <span className="text-xs font-bold text-forest-900 dark:text-white">Ask the Experts</span>
                    <p className="text-[10px] text-forest-500">Anand Agricultural University Panel</p>
                  </div>
                </div>
                <p className="mt-1 text-xs text-forest-700 dark:text-forest-300 leading-relaxed">
                  Share photos and records; university certified agronomists reply within 24 hours.
                </p>
              </div>
              <button
                type="button"
                onClick={() => setIsExpertModalOpen(true)}
                className="mt-3 w-fit rounded-lg bg-emerald-600 px-4 py-1.5 text-xs font-semibold text-white shadow-xs hover:bg-emerald-700"
              >
                Ask now
              </button>
            </div>
          </div>
        </div>
      </main>

      {/* Ask Expert Modal */}
      {isExpertModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4 backdrop-blur-xs animate-in fade-in">
          <div className="w-full max-w-md rounded-2xl bg-white p-6 shadow-2xl dark:bg-forest-900 border border-emerald-300 dark:border-forest-700">
            {expertSubmitted ? (
              <div className="py-4 text-center space-y-3">
                <CheckCircle2 size={36} className="mx-auto text-emerald-600" />
                <h3 className="font-bold text-forest-900 dark:text-white text-base">Question Submitted!</h3>
                <p className="text-xs text-forest-600 dark:text-forest-400">
                  Our agronomy expert will review your query and reply within 24 hours via SMS and Portal.
                </p>
              </div>
            ) : (
              <form onSubmit={handleAskExpert} className="space-y-3 text-xs">
                <h3 className="text-base font-bold text-forest-900 dark:text-white">Ask an Agronomy Expert</h3>
                <div>
                  <label className="block font-semibold text-forest-700 dark:text-forest-300 mb-1">Your Question / Crop Problem</label>
                  <textarea
                    rows={3}
                    required
                    placeholder="Describe crop symptoms, yellowing, pest damage..."
                    className="w-full rounded-lg border border-forest-200 bg-white p-2 text-xs text-forest-900 dark:border-forest-700 dark:bg-forest-950 dark:text-white"
                  />
                </div>
                <div>
                  <label className="block font-semibold text-forest-700 dark:text-forest-300 mb-1">Phone Number (for SMS reply)</label>
                  <input
                    type="tel"
                    required
                    defaultValue="+91 98765 43210"
                    className="w-full rounded-lg border border-forest-200 bg-white p-2 text-xs text-forest-900 dark:border-forest-700 dark:bg-forest-950 dark:text-white"
                  />
                </div>
                <div className="flex justify-end gap-2 pt-2">
                  <button
                    type="button"
                    onClick={() => setIsExpertModalOpen(false)}
                    className="rounded-lg border px-3 py-1.5 text-xs text-forest-700 dark:text-forest-300"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    className="rounded-lg bg-emerald-600 px-4 py-1.5 text-xs font-semibold text-white shadow-xs hover:bg-emerald-700"
                  >
                    Send to Experts
                  </button>
                </div>
              </form>
            )}
          </div>
        </div>
      )}

      <PublicFooter />
    </div>
  )
}
