import { AuthLayout } from "@/components/auth/AuthLayout";
import { RegisterForm } from "@/components/auth/forms/RegisterForm";

export default function RegisterPage() {
  return (
    <AuthLayout
      eyebrow="Create your account"
      title={
        <>
          Begin with your own <span className="italic font-normal text-walnut">documents</span>.
        </>
      }
      subtitle="Create a workspace for legal practice, research or study, with documents, evidence and analysis kept together."
      visual={{
        eyebrow: "Built for legal work",
        headline: (
          <>
            A workspace that <span className="italic font-normal text-brass-light">shows its reasoning</span>.
          </>
        ),
        note: "LegalCase supports lawyers, advocates, legal researchers and law students working with judgments, orders, petitions, contracts and other legal documents.",
      }}
      footer={
        <p className="text-[13px] leading-relaxed text-muted">
          Accounts are for research and understanding. LegalCase AI does not provide legal advice, does not predict
          court decisions, and its courtroom simulation is educational only.
        </p>
      }
    >
      <RegisterForm />
    </AuthLayout>
  );
}
