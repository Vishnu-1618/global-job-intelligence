import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import Layout from './components/Layout';
import AssistantPage from './pages/AssistantPage';
import CompaniesPage from './pages/CompaniesPage';
import DashboardPage from './pages/DashboardPage';
import GlobalSearchPage from './pages/GlobalSearchPage';
import JobDetailPage from './pages/JobDetailPage';
import JobsPage from './pages/JobsPage';
import { NotificationsPage, SettingsPage } from './pages/NotificationsAndSettingsPages';
import ResumePage from './pages/ResumePage';
import RoadmapPage from './pages/RoadmapPage';
import { ApplicationsPage, SavedJobsPage } from './pages/SavedAndTrackerPages';

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<Layout />}>
          <Route index element={<DashboardPage />} />
          <Route path="/jobs" element={<JobsPage title="Find Fresher Jobs" />} />
          <Route path="/internships" element={<JobsPage title="Internships & Graduate Programmes" defaultExpLevel="INTERNSHIP" />} />
          <Route path="/search" element={<GlobalSearchPage />} />
          <Route path="/jobs/:id" element={<JobDetailPage />} />
          <Route path="/companies" element={<CompaniesPage />} />
          <Route path="/saved" element={<SavedJobsPage />} />
          <Route path="/applications" element={<ApplicationsPage />} />
          <Route path="/assistant" element={<AssistantPage />} />
          <Route path="/resume" element={<ResumePage />} />
          <Route path="/roadmap" element={<RoadmapPage />} />
          <Route path="/notifications" element={<NotificationsPage />} />
          <Route path="/settings" element={<SettingsPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
