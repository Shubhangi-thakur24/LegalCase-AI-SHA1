import { Suspense, lazy } from "react";
import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import { PageTransition } from "@/components/ui/Motion";
import LandingPage from "@/pages/LandingPage";
import LoginPage from "@/pages/LoginPage";
import RegisterPage from "@/pages/RegisterPage";
import DashboardPage from "@/pages/app/DashboardPage";
import { AuthErrorPage, AuthSuccessPage, SessionExpiredPage, UnauthorizedPage } from "@/pages/AuthStatusPages";
import { ProtectedRoute } from "@/components/auth/ProtectedRoute";
import { RequireGuest } from "@/components/auth/RequireGuest";
import { AuthLoading } from "@/components/auth/states/AuthLoading";
import { useAuth } from "@/hooks/useAuth";
import { authDestination } from "@/utils/authDestination";
import { resolveHomeEntry } from "@/utils/entryExperience";
import AppShell from "@/components/layout/AppShell";
import CaseWorkspaceLayout from "@/components/layout/CaseWorkspaceLayout";

const ForgotPasswordPage = lazy(() => import("@/pages/ForgotPasswordPage"));
const ResetPasswordPage = lazy(() => import("@/pages/ResetPasswordPage"));
const VerifyAccountPage = lazy(() => import("@/pages/VerifyAccountPage"));
const VerifyOTPPage = lazy(() => import("@/pages/VerifyOTPPage"));
const ContinueSignInPage = lazy(() => import("@/pages/ContinueSignInPage"));
const WorkspacePreviewPage = lazy(() => import("@/pages/WorkspacePreviewPage").then((m) => ({ default: m.WorkspacePreviewPage })));
const NotFoundPage = lazy(() => import("@/pages/NotFoundPage"));
const PrivacyPolicyPage = lazy(() => import("@/pages/PrivacyPolicyPage"));
const TermsPage = lazy(() => import("@/pages/TermsPage"));
const CasesPage = lazy(() => import("@/pages/app/CasesPage"));
const NewCasePage = lazy(() => import("@/pages/app/NewCasePage"));
const CaseOverviewPage = lazy(() => import("@/pages/app/CaseOverviewPage"));
const CaseAnalyticsPage = lazy(() => import("@/pages/app/CaseAnalyticsPage"));
const CaseArchivePage = lazy(() => import("@/pages/app/CaseArchivePage"));
const CaseDocumentsPage = lazy(() => import("@/pages/app/CaseDocumentsPage"));
const CaseExportPage = lazy(() => import("@/pages/app/CaseExportPage"));
const CaseTeamPage = lazy(() => import("@/pages/app/CaseTeamPage"));
const CaseTimelinePage = lazy(() => import("@/pages/app/CaseTimelinePage"));
const DocumentViewerPage = lazy(() => import("@/pages/app/DocumentViewerPage"));
const DocumentsIndexPage = lazy(() => import("@/pages/app/DocumentsIndexPage"));
const CaseChatPage = lazy(() => import("@/pages/app/CaseChatPage"));
const CaseAnalysisPage = lazy(() => import("@/pages/app/CaseAnalysisPage"));
const SimilarCasesPage = lazy(() => import("@/pages/app/SimilarCasesPage"));
const ResearchPage = lazy(() => import("@/pages/app/ResearchPage"));
const LegalContentExplorerPage = lazy(() => import("@/pages/app/LegalContentExplorerPage"));
const LegalLibraryPage = lazy(() => import("@/pages/app/LegalLibraryPage"));
const LegalDocumentReaderPage = lazy(() => import("@/pages/app/LegalDocumentReaderPage"));
const LegalStatuteSectionPage = lazy(() => import("@/pages/app/LegalStatuteSectionPage"));
const LegalResearchWorkspacePage = lazy(() => import("@/pages/app/LegalResearchWorkspacePage"));
const LegalEditorPage = lazy(() => import("@/pages/app/LegalEditorPage"));
const KnowledgeGraphPage = lazy(() => import("@/pages/app/KnowledgeGraphPage"));
const SupremeCourtJudgementsPage = lazy(() => import("@/pages/app/SupremeCourtJudgementsPage"));
const CourtroomPage = lazy(() => import("@/pages/app/CourtroomPage"));
const HistoryPage = lazy(() => import("@/pages/app/HistoryPage"));
const ProfilePage = lazy(() => import("@/pages/app/ProfilePage"));
const SettingsPage = lazy(() => import("@/pages/app/SettingsPage"));
const AdminPage = lazy(() => import("@/pages/app/AdminPage"));
const OnboardingPage = lazy(() => import("@/pages/app/OnboardingPage"));
const KnowledgeChatPage = lazy(() => import("@/pages/app/KnowledgeChatPage"));

