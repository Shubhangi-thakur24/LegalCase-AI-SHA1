import type { ReactNode } from "react";
import { useAuth } from "@/hooks/useAuth";
import { ContentContainer } from "@/components/layout/ContentContainer";
import { PageHeader } from "@/components/layout/PageHeader";
import { AuthLoading } from "@/components/auth/states/AuthLoading";
import { AuthModeBadge } from "@/components/auth/AuthModeBadge";
import { ButtonLink } from "@/components/ui/Button";
import { InlineNotice } from "@/components/ui/States";

export default function AdminPage() {
  const { user } = useAuth();

  if (!user) return <AuthLoading label="Loading administration" fullScreen={false} />;

  return (
    <ContentContainer>
      <PageHeader
        eyebrow="Administration"
        title="Platform administration."
        description="Platform-level controls are shown only for accounts the backend has issued an administrator role."
      />

      <div className="mt-2 grid gap-8 lg:grid-cols-12 lg:gap-12">
        <div className="lg:col-span-8">
          <section className="border-t border-line pt-8">
            <h2 className="font-serif text-[1.4rem] font-medium leading-tight text-ink">User &amp; role management</h2>
            <p className="mt-2 text-[13px] leading-relaxed text-muted">
              Managing accounts, roles and permissions is enforced by the backend. Those controls appear here once the
              administration endpoints are exposed by the service.
            </p>
            <div className="mt-6 border border-dashed border-line bg-paper/60 p-8 text-center">
              <p className="font-serif text-[1.3rem] text-ink">Administration controls are not exposed yet.</p>
              <p className="mx-auto mt-1.5 max-w-md text-[13.5px] leading-relaxed text-muted">
                  User and role management will appear here once the administration endpoints are enabled by the
                  LegalCase service.
                </p>
            </div>
          </section>

          <section className="mt-10 border-t border-line pt-8">
            <h2 className="font-serif text-[1.4rem] font-medium leading-tight text-ink">Platform</h2>
            <p className="mt-2 text-[13px] leading-relaxed text-muted">
              Platform configuration is managed by the service and is not editable from this interface until the
              administration endpoints are available.
            </p>
            <div className="mt-6 border border-dashed border-line bg-paper/60 p-8 text-center">
              <p className="font-serif text-[1.3rem] text-ink">No service configuration is editable yet.</p>
              <p className="mx-auto mt-1.5 max-w-md text-[13.5px] leading-relaxed text-muted">
                System configuration is not yet exposed by the service. It will be available to administrators here once
                the administration endpoints are enabled.
              </p>
            </div>
          </section>

          <section className="mt-10 border-t border-line pt-8">
            <h2 className="font-serif text-[1.4rem] font-medium leading-tight text-ink">Your account</h2>
            <p className="mt-2 text-[13px] leading-relaxed text-muted">
              Manage your own account, security and preferences from your personal settings.
            </p>
            <ButtonLink to="/settings" size="sm" variant="secondary" className="mt-4">
              Open your settings
            </ButtonLink>
          </section>
        </div>

        <div className="lg:col-span-4">
          <section className="border-t border-line pt-8">
            <h2 className="font-serif text-[1.4rem] font-medium leading-tight text-ink">Signed in as</h2>
            <dl className="mt-4 grid gap-4">
              <div>
                <dt className="text-[10.5px] font-semibold uppercase tracking-[0.16em] text-muted">Name</dt>
                <dd className="mt-1 break-words text-[14.5px] text-ink">{user.fullName}</dd>
              </div>
              <div>
                <dt className="text-[10.5px] font-semibold uppercase tracking-[0.16em] text-muted">E-mail</dt>
                <dd className="mt-1 break-words text-[14.5px] text-ink">{user.email}</dd>
              </div>
              <div>
                <dt className="text-[10.5px] font-semibold uppercase tracking-[0.16em] text-muted">Role</dt>
                <dd className="mt-1 flex items-center gap-2 text-[14.5px] capitalize text-ink">
                  {user.role}
                  {user.role === "admin" && <Pill>Administrator</Pill>}
                </dd>
              </div>
            </dl>
            <div className="mt-6">
              <AuthModeBadge />
            </div>
            <InlineNotice className="mt-4">
              Administrator access is granted by the backend and enforced on every administrative endpoint.
            </InlineNotice>
          </section>
        </div>
      </div>
    </ContentContainer>
  );
}

function Pill({ children }: { children: ReactNode }) {
  return (
    <span className="inline-flex items-center border border-indigo-ai/30 bg-indigo-soft px-2 py-0.5 text-[10px] font-semibold uppercase tracking-[0.12em] text-indigo-ai">
      {children}
    </span>
  );
}
