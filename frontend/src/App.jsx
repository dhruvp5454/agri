import { Suspense, lazy, useEffect } from 'react'
import { Navigate, Outlet, Route, Routes, useLocation } from 'react-router-dom'
import { Loader2 } from 'lucide-react'
import AppLayout from './layouts/AppLayout'
import PublicNavbar from './components/public/PublicNavbar'
import PublicFooter from './components/public/PublicFooter'
import { WORKSPACES, titleForPath } from './layouts/nav'
import { useLanguage } from './i18n/LanguageContext'
import { useAuth } from './context/AuthContext'
import ProtectedRoute, { PublicOnlyRoute, WorkspaceRoute } from './routes/ProtectedRoute'
import VoiceMitraBot from './components/VoiceBot/VoiceMitraBot'

const Landing = lazy(() => import('./pages/Landing'))
const Login = lazy(() => import('./pages/Login'))
const Register = lazy(() => import('./pages/Register'))
const ForgotPassword = lazy(() => import('./pages/ForgotPassword'))
const ResetPassword = lazy(() => import('./pages/ResetPassword'))
const FarmerDashboard = lazy(() => import('./pages/dashboards/FarmerDashboard'))
const BuyerDashboard = lazy(() => import('./pages/dashboards/BuyerDashboard'))
const ProviderDashboard = lazy(() => import('./pages/dashboards/ProviderDashboard'))
const ExpertDashboard = lazy(() => import('./pages/dashboards/ExpertDashboard'))
const AdminDashboard = lazy(() => import('./pages/dashboards/AdminDashboard'))
const TransportDashboard = lazy(() => import('./pages/dashboards/TransportDashboard'))
const StorageDashboard = lazy(() => import('./pages/dashboards/StorageDashboard'))
const CooperativeDashboard = lazy(() => import('./pages/dashboards/CooperativeDashboard'))
const FieldDashboard = lazy(() => import('./pages/dashboards/FieldDashboard'))
const SupportDashboard = lazy(() => import('./pages/dashboards/SupportDashboard'))
const TransportFleet = lazy(() => import('./pages/transport/Fleet'))
const TransportMarket = lazy(() => import('./pages/transport/Market'))
const TransportTrips = lazy(() => import('./pages/transport/Trips'))
const StorageFacilities = lazy(() => import('./pages/storage/Facilities'))
const StorageMarket = lazy(() => import('./pages/storage/Market'))
const StorageBookings = lazy(() => import('./pages/storage/Bookings'))
const CooperativeSocieties = lazy(() => import('./pages/cooperative/Societies'))
const CooperativeMembers = lazy(() => import('./pages/cooperative/Members'))
const CooperativeBulk = lazy(() => import('./pages/cooperative/Bulk'))
const FieldVisits = lazy(() => import('./pages/field/Visits'))
const FieldObservations = lazy(() => import('./pages/field/Observations'))
const FieldFollowUps = lazy(() => import('./pages/field/FollowUps'))
const SupportTickets = lazy(() => import('./pages/support/Tickets'))
const SupportHelp = lazy(() => import('./pages/support/Help'))
const Profile = lazy(() => import('./pages/Profile'))
const Settings = lazy(() => import('./pages/Settings'))
const Farms = lazy(() => import('./pages/Farms'))
const Crops = lazy(() => import('./pages/Crops'))
const CropRecommendation = lazy(() => import('./pages/CropRecommendation'))
const Assistant = lazy(() => import('./pages/Assistant'))
const DiseaseDetection = lazy(() => import('./pages/DiseaseDetection'))
const Weather = lazy(() => import('./pages/Weather'))
const WeatherAlerts = lazy(() => import('./pages/WeatherAlerts'))
const SoilHealth = lazy(() => import('./pages/SoilHealth'))
const Irrigation = lazy(() => import('./pages/Irrigation'))
const Tasks = lazy(() => import('./pages/Tasks'))
const MandiPrices = lazy(() => import('./pages/MandiPrices'))
const Marketplace = lazy(() => import('./pages/Marketplace'))
const MyListings = lazy(() => import('./pages/MyListings'))
const Orders = lazy(() => import('./pages/Orders'))
const Equipment = lazy(() => import('./pages/Equipment'))
const Bookings = lazy(() => import('./pages/Bookings'))
const Addresses = lazy(() => import('./pages/Addresses'))
const Inquiries = lazy(() => import('./pages/Inquiries'))
const ProviderMaintenance = lazy(() => import('./pages/ProviderMaintenance'))
const ProviderReviews = lazy(() => import('./pages/ProviderReviews'))
const ExpertProfileSettings = lazy(() => import('./pages/ExpertProfileSettings'))
const Finance = lazy(() => import('./pages/Finance'))
const Analytics = lazy(() => import('./pages/Analytics'))
const Schemes = lazy(() => import('./pages/Schemes'))
const Learning = lazy(() => import('./pages/Learning'))
const ArticleDetail = lazy(() => import('./pages/ArticleDetail'))
const Community = lazy(() => import('./pages/Community'))
const PostDetail = lazy(() => import('./pages/PostDetail'))
const Consultations = lazy(() => import('./pages/Consultations'))
const Notifications = lazy(() => import('./pages/Notifications'))
const AdminAuditTrail = lazy(() => import('./pages/admin/AuditTrail'))
const AdminUsers = lazy(() => import('./pages/admin/UserManagement'))
const AdminVerifications = lazy(() => import('./pages/admin/VerificationCenter'))
const AdminMarketplace = lazy(() => import('./pages/admin/MarketplaceAdmin'))
const AdminAnalytics = lazy(() => import('./pages/admin/AnalyticsReports'))
const AdminAiMl = lazy(() => import('./pages/admin/AiMlManagement'))
const Copilot = lazy(() => import('./pages/copilot/Copilot'))
const ActionPlanner = lazy(() => import('./pages/planner/Planner'))
const FarmTwin = lazy(() => import('./pages/twin/FarmTwin'))
const PlanningPlans = lazy(() => import('./pages/planning/Plans'))
const SyncCenter = lazy(() => import('./pages/offline/SyncCenter'))
const InsurancePolicies = lazy(() => import('./pages/insurance/Policies'))
const InsuranceClaims = lazy(() => import('./pages/insurance/Claims'))
const InsuranceDocuments = lazy(() => import('./pages/insurance/Documents'))
const TraceLookup = lazy(() => import('./pages/trace/TraceLookup'))
const TraceBatches = lazy(() => import('./pages/trace/Batches'))
const TraceJourney = lazy(() => import('./pages/trace/Journey'))
const Reports = lazy(() => import('./pages/Reports'))
const EventsAnnouncements = lazy(() => import('./pages/events/EventsAnnouncements'))
const IrrigationPackages = lazy(() => import('./pages/irrigation/IrrigationPackages'))
const WellConstruction = lazy(() => import('./pages/water/WellConstruction'))
const SubsidiesPortal = lazy(() => import('./pages/subsidies/SubsidiesPortal'))
const CropInsurancePlans = lazy(() => import('./pages/insurance/CropInsurancePlans'))
const ColdStorageSolutions = lazy(() => import('./pages/storage/ColdStorageSolutions'))
const DestroyedCropRelief = lazy(() => import('./pages/relief/DestroyedCropRelief'))
const About = lazy(() => import('./pages/public/About'))
const Services = lazy(() => import('./pages/public/Services'))
const Contact = lazy(() => import('./pages/public/Contact'))
const NotFound = lazy(() => import('./pages/NotFound'))

