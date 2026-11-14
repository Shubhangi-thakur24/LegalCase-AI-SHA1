import { Link, useLocation } from "react-router-dom";
import { AuthLayout } from "@/components/auth/AuthLayout";
import { LoginForm } from "@/components/auth/forms/LoginForm";
import { AuthAlert } from "@/components/auth/AuthAlert";

export default function LoginPage() {
  const location = useLocation();
  const state = location.state as { from?: string; reason?: string } | null;
  const intended = state?.from && state.from !== "/login" ? state.from : null;

  return (
    <AuthLayout
      eyebrow="Secure access"
      size="narrow"
      title={
        <>
          Welcome back to your <span className="italic font-normal text-walnut">legal workspace</span>.
        </>
      }
      subtitle="Sign in to continue reading documents, tracing evidence and researching the law in English and Hindi."
      visual={{
        eyebrow: "Your work, kept in context",
        headline: (
          <>
            Every answer begins with <span className="italic font-normal text-brass-light">the evidence</span>.
          </>
        ),
        note: "LegalCase keeps documents, legal knowledge and case context in one place, so AI-assisted analysis can always be traced back to the page it came from.",
      }}
      footer={
        <div className="text-[13px] leading-relaxed text-muted">
          <p>
            <span className="font-semibold text-ink">Trouble signing in?</span>{" "}
            <Link to="/forgot-password" className="link-brass">
              Reset your password
            </Link>
            .
          </p>
        </div>
      }
    >
      {intended && (
        <AuthAlert tone="info" title="Please sign in to continue.">
          After signing in you will be taken straight to{" "}
          <span className="font-serif italic text-ink">{intended}</span>. New to the platform?{" "}
          <Link to="/register" state={{ from: intended }} className="link-brass">
            Create an account instead
          </Link>
          .
        </AuthAlert>
      )}
      <LoginForm />
    </AuthLayout>
  );
}
