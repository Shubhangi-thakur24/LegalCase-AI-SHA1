import { useNavigate } from "react-router-dom";
import { Wordmark } from "@/components/Navbar";
import { RegisterForm } from "@/components/auth/forms/RegisterForm";

export default function RegisterPage() {
  const navigate = useNavigate();

  return (
    <div className="kd-page">
      <div className="kd-split">
        <aside className="kd-panel" aria-label="LegalCase AI branding">
          <div className="kd-panel-inner">
            <div className="flex h-full flex-col justify-between">
              <div>
                <Wordmark to="/" />
                <p className="kd-brand-sub mt-2">Bilingual Legal Intelligence Platform</p>
                <h1 className="kd-headline mt-6 sm:mt-8">Professional Case Intelligence</h1>
                <p className="kd-body mt-4 sm:mt-6 max-w-[30rem]">
                  Create your LegalCase AI account to conduct statutory research, analyze case records, and run educational courtroom simulations.
                </p>
              </div>

              <div className="border-t border-kd-line/30 pt-8 sm:pt-10 mt-auto">
                <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-kd-muted">
                  LegalCase AI &middot; Legal research assistant
                </p>
              </div>
            </div>
          </div>
        </aside>

        <section className="kd-form-side">
          <RegisterForm onLogin={() => navigate("/login", { replace: true })} />
        </section>
      </div>
    </div>
  );
}