function ScrollToTop({ pathname }) {
  useEffect(() => {
    window.scrollTo({ top: 0, behavior: 'instant' })
  }, [pathname])
  return null
}

function RouteFallback() {
  return (
    <div className="flex items-center gap-2 py-10 text-sm text-forest-500" role="status">
      <Loader2 size={16} className="animate-spin" aria-hidden="true" /> Loading page…
    </div>
  )
}

/**
 * `/dashboard` stays the single landing URL for every role, so a bookmark or the
 * post-login redirect works whoever signs in. Non-farmers are bounced to their own
 * workspace page instead of being shown farm data they cannot load.
 */
function DashboardEntry() {
  const { activeWorkspace } = useAuth()
  if (activeWorkspace === 'farmer') return <FarmerDashboard />
  return <Navigate to={WORKSPACES[activeWorkspace].dashboardPath} replace />
}

/**
 * `/verify` and `/verify/:code` are the page a printed QR code opens. They sit outside
 * `ProtectedRoute` on purpose: a buyer, a stranger and somebody holding an expired token must all
 * see the same body, and the endpoint behind them sends no credentials either.
 */
function PublicTracePage() {
  return (
    <main id="main" className="page-canvas mx-auto min-h-screen max-w-5xl px-4 py-8 lg:px-8 lg:py-10">
      <TraceLookup />
    </main>
  )
}

