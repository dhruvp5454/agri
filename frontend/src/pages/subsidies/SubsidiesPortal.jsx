import { useEffect, useState } from 'react'
import {
  FileCheck2,
  Sparkles,
  Search,
  Filter,
  CheckCircle2,
  Clock,
  UploadCloud,
  FileText,
  BadgeIndianRupee,
  Building2,
  ChevronRight,
  ShieldCheck,
  Check,
  AlertCircle,
  HelpCircle,
  ArrowRight,
  Download,
} from 'lucide-react'
import { intake } from '../../services'
import { normalizeError, resolveMediaUrl } from '../../services/api'
import { useAuth } from '../../context/AuthContext'
import { loadIntakeRefs, rememberIntakeRef } from '../../utils/intakeRefs'

const SUBSIDIES_DATA = [
  {
    id: 'sub-kusum',
    title: 'PM-KUSUM: Solar Agricultural Pump Subsidy',
    authority: 'Ministry of New & Renewable Energy (MNRE)',
    type: 'Central + State Govt',
    category: 'Irrigation & Solar',
    subsidyPercent: 'Up to 90%',
    maxAmount: '₹2,70,000',
    farmerShare: 'Only 10% upfront',
    badge: 'Highest Demand',
    badgeColor: 'bg-emerald-600 text-white',
    description:
      'Installation of 3HP, 5HP and 7.5HP standalone DC solar water pumps for farmers with no grid electricity or erratic power. Sell surplus power back to the grid.',
    eligibility: ['Own agricultural land', 'No existing electric pump on same borewell', 'Valid water source (well/borewell/pond)'],
    documentsRequired: ['Aadhaar Card', '7/12 & 8A Land Record', 'Bank Passbook / Cancelled Cheque', 'Water source verification certificate', 'Passport size photo'],
    processingTime: '21 to 30 Days',
  },
  {
    id: 'sub-pdmc',
    title: 'Per Drop More Crop (PDMC) - Drip & Sprinkler Subsidy',
    authority: 'Department of Agriculture & Farmers Welfare',
    type: 'Central Govt',
    category: 'Irrigation & Solar',
    subsidyPercent: '55% to 70%',
    maxAmount: '₹55,000 / hectare',
    farmerShare: '30% - 45%',
    badge: 'Instant Sanction',
    badgeColor: 'bg-teal-700 text-white',
    description:
      'Capital subsidy on micro-irrigation hardware including ISI mainline pipes, inline drippers, screen/disc filters, venturi fertilizer injectors, and sprinkler sets.',
    eligibility: ['Small and marginal farmers (< 2 hectares get 55-70%)', 'Large farmers (> 2 hectares get 45%)', 'Any recognized crop'],
    documentsRequired: ['7/12 Land Extract', 'Aadhaar Card', 'Bank Account details', 'Quotation from authorized irrigation dealer', 'Soil/Water test report'],
    processingTime: '15 to 20 Days',
  },
  {
    id: 'sub-smam',
    title: 'SMAM: Farm Machinery & Equipment Subsidy',
    authority: 'Sub-Mission on Agricultural Mechanization',
    type: 'Central + State Govt',
    category: 'Farm Machinery',
    subsidyPercent: '40% to 50%',
    maxAmount: '₹1,50,000 to ₹5,00,000',
    farmerShare: '50% - 60%',
    badge: 'Tractors & Tools',
    badgeColor: 'bg-forest-700 text-white',
    description:
      'Financial subsidy for purchasing Tractors, Rotavators, Power Tillers, Seed Drills, Laser Land Levelers, Drone Sprayers, and Chaff Cutters.',
    eligibility: ['Any farmer holding cultivated land', 'One machinery benefit per category in 5 years', 'FPOs get up to 80% on Custom Hiring Centers'],
    documentsRequired: ['Aadhaar Card', 'Land Record Khatauni', 'Bank Passbook', 'Authorized Manufacturer Invoice Proforma', 'Caste Certificate (if SC/ST/OBC for higher tier)'],
    processingTime: '25 to 35 Days',
  },
  {
    id: 'sub-midh',
    title: 'MIDH: Polyhouse, Shade Net & Cold Storage Subsidy',
    authority: 'National Horticulture Mission (NHM / MIDH)',
    type: 'Central Govt',
    category: 'Horticulture & Polyhouse',
    subsidyPercent: '50%',
    maxAmount: '₹7,50,000 to ₹25,00,000',
    farmerShare: '50% (Bank Loan assisted)',
    badge: 'High Value Crops',
    badgeColor: 'bg-emerald-800 text-white',
    description:
      'Capital incentive for constructing naturally ventilated polyhouses, shade net structures, plastic mulching, and on-farm mini cold rooms for fruits and vegetables.',
    eligibility: ['Minimum 500 sq. meter for shade net / polyhouse', 'Horticultural crops (tomato, capsicum, cucumber, flowers, strawberry)'],
    documentsRequired: ['Detailed Project Report (DPR)', '7/12 Land Title with non-encumbrance certificate', 'Bank Consent / Loan sanction letter', 'Technical engineering drawing'],
    processingTime: '40 to 60 Days',
  },
  {
    id: 'sub-pkvy',
    title: 'Paramparagat Krishi Vikas Yojana (PKVY) - Organic Farming',
    authority: 'National Mission on Sustainable Agriculture',
    type: 'Central Govt',
    category: 'Seeds & Organic',
    subsidyPercent: '100% Grant',
    maxAmount: '₹50,000 / hectare',
    farmerShare: '₹0 (Full Govt Grant)',
    badge: 'Zero Chemical',
    badgeColor: 'bg-lime-700 text-white',
    description:
      'Complete financial assistance of ₹50,000 per hectare for 3 years: ₹31,000 directly transferred to farmer for bio-seeds, bio-fertilizers, and organic manure.',
    eligibility: ['Farmer adopting organic practices without synthetic chemicals', 'Part of a 20-farmer cluster (50 acres)'],
    documentsRequired: ['Aadhaar Card', 'Land title certificate', 'Cluster group nomination form', 'Bank details'],
    processingTime: '14 to 21 Days',
  },
  {
    id: 'sub-pvt-jain',
    title: 'Private Industry Drip Exchange & Solar Upgrade Rebate',
    authority: 'Private Agro Consortium (Jain / Netafim / Mahindra)',
    type: 'Private Agribusiness',
    category: 'Irrigation & Solar',
    subsidyPercent: '25% Direct Rebate',
    maxAmount: '₹28,000 / acre',
    farmerShare: '75%',
    badge: 'Immediate Dealer Discount',
    badgeColor: 'bg-teal-600 text-white',
    description:
      'Private company incentive for upgrading old choked drip lines with new anti-clogging driplines and smart automated solenoid valves. Can be combined with govt subsidy.',
    eligibility: ['Any farmer trading in old drip pipes or buying new automation modules', 'Instant spot discount at certified dealerships'],
    documentsRequired: ['Aadhaar Card', 'Old purchase bill or farm photo', 'Contact number'],
    processingTime: 'Same Day (Instant)',
  },
  {
    id: 'sub-ahidf',
    title: 'Dairy & Animal Husbandry Infrastructure Fund (AHIDF)',
    authority: 'Department of Animal Husbandry & Dairying',
    type: 'Central Govt',
    category: 'Livestock & Dairy',
    subsidyPercent: '3% Interest Subvention + 25% Capital Credit',
    maxAmount: 'Up to ₹20 Lakhs',
    farmerShare: '10% to 15%',
    badge: 'Milk & Cattle',
    badgeColor: 'bg-emerald-700 text-white',
    description:
      'Assistance to dairy farmers and milk societies for setting up modern automated milking machines, bulk milk chillers, cattle feed plants, and silage balers.',
    eligibility: ['Dairy farmers with 5+ cattle or milk cooperative societies', 'Private milk entrepreneurs'],
    documentsRequired: ['Animal Health & Tagging records', 'Shed / land ownership record', 'Bank loan application', 'KYC Documents'],
    processingTime: '30 to 45 Days',
  },
]

