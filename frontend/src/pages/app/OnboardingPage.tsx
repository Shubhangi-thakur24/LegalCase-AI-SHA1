import { useState, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import {
  Scale,
  GraduationCap,
  Briefcase,
  UserCheck,
  FolderOpen,
  Search,
  Landmark,
  FileText,
  ArrowRight,
  CheckCircle2,
} from "lucide-react";
import { useAuth } from "@/hooks/useAuth";
import { useAvatarSrc } from "@/hooks/useAvatarSrc";
import { initialsOf } from "@/utils/format";
import { Wordmark } from "@/components/Navbar";

interface RoleOption {
  id: string;
  title: string;
  subtitle: string;
  Icon: typeof Scale;
}

interface GoalOption {
  id: string;
  title: string;
  subtitle: string;
  Icon: typeof FolderOpen;
}

const ROLES: RoleOption[] = [
  {
    id: "ADVOCATE",
    title: "Advocate / Litigator",
    subtitle: "Practicing advocate before High Courts, District Courts, or Tribunals",
    Icon: Scale,
  },
  {
    id: "RESEARCHER",
    title: "Legal Researcher / Student",
    subtitle: "Law student, clerk, or researcher analyzing statutes and precedents",
    Icon: GraduationCap,
  },
  {
    id: "COUNSEL",
    title: "In-House Legal Counsel",
    subtitle: "Managing corporate litigation, compliance, and contract risks",
    Icon: Briefcase,
  },
  {
    id: "INDIVIDUAL",
    title: "Individual / Litigant",
    subtitle: "Tracking personal matters and exploring legal provisions",
    Icon: UserCheck,
  },
];

const GOALS: GoalOption[] = [
  {
    id: "CASE_MANAGEMENT",
    title: "Case Management & Docket Tracking",
    subtitle: "Track active matters, hearings, and orders in one place",
    Icon: FolderOpen,
  },
  {
    id: "PRECEDENT_RESEARCH",
    title: "Precedent & Judgment Research",
    subtitle: "Deep dual-engine research across Supreme Court and statutes",
    Icon: Search,
  },
  {
    id: "COURTROOM_SIM",
    title: "Courtroom Simulation & AI Bench",
    subtitle: "Simulate hearings, test arguments, and review reasoning",
    Icon: Landmark,
  },
  {
    id: "DOCUMENT_ANALYSIS",
    title: "Document OCR & Evidence Review",
    subtitle: "Extract provisions, index evidence, and spot contradictions",
    Icon: FileText,
  },
];

export default function OnboardingPage() {
  const navigate = useNavigate();
  const { user, updateProfile } = useAuth();
  const avatarSrc = useAvatarSrc(user?.avatarUrl);

  const initialRoleSet = Boolean(user?.professionalRole);
  const initialGoalSet = Boolean(user?.platformGoal);

  const [selectedRole, setSelectedRole] = useState<string>(
    user?.professionalRole || ""
  );
  const [selectedGoal, setSelectedGoal] = useState<string>(user?.platformGoal || "");
  const [roleDetail, setRoleDetail] = useState(user?.roleDetail || "");
  const [linkedinUrl, setLinkedinUrl] = useState(user?.linkedinUrl || "");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (user && initialRoleSet && initialGoalSet && user.roleDetail) {
      navigate("/dashboard", { replace: true });
    }
  }, [user, initialRoleSet, initialGoalSet, navigate]);

  const needRole = !initialRoleSet;
  const needGoal = !initialGoalSet;
  const detailLabel = selectedRole === "ADVOCATE" ? "Practice area and courts" : selectedRole === "RESEARCHER" ? "Institution and area of study" : selectedRole === "COUNSEL" ? "Organization and industry" : "State or jurisdiction";

  const canContinue =
    (!needRole || Boolean(selectedRole)) &&
    (!needGoal || Boolean(selectedGoal)) &&
    Boolean(roleDetail.trim()) &&
    !submitting;

  const handleComplete = async () => {
    if (!canContinue) return;
    if (linkedinUrl.trim()) {
      try {
        const linkedin = new URL(linkedinUrl.includes("://") ? linkedinUrl : `https://${linkedinUrl}`);
        if (!['linkedin.com', 'www.linkedin.com'].includes(linkedin.hostname)) throw new Error();
      } catch {
        setError("Enter a valid LinkedIn profile URL or leave it blank.");
        return;
      }
    }
    setSubmitting(true);
    setError(null);
    try {
      await updateProfile({
        professional_role: selectedRole || undefined,
        platform_goal: selectedGoal || undefined,
        role_detail: roleDetail.trim(),
        linkedin_url: linkedinUrl.trim() && (linkedinUrl.includes("://") ? linkedinUrl.trim() : `https://${linkedinUrl.trim()}`),
      });
      navigate("/dashboard", { replace: true });
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Failed to save profile. Please try again.";
      setError(msg);
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-ivory text-ink flex flex-col justify-between">
      {/* Top Brand Bar */}
      <header className="border-b border-line bg-paper/80 backdrop-blur-md px-6 py-4">
        <div className="mx-auto flex max-w-4xl items-center justify-between">
          <Wordmark to="/dashboard" />
          <span className="text-[11px] font-semibold tracking-wider uppercase text-muted">
            Workspace Profiling
          </span>
        </div>
      </header>

      {/* Main Container */}
      <main className="mx-auto w-full max-w-3xl flex-1 px-4 py-10 sm:px-6">
        {/* User Card & Greeting */}
        <div className="mb-8 flex items-center gap-4 rounded-xl border border-line bg-paper p-5 shadow-xs">
          {avatarSrc ? (
            <img
              src={avatarSrc}
              alt={user?.fullName || "User"}
              width={52}
              height={52}
              className="rounded-full border border-line object-cover"
            />
          ) : (
            <div className="grid h-13 w-13 shrink-0 place-items-center rounded-full border border-line bg-navy font-serif text-[17px] font-semibold text-ivory">
              {initialsOf(user?.fullName || user?.email || "U")}
            </div>
          )}
          <div className="min-w-0 flex-1">
            <h1 className="font-serif text-xl font-semibold tracking-tight text-ink sm:text-2xl">
              Welcome, {user?.fullName || "Counsel"}
            </h1>
            <p className="text-[13px] text-muted truncate">
              {user?.email} &bull; Tailor LegalCase AI to your workflow in 10 seconds.
            </p>
          </div>
        </div>

        {error && (
          <div className="mb-6 rounded-md border border-rose-200 bg-rose-50 p-3.5 text-[13px] text-rose-800">
            {error}
          </div>
        )}

        <div className="space-y-8">
          {/* Card 1: What describes you? */}
          {needRole && (
            <section aria-labelledby="role-question" className="space-y-3">
              <div className="flex items-center gap-2">
                <span className="grid h-6 w-6 place-items-center rounded-full bg-navy text-[12px] font-bold text-ivory">
                  1
                </span>
                <h2 id="role-question" className="font-serif text-lg font-semibold text-ink">
                  What describes you?
                </h2>
              </div>
              <p className="text-[13px] text-muted">
                Choose the role that best matches how you work with legal matters.
              </p>

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                {ROLES.map(({ id, title, subtitle, Icon }) => {
                  const isSelected = selectedRole === id;
                  return (
                    <button
                      key={id}
                      type="button"
                      onClick={() => { setSelectedRole(id); if (selectedRole !== id) setRoleDetail(""); }}
                      className={`group relative flex items-start gap-3.5 rounded-lg border p-4 text-left transition-all duration-200 ${
                        isSelected
                          ? "border-navy bg-navy/5 shadow-xs ring-1 ring-navy"
                          : "border-line bg-paper hover:border-brass/70 hover:bg-paper/80"
                      }`}
                    >
                      <div
                        className={`grid h-9 w-9 shrink-0 place-items-center rounded-md border transition-colors ${
                          isSelected
                            ? "border-navy bg-navy text-ivory"
                            : "border-line bg-ivory text-muted group-hover:text-ink"
                        }`}
                      >
                        <Icon className="h-4.5 w-4.5" aria-hidden />
                      </div>
                      <div className="min-w-0 flex-1">
                        <p className="text-[13.5px] font-semibold text-ink">{title}</p>
                        <p className="mt-0.5 text-[12px] leading-relaxed text-muted">
                          {subtitle}
                        </p>
                      </div>
                      {isSelected && (
                        <CheckCircle2
                          className="h-4.5 w-4.5 shrink-0 text-navy"
                          aria-hidden
                        />
                      )}
                    </button>
                  );
                })}
              </div>
            </section>
          )}

          {/* Card 2: What will you use this platform for? */}
          {needGoal && (
            <section aria-labelledby="goal-question" className="space-y-3">
              <div className="flex items-center gap-2">
                <span className="grid h-6 w-6 place-items-center rounded-full bg-navy text-[12px] font-bold text-ivory">
                  {needRole ? 2 : 1}
                </span>
                <h2 id="goal-question" className="font-serif text-lg font-semibold text-ink">
                  What will you use LegalCase AI for?
                </h2>
              </div>
              <p className="text-[13px] text-muted">
                Select your primary objective to customize your default tools and dashboard.
              </p>

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                {GOALS.map(({ id, title, subtitle, Icon }) => {
                  const isSelected = selectedGoal === id;
                  return (
                    <button
                      key={id}
                      type="button"
                      onClick={() => setSelectedGoal(id)}
                      className={`group relative flex items-start gap-3.5 rounded-lg border p-4 text-left transition-all duration-200 ${
                        isSelected
                          ? "border-navy bg-navy/5 shadow-xs ring-1 ring-navy"
                          : "border-line bg-paper hover:border-brass/70 hover:bg-paper/80"
                      }`}
                    >
                      <div
                        className={`grid h-9 w-9 shrink-0 place-items-center rounded-md border transition-colors ${
                          isSelected
                            ? "border-navy bg-navy text-ivory"
                            : "border-line bg-ivory text-muted group-hover:text-ink"
                        }`}
                      >
                        <Icon className="h-4.5 w-4.5" aria-hidden />
                      </div>
                      <div className="min-w-0 flex-1">
                        <p className="text-[13.5px] font-semibold text-ink">{title}</p>
                        <p className="mt-0.5 text-[12px] leading-relaxed text-muted">
                          {subtitle}
                        </p>
                      </div>
                      {isSelected && (
                        <CheckCircle2
                          className="h-4.5 w-4.5 shrink-0 text-navy"
                          aria-hidden
                        />
                      )}
                    </button>
                  );
                })}
              </div>
            </section>
          )}

          <section aria-labelledby="role-detail-question" className="space-y-3">
            <label id="role-detail-question" htmlFor="role-detail" className="block font-serif text-lg font-semibold text-ink">
              {selectedRole ? detailLabel : "One more detail about your work"}
            </label>
            <input id="role-detail" value={roleDetail} onChange={(event) => setRoleDetail(event.target.value)} maxLength={255} required
              className="min-h-11 w-full rounded-md border border-line bg-paper px-3 py-2.5 text-sm outline-none focus:border-navy focus:ring-2 focus:ring-brass/25"
              placeholder={selectedRole ? `Add your ${detailLabel.toLowerCase()}` : "Choose a role to see the relevant detail"} disabled={!selectedRole} />
          </section>

          <section className="space-y-2">
            <label htmlFor="linkedin-url" className="block text-sm font-semibold text-ink">LinkedIn profile <span className="font-normal text-muted">(optional)</span></label>
            <input id="linkedin-url" type="url" value={linkedinUrl} onChange={(event) => setLinkedinUrl(event.target.value)} maxLength={500}
              className="min-h-11 w-full rounded-md border border-line bg-paper px-3 py-2.5 text-sm outline-none focus:border-navy focus:ring-2 focus:ring-brass/25"
              placeholder="https://www.linkedin.com/in/your-name" />
          </section>

          {/* Action Row */}
          <div className="flex items-center justify-between border-t border-line pt-6">
            <button
              type="button"
              onClick={() => navigate("/dashboard")}
              className="text-[12.5px] text-muted hover:text-ink transition-colors"
            >
              Skip for now
            </button>

            <button
              type="button"
              onClick={handleComplete}
              disabled={!canContinue}
              aria-busy={submitting || undefined}
              data-loop-loader={submitting ? "true" : undefined}
              className="flex items-center gap-2 rounded-md bg-navy px-5 py-2.5 text-[13px] font-semibold text-ivory shadow-sm transition-all duration-200 hover:bg-navy/90 disabled:opacity-50 disabled:cursor-not-allowed"
            >
              <span>{submitting ? "Saving preferences..." : "Continue to Dashboard"}</span>
              <ArrowRight className="h-4 w-4" aria-hidden />
            </button>
          </div>
        </div>
      </main>

      {/* Footer */}
      <footer className="border-t border-line py-4 text-center text-[11.5px] text-muted">
        LegalCase AI &bull; Smart Legal Practice & Research System
      </footer>
    </div>
  );
}
