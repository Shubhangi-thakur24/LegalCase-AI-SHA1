import { AuthLayout } from "@/components/auth/AuthLayout";
import { VerifyAccountForm } from "@/components/auth/forms/VerifyAccountForm";

export default function VerifyAccountPage() {
  return (
    <AuthLayout
      eyebrow="Account verification"
      size="narrow"
      title={
        <>
          Confirm your address to <span className="italic font-normal text-walnut">activate</span> your workspace.
        </>
      }
      subtitle="Verification protects your documents and makes sure account recovery always reaches you."
      visual={{
        eyebrow: "Verification",
        headline: (
          <>
            One code, and your workspace <span className="italic font-normal text-brass-light">opens</span>.
          </>
        ),
        note: "Verification codes are valid for twenty-four hours and can be used once. If a code has expired, request a new one — your details stay exactly as you entered them.",
      }}
    >
      <VerifyAccountForm />
    </AuthLayout>
  );
}