function HomeEntryRoute() {
  const { status, user } = useAuth();
  const entry = resolveHomeEntry(status, user);
  if (entry === "loading") return <AuthLoading label="Checking your session" />;
  if (entry === "expired") return <Navigate to="/session-expired" replace />;
  if (entry === "authenticated" && user) return <Navigate to={authDestination(user)} replace />;
  return <LandingPage />;
}

const PUBLIC_OR_AUTH_PATHS = new Set([
  "/",
  "/privacy",
  "/terms",
  "/login",
  "/register",
  "/forgot-password",
  "/reset-password",
  "/verify-account",
  "/verify-otp",
  "/session-expired",
  "/unauthorized",
  "/auth/error",
  "/auth/success",
  "/auth/loading",
  "/auth/continue",
  "/onboarding",
  "/workspace/preview",
]);

export default function AppRoutes() {
  const location = useLocation();
  const routeKey = PUBLIC_OR_AUTH_PATHS.has(location.pathname) ? location.pathname : "app-shell";

  return (
    <Suspense fallback={<AuthLoading label="Loading workspace" fullScreen={false} />}>
      <PageTransition routeKey={routeKey}>
        <Routes location={location}>
      <Route path="/" element={<HomeEntryRoute />} />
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
        <Route path="/knowledge-chat" element={<KnowledgeChatPage />} />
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
          <Route path="editor/:documentId" element={<LegalEditorPage />} />
          <Route path="documents/:documentId" element={<DocumentViewerPage />} />
          <Route path="chat" element={<CaseChatPage />} />
          <Route path="analysis" element={<CaseAnalysisPage />} />
          <Route path="similar-cases" element={<SimilarCasesPage />} />
          <Route path="similar" element={<Navigate to="similar-cases" replace />} />
          <Route path="kg" element={<KnowledgeGraphPage />} />
          <Route path="courtroom" element={<CourtroomPage />} />
          <Route path="courtroom/*" element={<CourtroomPage />} />
        </Route>
        <Route path="/documents" element={<DocumentsIndexPage />} />
        <Route path="/research" element={<LegalResearchWorkspacePage />} />
        <Route path="/research-workspace" element={<LegalResearchWorkspacePage />} />
        <Route path="/research-archive" element={<ResearchPage />} />
        <Route path="/library" element={<LegalLibraryPage />} />
        <Route path="/drafting" element={<LegalEditorPage initialView="recent" />} />
        <Route path="/drafting/all" element={<LegalEditorPage initialView="all" />} />
        <Route path="/drafting/doc/:documentId" element={<LegalEditorPage />} />
        <Route path="/legal-content" element={<LegalContentExplorerPage />} />
        <Route path="/legal-content/read/:sourceId/:documentId" element={<LegalDocumentReaderPage />} />
        <Route path="/laws/:actId/:section" element={<LegalStatuteSectionPage />} />
        <Route path="/supreme-court-judgements" element={<SupremeCourtJudgementsPage />} />
        <Route path="/courtroom" element={<CourtroomPage />} />
        <Route path="/courtroom/new" element={<CourtroomPage />} />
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
      </PageTransition>
    </Suspense>
  );
}
