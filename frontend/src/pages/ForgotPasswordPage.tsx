import { AuthLayout } from "@/components/auth/AuthLayout";
import { ForgotPasswordForm } from "@/components/auth/forms/ForgotPasswordForm";

export default function ForgotPasswordPage() {
  return (
    <AuthLayout
      eyebrow="Password recovery"
      size="narrow"
      title={
        <>
          Let us get you back <span className="italic font-normal text-walnut">in</span>.
        </>
      }
      subtitle="Enter the e-mail address on your account and we will send a single-use link to set a new password."
      visual={{
        eyebrow: "Account recovery",
        headline: (
          <>
            Recovery that never <span className="italic font-normal text-brass-light">gives away</span> an account.
          </>
        ),
        note: "Reset links are single-use and expire in sixty minutes. We never confirm whether an address is registered, so an unanswered request reveals nothing about your account.",
      }}
    >
      <ForgotPasswordForm />
    </AuthLayout>
  );
}
