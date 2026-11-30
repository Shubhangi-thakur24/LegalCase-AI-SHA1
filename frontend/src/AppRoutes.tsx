import { Navigate, Route, Routes } from "react-router-dom";
import LandingPage from "@/pages/LandingPage";
import LoginPage from "@/pages/LoginPage";
import RegisterPage from "@/pages/RegisterPage";
import ForgotPasswordPage from "@/pages/ForgotPasswordPage";
import ResetPasswordPage from "@/pages/ResetPasswordPage";
import VerifyAccountPage from "@/pages/VerifyAccountPage";
import VerifyOTPPage from "@/pages/VerifyOTPPage";
import ContinueSignInPage from "@/pages/ContinueSignInPage";
import { AuthErrorPage, AuthSuccessPage, SessionExpiredPage, UnauthorizedPage } from "@/pages/AuthStatusPages";
import { WorkspacePreviewPage } from "@/pages/WorkspacePreviewPage";
import NotFoundPage from "@/pages/NotFoundPage";
import PrivacyPolicyPage from "@/pages/PrivacyPolicyPage";
import TermsPage from "@/pages/TermsPage";
import { ProtectedRoute } from "@/components/auth/ProtectedRoute";
import { RequireGuest } from "@/components/auth/RequireGuest";
import { AuthLoading } from "@/components/auth/states/AuthLoading";
import AppShell from "@/components/layout/AppShell";
import CaseWorkspaceLayout from "@/components/layout/CaseWorkspaceLayout";
import DashboardPage from "@/pages/app/DashboardPage";
import CasesPage from "@/pages/app/CasesPage";
import NewCasePage from "@/pages/app/NewCasePage";
import CaseOverviewPage from "@/pages/app/CaseOverviewPage";
import CaseAnalyticsPage from "@/pages/app/CaseAnalyticsPage";
import CaseArchivePage from "@/pages/app/CaseArchivePage";
import CaseDocumentsPage from "@/pages/app/CaseDocumentsPage";
import CaseExportPage from "@/pages/app/CaseExportPage";
import CaseTeamPage from "@/pages/app/CaseTeamPage";
import CaseTimelinePage from "@/pages/app/CaseTimelinePage";
import DocumentViewerPage from "@/pages/app/DocumentViewerPage";
import DocumentsIndexPage from "@/pages/app/DocumentsIndexPage";
import CaseChatPage from "@/pages/app/CaseChatPage";
import CaseAnalysisPage from "@/pages/app/CaseAnalysisPage";
import SimilarCasesPage from "@/pages/app/SimilarCasesPage";
import ResearchPage from "@/pages/app/ResearchPage";
import LegalContentExplorerPage from "@/pages/app/LegalContentExplorerPage";
import LegalLibraryPage from "@/pages/app/LegalLibraryPage";
import LegalDocumentReaderPage from "@/pages/app/LegalDocumentReaderPage";
import LegalStatuteSectionPage from "@/pages/app/LegalStatuteSectionPage";
import LegalResearchWorkspacePage from "@/pages/app/LegalResearchWorkspacePage";
import LegalEditorPage from "@/pages/app/LegalEditorPage";
import KnowledgeGraphPage from "@/pages/app/KnowledgeGraphPage";
import SupremeCourtJudgementsPage from "@/pages/app/SupremeCourtJudgementsPage";
import CourtroomIndexPage from "@/pages/app/CourtroomIndexPage";
import NewCourtroomSimulationPage from "@/pages/app/NewCourtroomSimulationPage";
import CourtroomPage from "@/pages/app/CourtroomPage";
import CourtroomScorecardPage from "@/pages/app/CourtroomScorecardPage";
import CourtroomReportPage from "@/pages/app/CourtroomReportPage";
import CourtroomQualityPage from "@/pages/app/CourtroomQualityPage";
import HistoryPage from "@/pages/app/HistoryPage";
import ProfilePage from "@/pages/app/ProfilePage";
import SettingsPage from "@/pages/app/SettingsPage";
import AdminPage from "@/pages/app/AdminPage";
import OnboardingPage from "@/pages/app/OnboardingPage";