function PublicShell() {
  return (
    <div className="min-h-screen bg-cream-50 text-forest-900 dark:bg-forest-950 dark:text-white flex flex-col justify-between">
      <PublicNavbar />
      <main id="main" className="mx-auto w-full max-w-7xl flex-1 px-4 py-8 sm:px-6">
        <Outlet />
      </main>
      <PublicFooter />
    </div>
  )
}

/**
 * Calculator & explorer routes that work without an account: anonymous visitors get
 * the public navbar/footer, while signed-in members stay inside the workspace sidebar shell.
 */
function HybridLayout() {
  const { status, isAuthenticated } = useAuth()
  if (status === 'loading') {
    return (
      <div className="grid min-h-screen place-items-center bg-cream-50">
        <div className="flex items-center gap-2 text-sm font-medium text-forest-600" role="status">
          <Loader2 size={18} className="animate-spin" aria-hidden="true" /> Loading page…
        </div>
      </div>
    )
  }
  return isAuthenticated ? <AppLayout /> : <PublicShell />
}

export default function App() {
  const location = useLocation()
  const { activeWorkspace } = useAuth()
  const section = location.pathname.split('/')[1] || ''
  const pageTitle = titleForPath(location.pathname, activeWorkspace)
  const { t } = useLanguage()

  useEffect(() => {
    document.title = section === 'verify'
      ? 'AgriSathi trace verification'
      : section && section !== 'login' && section !== 'register'
        ? `${t(pageTitle)} · AgriSathi`
        : 'AgriSathi — Growing Smarter, Together'
  }, [pageTitle, section, t])

  return (
    <>
      <ScrollToTop pathname={location.pathname} />
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-50 focus:rounded-lg focus:bg-forest-700 focus:px-4 focus:py-2 focus:text-white"
      >
        Skip to content
      </a>
      <Suspense fallback={<RouteFallback />}>
        <Routes>
          <Route path="/" element={<Landing />} />
          <Route path="/about" element={<About />} />
          <Route path="/services" element={<Services />} />
          <Route path="/contact" element={<Contact />} />
          <Route
            path="/login"
            element={
              <PublicOnlyRoute>
                <Login />
              </PublicOnlyRoute>
            }
          />
          <Route
            path="/register"
            element={
              <PublicOnlyRoute>
                <Register />
              </PublicOnlyRoute>
            }
          />
          {/* Reachable while signed in too: a reset link in an email may open in an
              already-signed-in browser, and the token is what proves ownership. */}
          <Route path="/forgot-password" element={<ForgotPassword />} />
          <Route path="/reset-password" element={<ResetPassword />} />

          <Route path="/verify" element={<PublicTracePage />} />
          <Route path="/verify/:code" element={<PublicTracePage />} />

          {/* Publicly accessible calculators & explorers (keep AppLayout sidebar when signed in) */}
          <Route element={<HybridLayout />}>
            <Route path="/events" element={<EventsAnnouncements />} />
            <Route path="/irrigation-packages" element={<IrrigationPackages />} />
            <Route path="/well-construction" element={<WellConstruction />} />
            <Route path="/subsidies" element={<SubsidiesPortal />} />
            <Route path="/crop-insurance-plans" element={<CropInsurancePlans />} />
            <Route path="/cold-storage-solutions" element={<ColdStorageSolutions />} />
            <Route path="/crop-relief" element={<DestroyedCropRelief />} />
          </Route>

          <Route
            element={
              <ProtectedRoute>
                <AppLayout />
              </ProtectedRoute>
            }
          >
            <Route path="dashboard" element={<DashboardEntry />} />
            <Route
              path="buyer"
              element={
                <WorkspaceRoute role="buyer">
                  <BuyerDashboard />
                </WorkspaceRoute>
              }
            />
            <Route
              path="provider"
              element={
                <WorkspaceRoute role="equipment">
                  <ProviderDashboard />
                </WorkspaceRoute>
              }
            />
            <Route
              path="provider/maintenance"
              element={
                <WorkspaceRoute role="equipment">
                  <ProviderMaintenance />
                </WorkspaceRoute>
              }
            />
            <Route
              path="provider/reviews"
              element={
                <WorkspaceRoute role="equipment">
                  <ProviderReviews />
                </WorkspaceRoute>
              }
            />
            <Route
              path="expert"
              element={
                <WorkspaceRoute role="expert">
                  <ExpertDashboard />
                </WorkspaceRoute>
              }
            />
            <Route
              path="expert/profile"
              element={
                <WorkspaceRoute role="expert">
                  <ExpertProfileSettings />
                </WorkspaceRoute>
              }
            />
            <Route
              path="admin"
              element={
                <WorkspaceRoute role="admin">
                  <AdminDashboard />
                </WorkspaceRoute>
              }
            />
            <Route
              path="admin/audit"
              element={
                <WorkspaceRoute role="admin">
                  <AdminAuditTrail />
                </WorkspaceRoute>
              }
            />
            <Route
              path="admin/users"
              element={
                <WorkspaceRoute role="admin">
                  <AdminUsers />
                </WorkspaceRoute>
              }
            />
            <Route
              path="admin/verifications"
              element={
                <WorkspaceRoute role="admin">
                  <AdminVerifications />
                </WorkspaceRoute>
              }
            />
            <Route
              path="admin/marketplace"
              element={
                <WorkspaceRoute role="admin">
                  <AdminMarketplace />
                </WorkspaceRoute>
              }
            />
            <Route
              path="admin/analytics"
              element={
                <WorkspaceRoute role="admin">
                  <AdminAnalytics />
                </WorkspaceRoute>
              }
            />
            <Route
              path="admin/ai"
              element={
                <WorkspaceRoute role="admin">
                  <AdminAiMl />
                </WorkspaceRoute>
              }
            />
            <Route
              path="transport"
              element={
                <WorkspaceRoute role="transporter">
                  <TransportDashboard />
                </WorkspaceRoute>
              }
            />
            <Route
              path="transport/fleet"
              element={
                <WorkspaceRoute role="transporter">
                  <TransportFleet />
                </WorkspaceRoute>
              }
            />
            <Route path="transport/market" element={<TransportMarket />} />
            <Route path="transport/trips" element={<TransportTrips />} />

            <Route
              path="storage"
              element={
                <WorkspaceRoute role="warehouse">
                  <StorageDashboard />
                </WorkspaceRoute>
              }
            />
            <Route
              path="storage/facilities"
              element={
                <WorkspaceRoute role="warehouse">
                  <StorageFacilities />
                </WorkspaceRoute>
              }
            />
            <Route path="storage/market" element={<StorageMarket />} />
            <Route path="storage/bookings" element={<StorageBookings />} />

            <Route
              path="cooperative"
              element={
                <WorkspaceRoute role="cooperative">
                  <CooperativeDashboard />
                </WorkspaceRoute>
              }
            />
            <Route
              path="cooperative/societies"
              element={
                <WorkspaceRoute role="cooperative">
                  <CooperativeSocieties />
                </WorkspaceRoute>
              }
            />
            <Route path="cooperative/members" element={<CooperativeMembers />} />
            <Route path="cooperative/bulk" element={<CooperativeBulk />} />

            <Route
              path="field"
              element={
                <WorkspaceRoute role={['field_officer', 'admin']}>
                  <FieldDashboard />
                </WorkspaceRoute>
              }
            />
            <Route
              path="field/visits"
              element={
                <WorkspaceRoute role={['field_officer', 'admin']}>
                  <FieldVisits />
                </WorkspaceRoute>
              }
            />
            <Route
              path="field/observations"
              element={
                <WorkspaceRoute role={['field_officer', 'admin']}>
                  <FieldObservations />
                </WorkspaceRoute>
              }
            />
            <Route
              path="field/follow-ups"
              element={
                <WorkspaceRoute role={['field_officer', 'admin']}>
                  <FieldFollowUps />
                </WorkspaceRoute>
              }
            />

            <Route
              path="support"
              element={
                <WorkspaceRoute role={['support', 'admin']}>
                  <SupportDashboard />
                </WorkspaceRoute>
              }
            />
            <Route
              path="support/tickets"
              element={
                <WorkspaceRoute role={['support', 'admin']}>
                  <SupportTickets />
                </WorkspaceRoute>
              }
            />
            <Route path="help" element={<SupportHelp />} />

            {/* Account pages every workspace can open */}
            <Route path="profile" element={<Profile />} />
            <Route path="settings" element={<Settings />} />
            <Route path="notifications" element={<Notifications />} />
            {/* Any signed-in role may sync this device; the server scopes rows to the account. */}
            <Route path="offline" element={<SyncCenter />} />

            {/* Farm record book - Django answers 403 without the farmer workspace */}
            <Route
              path="farms"
              element={
                <WorkspaceRoute role="farmer">
                  <Farms />
                </WorkspaceRoute>
              }
            />
            <Route
              path="crops"
              element={
                <WorkspaceRoute role="farmer">
                  <Crops />
                </WorkspaceRoute>
              }
            />
            <Route
              path="tasks"
              element={
                <WorkspaceRoute role="farmer">
                  <Tasks />
                </WorkspaceRoute>
              }
            />
            <Route
              path="irrigation"
              element={
                <WorkspaceRoute role="farmer">
                  <Irrigation />
                </WorkspaceRoute>
              }
            />
            <Route
              path="soil"
              element={
                <WorkspaceRoute role="farmer">
                  <SoilHealth />
                </WorkspaceRoute>
              }
            />
            <Route
              path="recommendations"
              element={
                <WorkspaceRoute role="farmer">
                  <CropRecommendation />
                </WorkspaceRoute>
              }
            />
            <Route
              path="copilot"
              element={
                <WorkspaceRoute role="farmer">
                  <Copilot />
                </WorkspaceRoute>
              }
            />
            <Route
              path="twin"
              element={
                <WorkspaceRoute role="farmer">
                  <FarmTwin />
                </WorkspaceRoute>
              }
            />
            <Route
              path="planner"
              element={
                <WorkspaceRoute role="farmer">
                  <ActionPlanner />
                </WorkspaceRoute>
              }
            />
            <Route
              path="planning"
              element={
                <WorkspaceRoute role="farmer">
                  <PlanningPlans />
                </WorkspaceRoute>
              }
            />
            <Route
              path="insurance"
              element={
                <WorkspaceRoute role="farmer">
                  <InsurancePolicies />
                </WorkspaceRoute>
              }
            />
            <Route
              path="insurance/claims"
              element={
                <WorkspaceRoute role={['farmer', 'admin']}>
                  <InsuranceClaims />
                </WorkspaceRoute>
              }
            />
            <Route
              path="insurance/documents"
              element={
                <WorkspaceRoute role="farmer">
                  <InsuranceDocuments />
                </WorkspaceRoute>
              }
            />
            {/* An administrator reads every lot and can retire a published code; the same
                farmer page is used, and the row scope stays Django's decision, not this file's. */}
            <Route
              path="trace"
              element={
                <WorkspaceRoute role={['farmer', 'admin']}>
                  <TraceBatches />
                </WorkspaceRoute>
              }
            />
            <Route
              path="trace/:id"
              element={
                <WorkspaceRoute role={['farmer', 'admin']}>
                  <TraceJourney />
                </WorkspaceRoute>
              }
            />
            <Route
              path="assistant"
              element={
                <WorkspaceRoute role="farmer">
                  <Assistant />
                </WorkspaceRoute>
              }
            />
            <Route
              path="disease-detection"
              element={
                <WorkspaceRoute role="farmer">
                  <DiseaseDetection />
                </WorkspaceRoute>
              }
            />
            <Route
              path="weather"
              element={
                <WorkspaceRoute role="farmer">
                  <Weather />
                </WorkspaceRoute>
              }
            />
            <Route
              path="alerts"
              element={
                <WorkspaceRoute role="farmer">
                  <WeatherAlerts />
                </WorkspaceRoute>
              }
            />
            <Route
              path="finance"
              element={
                <WorkspaceRoute role="farmer">
                  <Finance />
                </WorkspaceRoute>
              }
            />
            <Route
              path="analytics"
              element={
                <WorkspaceRoute role="farmer">
                  <Analytics />
                </WorkspaceRoute>
              }
            />
            <Route
              path="my-listings"
              element={
                <WorkspaceRoute role="farmer">
                  <MyListings />
                </WorkspaceRoute>
              }
            />
            <Route
              path="reports"
              element={
                <WorkspaceRoute role="farmer">
                  <Reports />
                </WorkspaceRoute>
              }
            />

            {/* Shared market + knowledge pages; the server decides who may write */}
            <Route path="marketplace" element={<Marketplace />} />
            <Route path="inquiries" element={<Inquiries />} />
            <Route path="addresses" element={<Addresses />} />
            <Route path="orders" element={<Orders />} />
            <Route path="mandi" element={<MandiPrices />} />
            <Route path="equipment" element={<Equipment />} />
            <Route path="bookings" element={<Bookings />} />
            <Route path="consultations" element={<Consultations />} />
            <Route path="schemes" element={<Schemes />} />
            <Route path="learning" element={<Learning />} />
            <Route path="learning/:id" element={<ArticleDetail />} />
            <Route path="community" element={<Community />} />
            <Route path="community/:id" element={<PostDetail />} />
            <Route path="*" element={<NotFound />} />
          </Route>
        </Routes>
      </Suspense>
      <VoiceMitraBot />
    </>
  )
}
