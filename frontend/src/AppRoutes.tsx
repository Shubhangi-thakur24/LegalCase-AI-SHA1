import { Link, Navigate, Route, Routes } from "react-router-dom";
import LandingPage from "@/pages/LandingPage";
import LoginPage from "@/pages/LoginPage";
import RegisterPage from "@/pages/RegisterPage";
import ForgotPasswordPage from "@/pages/ForgotPasswordPage";
import ResetPasswordPage from "@/pages/ResetPasswordPage";
import { AuthErrorPage, AuthSuccessPage, SessionExpiredPage, UnauthorizedPage } from "@/pages/AuthStatusPages";
import { WorkspacePreviewPage } from "@/pages/WorkspacePreviewPage";
import NotFoundPage from "@/pages/NotFoundPage";
import { ProtectedRoute } from "@/components/auth/ProtectedRoute";
import { RequireGuest } from "@/components/auth/RequireGuest";
import { AuthLoading } from "@/components/auth/states/AuthLoading";
import AppShell from "@/components/layout/AppShell";
import CaseWorkspaceLayout from "@/components/layout/CaseWorkspaceLayout";
import DashboardPage from "@/pages/app/DashboardPage";
import CasesPage from "@/pages/app/CasesPage";
import NewCasePage from "@/pages/app/NewCasePage";
import CaseOverviewPage from "@/pages/app/CaseOverviewPage";
import CaseDocumentsPage from "@/pages/app/CaseDocumentsPage";
import DocumentViewerPage from "@/pages/app/DocumentViewerPage";
import DocumentsIndexPage from "@/pages/app/DocumentsIndexPage";
import CaseChatPage from "@/pages/app/CaseChatPage";
import CaseAnalysisPage from "@/pages/app/CaseAnalysisPage";
import SimilarCasesPage from "@/pages/app/SimilarCasesPage";
import ResearchPage from "@/pages/app/ResearchPage";
import CourtroomIndexPage from "@/pages/app/CourtroomIndexPage";
import CourtroomPage from "@/pages/app/CourtroomPage";
import CourtroomScorecardPage from "@/pages/app/CourtroomScorecardPage";
import HistoryPage from "@/pages/app/HistoryPage";
import ProfilePage from "@/pages/app/ProfilePage";
import SettingsPage from "@/pages/app/SettingsPage";
import AdminPage from "@/pages/app/AdminPage";

export default function AppRoutes() {
  return (
    <Routes>
      <Route path="/" element={<LandingPage />} />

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
      <Route
        path="/forgot-password"
        element={
          <RequireGuest>
            <ForgotPasswordPage />
          </RequireGuest>
        }
      />
      <Route
        path="/reset-password"
        element={
          <RequireGuest>
            <ResetPasswordPage />
          </RequireGuest>
        }
      />
      <Route path="/verify-account" element={<Navigate to="/login" replace />} />

      {/* Status screens */}
      <Route path="/session-expired" element={<SessionExpiredPage />} />
      <Route path="/unauthorized" element={<UnauthorizedPage />} />
      <Route path="/auth/error" element={<AuthErrorPage />} />
      <Route path="/auth/success" element={<AuthSuccessPage />} />
      <Route path="/auth/loading" element={<LoadingPreview />} />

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
          <Route path="documents" element={<CaseDocumentsPage />} />
          <Route path="documents/:documentId" element={<DocumentViewerPage />} />
          <Route path="chat" element={<CaseChatPage />} />
          <Route path="analysis" element={<CaseAnalysisPage />} />
          <Route path="similar-cases" element={<SimilarCasesPage />} />
          <Route path="similar" element={<Navigate to="similar-cases" replace />} />
          <Route path="courtroom" element={<CourtroomPage />} />
          <Route path="courtroom/:sessionId" element={<CourtroomScorecardPage />} />
        </Route>
        <Route path="/documents" element={<DocumentsIndexPage />} />
        <Route path="/research" element={<ResearchPage />} />
        <Route path="/courtroom" element={<CourtroomIndexPage />} />
        <Route path="/history" element={<HistoryPage />} />
        <Route path="/profile" element={<ProfilePage />} />
        <Route path="/settings" element={<SettingsPage />} />
        <Route
          path="/workspace/admin"
          element={
            <ProtectedRoute allow={["admin"]}>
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

function LoadingPreview() {
  return (
    <div className="min-h-screen bg-ivory">
      <header className="border-b border-line bg-paper">
        <div className="container-x flex h-[72px] items-center justify-between">
          <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-muted">Loading state preview</p>
          <Link to="/workspace/preview" className="link-brass">
            Back to states
          </Link>
        </div>
      </header>
      <AuthLoading label="Restoring your secure session" fullScreen={false} />
    </div>
  );
}