export default function AppRoutes() {
  return (
    <Routes>
      <Route path="/" element={<LandingPage />} />
      <Route path="/privacy" element={<PrivacyPolicyPage />} />
      <Route path="/terms" element={<TermsPage />} />

      {/* Guest-only authentication flows */}
      <Route
        path="/login"
        element={
          <RequireGuest>
            <LoginPage />
          </RequireGuest>
        }
      />
      <Route
        path="/register"
        element={
          <RequireGuest>
            <RegisterPage />
          </RequireGuest>
        }
      />
      <Route path="/forgot-password" element={<ForgotPasswordPage />} />
      <Route path="/reset-password" element={<ResetPasswordPage />} />
      <Route path="/verify-account" element={<VerifyAccountPage />} />
      <Route path="/verify-otp" element={<VerifyOTPPage />} />

      {/* Status screens */}
      <Route path="/session-expired" element={<SessionExpiredPage />} />
      <Route path="/unauthorized" element={<UnauthorizedPage />} />
      <Route path="/auth/error" element={<AuthErrorPage />} />
      <Route path="/auth/success" element={<AuthSuccessPage />} />
      <Route path="/auth/loading" element={<AuthLoading />} />
      <Route
        path="/auth/continue"
        element={
          <ProtectedRoute>
            <ContinueSignInPage />
          </ProtectedRoute>
        }
      />

      {/* Onboarding questionnaire */}
      <Route
        path="/onboarding"
        element={
          <ProtectedRoute>
            <OnboardingPage />
          </ProtectedRoute>
        }
      />

      {/* Authenticated application */}
      <Route
        element={
          <ProtectedRoute>
            <AppShell />
          </ProtectedRoute>
        }
      >
        <Route path="/dashboard" element={<DashboardPage />} />
        <Route path="/cases" element={<CasesPage />} />
        <Route path="/cases/new" element={<NewCasePage />} />
        <Route path="/cases/:caseId" element={<CaseWorkspaceLayout />}>
          <Route index element={<CaseOverviewPage />} />
          <Route path="analytics" element={<CaseAnalyticsPage />} />
          <Route path="archive" element={<CaseArchivePage />} />
          <Route path="documents" element={<CaseDocumentsPage />} />
          <Route path="export" element={<CaseExportPage />} />
          <Route path="team" element={<CaseTeamPage />} />
          <Route path="timeline" element={<CaseTimelinePage />} />
          <Route path="editor" element={<LegalEditorPage />} />
          <Route path="documents/:documentId" element={<DocumentViewerPage />} />
          <Route path="chat" element={<CaseChatPage />} />
          <Route path="analysis" element={<CaseAnalysisPage />} />
          <Route path="similar-cases" element={<SimilarCasesPage />} />
          <Route path="similar" element={<Navigate to="similar-cases" replace />} />
          <Route path="kg" element={<KnowledgeGraphPage />} />
          <Route path="courtroom" element={<CourtroomPage />} />
          <Route path="courtroom/:sessionId" element={<CourtroomScorecardPage />} />
          <Route path="courtroom/:sessionId/report" element={<CourtroomReportPage />} />
          <Route path="courtroom/:sessionId/quality" element={<CourtroomQualityPage />} />
        </Route>
        <Route path="/documents" element={<DocumentsIndexPage />} />
        <Route path="/research" element={<LegalResearchWorkspacePage />} />
        <Route path="/research-workspace" element={<LegalResearchWorkspacePage />} />
        <Route path="/research-archive" element={<ResearchPage />} />
        <Route path="/library" element={<LegalLibraryPage />} />
        <Route path="/drafting" element={<LegalEditorPage />} />
        <Route path="/legal-content" element={<LegalContentExplorerPage />} />
        <Route path="/legal-content/read/:sourceId/:documentId" element={<LegalDocumentReaderPage />} />
        <Route path="/laws/:actId/:section" element={<LegalStatuteSectionPage />} />
        <Route path="/supreme-court-judgements" element={<SupremeCourtJudgementsPage />} />
        <Route path="/courtroom" element={<CourtroomIndexPage />} />
        <Route path="/courtroom/new" element={<NewCourtroomSimulationPage />} />
        <Route path="/history" element={<HistoryPage />} />
        <Route path="/profile" element={<ProfilePage />} />
        <Route path="/settings" element={<SettingsPage />} />
        <Route
          path="/workspace/admin"
          element={
            <ProtectedRoute allow={["super_admin"]}>
              <AdminPage />
            </ProtectedRoute>
          }
        />
        <Route path="/admin" element={<Navigate to="/workspace/admin" replace />} />
      </Route>

      {/* Preserved routes */}
      <Route path="/workspace" element={<Navigate to="/dashboard" replace />} />
      <Route path="/workspace/preview" element={<WorkspacePreviewPage />} />
      <Route path="/home" element={<Navigate to="/" replace />} />
      <Route path="*" element={<NotFoundPage />} />
    </Routes>
  );
}