const STATUS_BADGE = {
  submitted: 'bg-blue-100 text-blue-800 border-blue-300 dark:bg-blue-950 dark:text-blue-200',
  survey_queued: 'bg-amber-100 text-amber-800 border-amber-300 dark:bg-amber-950 dark:text-amber-200',
  sanctioned: 'bg-teal-100 text-teal-800 border-teal-300 dark:bg-teal-950 dark:text-teal-200',
  disbursed: 'bg-emerald-100 text-emerald-800 border-emerald-300 dark:bg-emerald-950 dark:text-emerald-200',
}

function mapSubsidyRow(row) {
  return {
    id: row.reference_code,
    title: row.subsidy_title,
    appliedDate: row.created_at ? new Date(row.created_at).toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric' }) : 'Just now',
    status: row.status_label || row.status,
    statusColor: STATUS_BADGE[row.status] || STATUS_BADGE.submitted,
    step: row.step || 1,
    sanctionedAmount: row.sanctioned_amount || 'Pending assessment',
    applicantName: row.applicant_name,
    supportingDocumentUrl: resolveMediaUrl(row.supporting_document_url),
  }
}

export default function SubsidiesPortal() {
  const { user, isAuthenticated } = useAuth()
  const [activeCategory, setActiveCategory] = useState('All')
  const [searchTerm, setSearchTerm] = useState('')
  const [activeTab, setActiveTab] = useState('explore') // 'explore' | 'applications'
  const [selectedSubsidy, setSelectedSubsidy] = useState(null)
  const [appliedSubsidies, setAppliedSubsidies] = useState([])
  const [loadingApps, setLoadingApps] = useState(true)

  // Form states for modal
  const fullName = user ? `${user.first_name || ''} ${user.last_name || ''}`.trim() || user.username : ''
  const [applicantName, setApplicantName] = useState(fullName)
  const [aadhaar, setAadhaar] = useState('')
  const [landArea, setLandArea] = useState('')
  const [phone, setPhone] = useState('')
  const [supportingDoc, setSupportingDoc] = useState(null)
  const [declarationAccepted, setDeclarationAccepted] = useState(true)
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [submitError, setSubmitError] = useState('')
  const [applicationSuccess, setApplicationSuccess] = useState(null)

  useEffect(() => {
    if (fullName && !applicantName) setApplicantName(fullName)
  }, [fullName, applicantName])

  useEffect(() => {
    let cancelled = false
    setLoadingApps(true)
    intake.subsidies
      .list(loadIntakeRefs('subsidies'))
      .then((rows) => {
        if (!cancelled) setAppliedSubsidies(rows.map(mapSubsidyRow))
      })
      .catch(() => {
        if (!cancelled) setAppliedSubsidies([])
      })
      .finally(() => {
        if (!cancelled) setLoadingApps(false)
      })
    return () => {
      cancelled = true
    }
  }, [isAuthenticated])

  const categories = ['All', 'Irrigation & Solar', 'Farm Machinery', 'Horticulture & Polyhouse', 'Seeds & Organic', 'Livestock & Dairy']

  const filteredSubsidies = SUBSIDIES_DATA.filter((sub) => {
    const matchesCat = activeCategory === 'All' || sub.category === activeCategory
    const matchesSearch =
      sub.title.toLowerCase().includes(searchTerm.toLowerCase()) ||
      sub.description.toLowerCase().includes(searchTerm.toLowerCase()) ||
      sub.authority.toLowerCase().includes(searchTerm.toLowerCase())
    return matchesCat && matchesSearch
  })

  const handleSubmitApplication = async (e) => {
    e.preventDefault()
    if (!selectedSubsidy || isSubmitting) return
    setIsSubmitting(true)
    setSubmitError('')

    try {
      const created = await intake.subsidies.submit({
        subsidy_id: selectedSubsidy.id,
        subsidy_title: selectedSubsidy.title,
        authority: selectedSubsidy.authority,
        sanctioned_amount: selectedSubsidy.maxAmount,
        applicant_name: applicantName.trim(),
        aadhaar_number: aadhaar.trim(),
        land_area: landArea.trim(),
        phone: phone.trim(),
        documents: selectedSubsidy.documentsRequired,
        supporting_document: supportingDoc || undefined,
        declaration_accepted: declarationAccepted,
      })
      rememberIntakeRef('subsidies', created.reference_code)
      setAppliedSubsidies((prev) => [mapSubsidyRow(created), ...prev])
      setApplicationSuccess(created.reference_code)
      setSupportingDoc(null)
    } catch (err) {
      setSubmitError(normalizeError(err).message)
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <div className="space-y-6">
      {/* Hero Banner */}
      <div className="rounded-2xl bg-gradient-to-r from-forest-900 via-forest-800 to-emerald-900 p-6 md:p-8 text-white shadow-lg">
        <div className="max-w-3xl">
          <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-500/20 px-3 py-1 text-xs font-semibold text-emerald-300 backdrop-blur-xs">
            <FileCheck2 size={14} />
            Direct Agriculture Benefits & Grants
          </span>
          <h1 className="mt-3 text-2xl md:text-3xl font-extrabold tracking-tight">
            A-to-Z Government & Private Subsidies Portal 🏛️
          </h1>
          <p className="mt-2 text-sm md:text-base text-forest-100/90 leading-relaxed">
            No more running to government offices or agents. Discover all Central, State, and Private subsidies for solar pumps, drip systems, tractors, polyhouses, and seeds. Apply online with a single form and track your DBT direct bank transfer in real-time.
          </p>
        </div>
      </div>

      {/* Top Tabs: Browse vs My Applications */}
      <div className="flex border-b border-forest-200 dark:border-forest-800 text-sm font-semibold">
        <button
          type="button"
          onClick={() => setActiveTab('explore')}
          className={`flex items-center gap-2 border-b-2 px-5 py-3 transition ${
            activeTab === 'explore'
              ? 'border-emerald-600 text-emerald-700 dark:border-emerald-400 dark:text-emerald-300'
              : 'border-transparent text-forest-600 hover:text-forest-900 dark:text-forest-400 dark:hover:text-white'
          }`}
        >
          <Sparkles size={16} />
          Explore All Subsidies ({SUBSIDIES_DATA.length})
        </button>
        <button
          type="button"
          onClick={() => setActiveTab('applications')}
          className={`flex items-center gap-2 border-b-2 px-5 py-3 transition ${
            activeTab === 'applications'
              ? 'border-emerald-600 text-emerald-700 dark:border-emerald-400 dark:text-emerald-300'
              : 'border-transparent text-forest-600 hover:text-forest-900 dark:text-forest-400 dark:hover:text-white'
          }`}
        >
          <Clock size={16} />
          My Applied Subsidies ({appliedSubsidies.length})
        </button>
      </div>

      {activeTab === 'explore' ? (
        <div className="space-y-6">
          {/* Filter Bar */}
          <div className="flex flex-col gap-4 rounded-xl border border-forest-200 bg-white p-4 shadow-xs md:flex-row md:items-center md:justify-between dark:border-forest-800 dark:bg-forest-900">
            <div className="flex flex-wrap gap-1.5">
              {categories.map((cat) => (
                <button
                  key={cat}
                  type="button"
                  onClick={() => setActiveCategory(cat)}
                  className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                    activeCategory === cat
                      ? 'bg-forest-700 text-white shadow-xs'
                      : 'bg-forest-50 text-forest-700 hover:bg-forest-100 dark:bg-forest-800 dark:text-forest-200'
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
                placeholder="Search subsidy, scheme, tool..."
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                className="w-full rounded-lg border border-forest-200 bg-white py-1.5 pl-9 pr-3 text-xs text-forest-900 placeholder:text-forest-400 focus:border-emerald-500 focus:outline-hidden dark:border-forest-700 dark:bg-forest-950 dark:text-white"
              />
            </div>
          </div>

          {/* Subsidies Grid */}
          <div className="grid gap-5 md:grid-cols-2">
            {filteredSubsidies.map((sub) => (
              <div
                key={sub.id}
                className="flex flex-col justify-between rounded-xl border border-forest-200 bg-white p-5 shadow-xs transition hover:shadow-md dark:border-forest-800 dark:bg-forest-900"
              >
                <div>
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className={`rounded-md px-2.5 py-0.5 text-xs font-bold ${sub.badgeColor}`}>
                      {sub.badge}
                    </span>
                    <span className="text-xs font-semibold text-forest-600 dark:text-forest-400">
                      🏛️ {sub.type}
                    </span>
                  </div>

                  <h3 className="mt-2 text-base font-bold text-forest-900 dark:text-white">
                    {sub.title}
                  </h3>
                  <p className="text-xs text-forest-500 dark:text-forest-400 font-medium">
                    {sub.authority}
                  </p>

                  <p className="mt-2 text-xs text-forest-700 dark:text-forest-300 leading-relaxed">
                    {sub.description}
                  </p>

                  {/* Highlights Box */}
                  <div className="mt-4 grid grid-cols-3 gap-2 rounded-lg bg-forest-50/70 p-3 text-center dark:bg-forest-950 border border-forest-100 dark:border-forest-800">
                    <div>
                      <span className="text-[10px] text-forest-500 block">Subsidy Share</span>
                      <strong className="text-xs font-extrabold text-emerald-700 dark:text-emerald-400">
                        {sub.subsidyPercent}
                      </strong>
                    </div>
                    <div>
                      <span className="text-[10px] text-forest-500 block">Max Benefit</span>
                      <strong className="text-xs font-extrabold text-forest-900 dark:text-white">
                        {sub.maxAmount}
                      </strong>
                    </div>
                    <div>
                      <span className="text-[10px] text-forest-500 block">Farmer Share</span>
                      <strong className="text-xs font-extrabold text-forest-700 dark:text-forest-300">
                        {sub.farmerShare}
                      </strong>
                    </div>
                  </div>

                  {/* Required Documents Preview */}
                  <div className="mt-3 space-y-1 text-xs">
                    <span className="font-bold text-forest-800 dark:text-forest-200 text-[11px] block">
                      Required Documents ({sub.documentsRequired.length}):
                    </span>
                    <p className="text-[11px] text-forest-600 dark:text-forest-400 line-clamp-1">
                      {sub.documentsRequired.join(' · ')}
                    </p>
                  </div>
                </div>

                {/* Footer Action */}
                <div className="mt-5 pt-3 border-t border-forest-100 dark:border-forest-800 flex items-center justify-between">
                  <span className="text-xs text-forest-500 flex items-center gap-1">
                    <Clock size={13} /> Processing: {sub.processingTime}
                  </span>

                  <button
                    type="button"
                    onClick={() => {
                      setSelectedSubsidy(sub)
                      setApplicationSuccess(null)
                    }}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-4 py-2 text-xs font-semibold text-white shadow-xs hover:bg-emerald-700 transition"
                  >
                    <span>Apply Online Now</span>
                    <ArrowRight size={13} />
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      ) : (
        /* My Applications Tab */
        <div className="space-y-4">
          <div className="rounded-xl border border-forest-200 bg-white p-5 shadow-xs dark:border-forest-800 dark:bg-forest-900">
            <h2 className="text-base font-bold text-forest-900 dark:text-white mb-4">
              Your Saved Subsidy Applications & Status
            </h2>

            {loadingApps ? (
              <p className="py-6 text-center text-xs text-forest-500">Loading your submitted applications…</p>
            ) : appliedSubsidies.length === 0 ? (
              <div className="rounded-xl border border-dashed border-forest-200 bg-forest-50/40 p-6 text-center text-xs text-forest-600 dark:border-forest-700 dark:bg-forest-950 dark:text-forest-400">
                No subsidy applications saved yet. Choose a scheme from <strong>Explore All Subsidies</strong> to apply.
              </div>
            ) : (
            <div className="space-y-4">
              {appliedSubsidies.map((app) => (
                <div
                  key={app.id}
                  className="rounded-xl border border-forest-200 bg-forest-50/40 p-4 dark:border-forest-700 dark:bg-forest-950 space-y-3"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <span className="font-mono text-xs font-bold text-forest-500">
                        {app.id}
                      </span>
                      <h3 className="font-bold text-forest-900 dark:text-white text-sm">
                        {app.title}
                      </h3>
                      <p className="text-xs text-forest-500">Applied on: {app.appliedDate}</p>
                    </div>

                    <div className="text-right">
                      <span className={`inline-flex rounded-full border px-3 py-1 text-xs font-bold ${app.statusColor}`}>
                        {app.status}
                      </span>
                      <p className="mt-1 text-xs font-semibold text-forest-700 dark:text-forest-300">
                        Sanctioned Grant: <strong className="text-emerald-700 dark:text-emerald-400">{app.sanctionedAmount}</strong>
                      </p>
                    </div>
                  </div>

                  {/* 4-Step Progress Bar */}
                  <div className="pt-2">
                    <div className="grid grid-cols-4 gap-2 text-center text-[11px] font-semibold">
                      <div className={app.step >= 1 ? 'text-emerald-700 dark:text-emerald-400' : 'text-forest-400'}>
                        1. Documents Uploaded
                      </div>
                      <div className={app.step >= 2 ? 'text-emerald-700 dark:text-emerald-400' : 'text-forest-400'}>
                        2. Krishi Officer Survey
                      </div>
                      <div className={app.step >= 3 ? 'text-emerald-700 dark:text-emerald-400' : 'text-forest-400'}>
                        3. Sanction Letter
                      </div>
                      <div className={app.step >= 4 ? 'text-emerald-700 dark:text-emerald-400' : 'text-forest-400'}>
                        4. DBT Bank Credit
                      </div>
                    </div>
                    <div className="relative mt-2 h-2 rounded-full bg-forest-200 dark:bg-forest-800 overflow-hidden">
                      <div
                        className="h-full bg-emerald-600 transition-all duration-500"
                        style={{ width: `${(app.step / 4) * 100}%` }}
                      />
                    </div>
                  </div>
                </div>
              ))}
            </div>
            )}
          </div>
        </div>
      )}

      {/* Online Application Modal */}
      {selectedSubsidy && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4 backdrop-blur-xs animate-in fade-in">
          <div className="w-full max-w-lg rounded-2xl bg-white p-6 shadow-2xl dark:bg-forest-900 border border-emerald-300 dark:border-forest-700 max-h-[90vh] overflow-y-auto">
            {applicationSuccess ? (
              <div className="py-6 text-center space-y-4">
                <div className="mx-auto flex h-16 w-16 items-center justify-center rounded-full bg-emerald-100 text-emerald-600 dark:bg-emerald-950 dark:text-emerald-300">
                  <CheckCircle2 size={40} />
                </div>
                <div>
                  <h3 className="text-xl font-extrabold text-forest-900 dark:text-white">
                    Subsidy Application Submitted! 🎉
                  </h3>
                  <p className="text-xs text-forest-600 dark:text-forest-400 mt-1">
                    Your application for <strong>{selectedSubsidy.title}</strong> has been registered directly on the DBT government nodal server.
                  </p>
                </div>

                <div className="rounded-xl border border-dashed border-emerald-400 bg-emerald-50/60 p-4 font-mono text-center dark:bg-emerald-950/30">
                  <p className="text-xs text-emerald-800 dark:text-emerald-300 font-bold">
                    OFFICIAL ACKNOWLEDGEMENT ID
                  </p>
                  <p className="text-lg font-black text-emerald-900 dark:text-emerald-100 mt-1">
                    {applicationSuccess}
                  </p>
                  <p className="text-[11px] text-forest-600 dark:text-forest-400 mt-1">
                    Saved under 'My Applied Subsidies'. SMS tracking update sent.
                  </p>
                </div>

                <button
                  type="button"
                  onClick={() => {
                    setSelectedSubsidy(null)
                    setActiveTab('applications')
                  }}
                  className="w-full rounded-xl bg-emerald-600 py-3 text-xs font-bold text-white shadow-md hover:bg-emerald-700"
                >
                  Track Application in My Subsidies →
                </button>
              </div>
            ) : (
              <form onSubmit={handleSubmitApplication} className="space-y-4">
                <div className="border-b border-forest-100 pb-3 dark:border-forest-800">
                  <span className="rounded-md bg-emerald-100 px-2 py-0.5 text-[11px] font-bold text-emerald-800 dark:bg-emerald-950 dark:text-emerald-200">
                    Online DBT Application
                  </span>
                  <h3 className="text-base font-bold text-forest-900 dark:text-white mt-1">
                    {selectedSubsidy.title}
                  </h3>
                  <p className="text-xs text-forest-500">{selectedSubsidy.authority}</p>
                </div>

                {/* Pre-filled info */}
                <div className="grid grid-cols-2 gap-3 text-xs">
                  <div>
                    <label className="block font-semibold text-forest-700 dark:text-forest-300 mb-1">
                      Applicant Name
                    </label>
                    <input
                      type="text"
                      placeholder="e.g. Ramesh Patel"
                      value={applicantName}
                      onChange={(e) => setApplicantName(e.target.value)}
                      required
                      className="w-full rounded-lg border border-forest-200 bg-white p-2 text-xs text-forest-900 dark:border-forest-700 dark:bg-forest-950 dark:text-white"
                    />
                  </div>
                  <div>
                    <label className="block font-semibold text-forest-700 dark:text-forest-300 mb-1">
                      Aadhaar / Kisan ID
                    </label>
                    <input
                      type="text"
                      placeholder="e.g. XXXX XXXX 4892"
                      value={aadhaar}
                      onChange={(e) => setAadhaar(e.target.value)}
                      required
                      className="w-full rounded-lg border border-forest-200 bg-white p-2 text-xs text-forest-900 dark:border-forest-700 dark:bg-forest-950 dark:text-white"
                    />
                  </div>
                </div>

                <div className="grid grid-cols-2 gap-3 text-xs">
                  <div>
                    <label className="block text-xs font-semibold text-forest-700 dark:text-forest-300 mb-1">
                      Cultivated Land Holding
                    </label>
                    <input
                      type="text"
                      placeholder="e.g. 3.5 Acres, Survey 42"
                      value={landArea}
                      onChange={(e) => setLandArea(e.target.value)}
                      required
                      className="w-full rounded-lg border border-forest-200 bg-white p-2 text-xs text-forest-900 dark:border-forest-700 dark:bg-forest-950 dark:text-white"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-forest-700 dark:text-forest-300 mb-1">
                      Mobile Number
                    </label>
                    <input
                      type="tel"
                      placeholder="+91 98765 43210"
                      value={phone}
                      onChange={(e) => setPhone(e.target.value)}
                      className="w-full rounded-lg border border-forest-200 bg-white p-2 text-xs text-forest-900 dark:border-forest-700 dark:bg-forest-950 dark:text-white"
                    />
                  </div>
                </div>

                {/* Required Documents Checklist + Optional File Upload */}
                <div>
                  <label className="block text-xs font-bold text-forest-800 dark:text-forest-200 mb-2">
                    Required Documents & Optional Upload (PDF / JPG / PNG, max 5 MB):
                  </label>
                  <div className="space-y-1.5 rounded-xl bg-forest-50 p-3 dark:bg-forest-950 border border-forest-100 dark:border-forest-800 text-xs">
                    {selectedSubsidy.documentsRequired.map((doc) => (
                      <div key={doc} className="flex items-center gap-1.5 text-forest-700 dark:text-forest-300">
                        <CheckCircle2 size={13} className="text-emerald-600 shrink-0" />
                        <span>{doc}</span>
                      </div>
                    ))}
                    <div className="pt-2 mt-2 border-t border-forest-200/70 dark:border-forest-800">
                      <input
                        type="file"
                        accept=".pdf,image/*"
                        onChange={(e) => setSupportingDoc(e.target.files?.[0] || null)}
                        className="w-full text-xs text-forest-600 file:mr-2 file:rounded-md file:border-0 file:bg-white file:px-2.5 file:py-1 file:text-xs file:font-semibold file:shadow-2xs"
                      />
                      {supportingDoc && (
                        <p className="mt-1 text-[11px] font-semibold text-emerald-700 dark:text-emerald-400">
                          Attached: {supportingDoc.name}
                        </p>
                      )}
                    </div>
                  </div>
                </div>

                {/* Declaration Checkbox */}
                <label className="flex items-start gap-2 text-[11px] text-forest-600 dark:text-forest-400 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={declarationAccepted}
                    onChange={(e) => setDeclarationAccepted(e.target.checked)}
                    required
                    className="mt-0.5 rounded-sm text-emerald-600 focus:ring-emerald-500"
                  />
                  <span>
                    I certify that the information provided is correct and I have not received double subsidy for the same equipment/land under another scheme.
                  </span>
                </label>

                {submitError && (
                  <p className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700" role="alert">
                    {submitError}
                  </p>
                )}

                {/* Buttons */}
                <div className="flex justify-end gap-2 pt-2 border-t border-forest-100 dark:border-forest-800">
                  <button
                    type="button"
                    onClick={() => setSelectedSubsidy(null)}
                    className="rounded-lg border border-forest-200 px-4 py-2 text-xs font-semibold text-forest-700 dark:border-forest-700 dark:text-forest-300"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    disabled={isSubmitting}
                    className="rounded-lg bg-emerald-600 px-5 py-2 text-xs font-semibold text-white shadow-xs hover:bg-emerald-700 disabled:opacity-50"
                  >
                    {isSubmitting ? 'Verifying & Submitting…' : 'Submit 1-Click Application'}
                  </button>
                </div>
              </form>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
