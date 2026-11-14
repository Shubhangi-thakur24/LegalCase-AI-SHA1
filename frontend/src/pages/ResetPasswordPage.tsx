import { AuthLayout } from "@/components/auth/AuthLayout";
import { ResetPasswordForm } from "@/components/auth/forms/ResetPasswordForm";

export default function ResetPasswordPage() {
  return (
    <AuthLayout
      eyebrow="Set a new password"
      title={
        <>
          Choose a password you have <span className="italic font-normal text-walnut">not</span> used before.
        </>
      }
      subtitle="Strong, unique passwords protect the documents and research held in your workspace."
      visual={{
        eyebrow: "Account security",
        headline: (
          <>
            One change, and every old session <span className="italic font-normal text-brass-light">ends</span>.
          </>
        ),
        note: "Setting a new password signs out all previous sessions immediately. Access tokens are held in memory only, and the refresh cookie is invalidated on the server.",
      }}
      size="narrow"
    >
      <ResetPasswordForm />
    </AuthLayout>
  );
}
