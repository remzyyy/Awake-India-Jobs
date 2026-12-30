import React, { lazy } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Navigate, Route, Routes, useLocation } from 'react-router-dom'
import { AuthProvider, ToastHost, useAuth } from './api'
import Layout from './components/Layout'
import { Skeleton } from './components/ui'
import Home from './pages/Home'

// Every other page is downloaded only when someone opens it, so the first visit loads much less JavaScript.
const page = (load, name = 'default') => lazy(() => load().then((m) => ({ default: m[name] })))
const ForgotPassword = page(() => import('./pages/Auth'), 'ForgotPassword')
const Login = page(() => import('./pages/Auth'), 'Login')
const Register = page(() => import('./pages/Auth'), 'Register')
const ResetPassword = page(() => import('./pages/Auth'), 'ResetPassword')
const EmployerLayout = page(() => import('./pages/Employers'), 'EmployerLayout')
const Employers = page(() => import('./pages/Employers'))
const JobSeekers = page(() => import('./pages/JobSeekers'))
const JobSeekerSignIn = page(() => import('./pages/JobSeekers'), 'JobSeekerSignIn')
const JobSeekerRegister = page(() => import('./pages/JobSeekers'), 'JobSeekerRegister')
const Jobs = page(() => import('./pages/Jobs'))
const JobDetail = page(() => import('./pages/JobDetail'))
const Recommended = page(() => import('./pages/CandidatePages'), 'Recommended')
const Applications = page(() => import('./pages/CandidatePages'), 'Applications')
const Saved = page(() => import('./pages/CandidatePages'), 'Saved')
const Alerts = page(() => import('./pages/CandidatePages'), 'Alerts')
const Profile = page(() => import('./pages/Profile'))
const Notifications = page(() => import('./pages/Inbox'), 'Notifications')
const Messages = page(() => import('./pages/Inbox'), 'Messages')
const RecJobs = page(() => import('./pages/RecruiterPages'), 'RecJobs')
const Company = page(() => import('./pages/RecruiterPages'), 'Company')
const Analytics = page(() => import('./pages/RecruiterPages'), 'Analytics')
const JobWizard = page(() => import('./pages/JobWizard'))
const Billing = page(() => import('./pages/Sponsor'), 'Billing')
const Sponsor = page(() => import('./pages/Sponsor'), 'Sponsor')
const Pipeline = page(() => import('./pages/Pipeline'))
const Candidates = page(() => import('./pages/Candidates'))
const Admin = page(() => import('./pages/Admin'))
import Placements, { PlacementCheck } from './pages/Placements'
const Companies = page(() => import('./pages/Companies'), 'Companies')
const CompanyDetail = page(() => import('./pages/Companies'), 'CompanyDetail')
const Salaries = page(() => import('./pages/Extras'), 'Salaries')
const Settings = page(() => import('./pages/Extras'), 'Settings')
const Interviews = page(() => import('./pages/CareerPages'), 'Interviews')
const RecruiterInterviews = page(() => import('./pages/CareerPages'), 'RecruiterInterviews')
const Referrals = page(() => import('./pages/CareerPages'), 'Referrals')
const Roadmap = page(() => import('./pages/CareerPages'), 'Roadmap')
const InterviewRoom = page(() => import('./pages/InterviewRoom'))
const Countries = page(() => import('./pages/Countries'))
const ResumeBuilder = page(() => import('./pages/ResumeBuilder'))
const AssessmentResult = page(() => import('./pages/Assessments'), 'AssessmentResult')
const Assessments = page(() => import('./pages/Assessments'), 'Assessments')
const AssessmentTake = page(() => import('./pages/Assessments'), 'AssessmentTake')
const CertificateVerify = page(() => import('./pages/Assessments'), 'CertificateVerify')
const MockInterviews = page(() => import('./pages/MockInterview'), 'MockInterviews')
const MockInterviewSession = page(() => import('./pages/MockInterview'), 'MockInterviewSession')
const Legal = page(() => import('./pages/Legal'))
const Accessibility = page(() => import('./pages/Accessibility'))
const HelpAllTopics = page(() => import('./pages/Help'), 'HelpAllTopics')
const HelpArticle = page(() => import('./pages/Help'), 'HelpArticle')
const HelpContact = page(() => import('./pages/Help'), 'HelpContact')
const HelpHome = page(() => import('./pages/Help'), 'HelpHome')
const HelpSearch = page(() => import('./pages/Help'), 'HelpSearch')
const HelpTopic = page(() => import('./pages/Help'), 'HelpTopic')
const MyQueries = page(() => import('./pages/Help'), 'MyQueries')
const QueryPage = page(() => import('./pages/Help'), 'QueryPage')
import { initTranslation } from './i18n'
import './styles.css'
import './depth.css'

initTranslation()

function Guard({ roles, children }) {
  const { user, ready } = useAuth()
  const loc = useLocation()
  if (!ready) return <Skeleton />
  if (!user) return <Navigate to="/login" state={{ from: loc.pathname + loc.search }} replace />
  if (roles && !roles.includes(user.role)) return <Navigate to="/" replace />
  return children
}

const C = ['candidate'], R = ['recruiter'], A = ['admin']
const g = (roles, el) => <Guard roles={roles}>{el}</Guard>

createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <BrowserRouter>
      <AuthProvider>
        <Routes>
          <Route path="/employers" element={<React.Suspense fallback={<Skeleton />}><EmployerLayout /></React.Suspense>}>
            <Route index element={<Employers />} />
            <Route path="sign-in" element={<Login employer />} />
            <Route path="register" element={<Register employer />} />
          </Route>
          <Route path="/job-seekers" element={<React.Suspense fallback={<Skeleton />}><JobSeekers /></React.Suspense>} />
          <Route path="/job-seekers/sign-in" element={<React.Suspense fallback={<Skeleton />}><JobSeekerSignIn /></React.Suspense>} />
          <Route path="/job-seekers/register" element={<React.Suspense fallback={<Skeleton />}><JobSeekerRegister /></React.Suspense>} />
          <Route element={<Layout />}>
            <Route path="/" element={<Home />} />
            <Route path="/placements" element={g(['candidate','admin','recruiter'], <Placements />)} />
            <Route path="/placement-check/:code" element={<PlacementCheck />} />
            <Route path="/login" element={<Login />} />
            <Route path="/forgot-password" element={<ForgotPassword />} />
            <Route path="/reset-password" element={<ResetPassword />} />
            <Route path="/register" element={<Register />} />
            <Route path="/jobs" element={<Jobs />} />
            <Route path="/jobs/:id" element={<JobDetail />} />
            <Route path="/companies" element={<Companies />} />
            <Route path="/companies/:id" element={<CompanyDetail />} />
            <Route path="/salaries" element={<Salaries />} />
            <Route path="/countries" element={<Countries />} />
            <Route path="/terms" element={<Legal />} />
            <Route path="/privacy" element={<Legal />} />
            <Route path="/accessibility" element={<Accessibility />} />
            <Route path="/help" element={<HelpHome />} />
            <Route path="/help/guides" element={<HelpHome tab="guides" />} />
            <Route path="/help/topics" element={<HelpAllTopics />} />
            <Route path="/help/topics/:topic" element={<HelpTopic />} />
            <Route path="/help/articles/:slug" element={<HelpArticle />} />
            <Route path="/help/search" element={<HelpSearch />} />
            <Route path="/help/contact" element={<HelpContact />} />
            <Route path="/help/queries" element={g(null, <MyQueries />)} />
            <Route path="/help/queries/:id" element={g(null, <QueryPage />)} />
            <Route path="/settings" element={g(null, <Settings />)} />
            <Route path="/interviews" element={g(C, <Interviews />)} />
            <Route path="/interviews/:id/room" element={g(null, <InterviewRoom />)} />
            <Route path="/referrals" element={g(C, <Referrals />)} />
            <Route path="/roadmap" element={g(C, <Roadmap />)} />
            <Route path="/recruiter/interviews" element={g(R, <RecruiterInterviews />)} />
            <Route path="/recommended" element={g(C, <Recommended />)} />
            <Route path="/applications" element={g(C, <Applications />)} />
            <Route path="/saved" element={g(C, <Saved />)} />
            <Route path="/alerts" element={g(C, <Alerts />)} />
            <Route path="/profile" element={g(C, <Profile />)} />
            <Route path="/resume-builder" element={g(C, <ResumeBuilder />)} />
            <Route path="/assessments" element={g(C, <Assessments />)} />
            <Route path="/assessments/:id" element={g(C, <AssessmentTake />)} />
            <Route path="/assessments/:id/result" element={g(C, <AssessmentResult />)} />
            <Route path="/mock-interview" element={g(C, <MockInterviews />)} />
            <Route path="/mock-interview/:id" element={g(C, <MockInterviewSession />)} />
            <Route path="/certificate/:code" element={<CertificateVerify />} />
            <Route path="/notifications" element={g(null, <Notifications />)} />
            <Route path="/messages" element={g(null, <Messages />)} />
            <Route path="/recruiter/jobs" element={g(R, <RecJobs />)} />
            <Route path="/recruiter/jobs/new" element={g(R, <JobWizard />)} />
            <Route path="/recruiter/jobs/:id/sponsor" element={g(R, <Sponsor />)} />
            <Route path="/recruiter/jobs/:id/billing" element={g(R, <Billing />)} />
            <Route path="/recruiter/jobs/:id/edit" element={g(R, <JobWizard />)} />
            <Route path="/recruiter/jobs/:id/pipeline" element={g(R, <Pipeline />)} />
            {['dashboard','team','applications','shortlists','searches'].map(view =>
              <Route key={view} path={'/recruiter/'+view} element={g(R,<Candidates key={view} view={view}/>)} />)}
            <Route path="/recruiter/candidates" element={g(R, <Candidates />)} />
            <Route path="/recruiter/analytics" element={g(R, <Analytics />)} />
            <Route path="/recruiter/company" element={g(R, <Company />)} />
            <Route path="/admin" element={g(A, <Admin />)} />
            <Route path="*" element={<div className="empty card"><h2>Page not found</h2><a href="/">Go home</a></div>} />
          </Route>
        </Routes>
        <ToastHost />
      </AuthProvider>
    </BrowserRouter>
  </React.StrictMode>,
)
