import { useEffect, useRef, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { Loader2, Phone, ArrowLeft, CheckCircle2 } from "lucide-react";
import { useAuth } from "@/hooks/useAuth";
import { apiRequest } from "@/services/apiClient";
import {
  sendPhoneOtp,
  verifyPhoneOtp,
  formatE164Phone,
  isFirebaseConfigured,
  initFirebase,
} from "@/services/firebase";
import { AuthAlert } from "@/components/auth/AuthAlert";

const PHONE_STORAGE_KEY = "kd-register-phone";
const PROOF_STORAGE_KEY = "kd-phone-proof";

function maskPhone(phone: string): string {
  const digits = phone.replace(/\D/g, "");
  if (digits.length < 4) return phone;
  return "*".repeat(digits.length - 4) + digits.slice(-4);
}

export default function VerifyOTPPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const { user, refreshSession } = useAuth();
  const [phone, setPhone] = useState("");
  const [otp, setOtp] = useState("");
  const [otpLoading, setOtpLoading] = useState(false);
  const [otpError, setOtpError] = useState<string | null>(null);
  const [resendCooldown, setResendCooldown] = useState(0);
  const [verified, setVerified] = useState(false);
  const cooldownRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const hasSentRef = useRef(false);

  const phoneFromUrl = searchParams.get("phone") ?? "";
  const storedPhone = localStorage.getItem(PHONE_STORAGE_KEY) ?? "";
  const resolvedPhone = phoneFromUrl || storedPhone || phone;

  useEffect(() => {
    if (resolvedPhone && !phone) setPhone(resolvedPhone);
  }, [resolvedPhone, phone]);

  useEffect(() => {
    if ((phoneFromUrl || storedPhone) && !hasSentRef.current && !verified) {
      hasSentRef.current = true;
      sendOtp();
    }
    return () => { if (cooldownRef.current) clearInterval(cooldownRef.current); };
  }, []);

  useEffect(() => {
    if (verified) {
      localStorage.removeItem(PHONE_STORAGE_KEY);
      navigate(user ? "/settings" : "/register", { replace: true });
    }
  }, [verified, user, navigate]);

  const sendOtp = async () => {
    setOtpError(null);
    if (!isFirebaseConfigured()) {
      setOtpError("Firebase is not configured. Please use e-mail registration instead.");
      return;
    }
    initFirebase();
    const full = formatE164Phone(phone.trim());
    if (!full || full.length < 7) { setOtpError("Please enter a valid mobile number (e.g. 9876543210)."); return; }
    try {
      setOtpLoading(true);
      localStorage.setItem(PHONE_STORAGE_KEY, full);
      await sendPhoneOtp(full, "kd-recaptcha-container");
      setResendCooldown(60);
      if (cooldownRef.current) clearInterval(cooldownRef.current);
      cooldownRef.current = setInterval(() => {
        setResendCooldown((c) => {
          if (c <= 1) { clearInterval(cooldownRef.current!); cooldownRef.current = null; return 0; }
          return c - 1;
        });
      }, 1000);
    } catch (e) {
      setOtpError(e instanceof Error ? e.message : "Failed to send OTP");
    } finally {
      setOtpLoading(false);
    }
  };

  const handleOtpSubmit = async () => {
    setOtpError(null);
    if (!otp || otp.length !== 6) { setOtpError("Please enter a six-digit code."); return; }
    try {
      setOtpLoading(true);
      const idToken = await verifyPhoneOtp(otp);
      const data = await apiRequest<{ verified: boolean; phone?: string; phone_verification_proof?: string }>(
        "/auth/firebase-phone-verify",
        {
          method: "POST",
          body: { firebase_id_token: idToken },
        }
      );
      const proof = data.phone_verification_proof ?? null;
      localStorage.setItem(PROOF_STORAGE_KEY, proof ?? "");
      if (user) {
        await refreshSession().catch(() => {});
      }
      setVerified(true);
    } catch (e) {
      setOtpError(e instanceof Error ? e.message : "Verification failed");
    } finally {
      setOtpLoading(false);
    }
  };

  const resendOtp = async () => {
    if (resendCooldown > 0) return;
    await sendOtp();
  };

  const maskedPhone = phone ? maskPhone(phone) : "";

  return (
    <div className="kd-page">
      <div className="kd-split">
        <aside className="kd-panel" aria-label="LegalCase AI branding">
          <div className="kd-panel-inner">
            <div>
              <Link to="/" className="inline-flex items-center gap-2.5" aria-label="LegalCase AI home">
                <Phone className="h-5 w-5 text-kd-blue" aria-hidden />
                <span className="kd-brand-title">LegalCase<span className="text-kd-blue"> AI</span></span>
              </Link>
              <p className="kd-brand-sub mt-1">Your Legal Intelligence Partner</p>
              <h1 className="kd-headline mt-6 sm:mt-8">
                Verify Your Mobile Number
              </h1>
              <p className="kd-body mt-5 sm:mt-7 max-w-[30rem]">
                Enter the six-digit code sent to your mobile number to continue creating your account.
              </p>
            </div>
            <div className="border-t border-kd-line/30 pt-8 sm:pt-10 mt-auto">
              <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-kd-muted">
                LegalCase AI &middot; Legal research assistant
              </p>
            </div>
          </div>
        </aside>

        <section className="kd-form-side">
          <div className="kd-card">
            <div className="flex items-center justify-between mb-8">
              <div className="flex flex-col gap-1">
                <p className="text-[11px] font-semibold uppercase tracking-[0.2em] text-kd-slate">Mobile verification</p>
                <h2 className="font-serif text-kd-ink text-[1.75rem] font-semibold leading-tight">Verify OTP</h2>
              </div>
              <Link
                to="/register"
                onClick={(e) => { e.preventDefault(); navigate("/register", { replace: true }); }}
                className="kd-link text-[13px]"
              >
                <ArrowLeft className="h-4 w-4" aria-hidden /> Back to sign up
              </Link>
            </div>

            {maskedPhone && (
              <p className="text-kd-slate text-[14px] leading-relaxed mb-10">
                Code sent to <span className="font-semibold text-kd-ink">{maskedPhone}</span>
              </p>
            )}

            {phoneFromUrl || storedPhone ? null : (
              <div className="mb-6">
                <label className="kd-field-label">Mobile number</label>
                <input
                  type="tel"
                  value={phone}
                  onChange={(e) => setPhone(e.target.value.replace(/\D/g, "").slice(0, 15))}
                  placeholder="9876543210"
                  className="kd-field-input"
                  disabled={otpLoading}
                />
                <button
                  type="button"
                  disabled={otpLoading || !phone || resendCooldown > 0}
                  onClick={sendOtp}
                  className="mt-3 kd-btn-social disabled:opacity-50 disabled:pointer-events-none"
                >
                  {otpLoading ? <Loader2 className="h-4 w-4 animate-spin motion-reduce:animate-none" aria-hidden /> : "Send code"}
                </button>
              </div>
            )}

            <AuthAlert tone="error" show={Boolean(otpError)} title="Verification failed">
              {otpError}
            </AuthAlert>

            <div className="space-y-4">
              <input
                type="text"
                inputMode="numeric"
                maxLength={6}
                value={otp}
                onChange={(e) => setOtp(e.target.value.replace(/\D/g, "").slice(0, 6))}
                className="kd-otp-input"
                placeholder="••••••"
                aria-label="Six-digit OTP code"
                disabled={otpLoading}
              />
              {resendCooldown > 0 ? (
                <p className="text-[12px] text-kd-muted text-center">
                  Resend code in {resendCooldown}s
                </p>
              ) : (
                <button
                  type="button"
                  disabled={otpLoading}
                  onClick={resendOtp}
                  className="text-[12px] font-semibold text-kd-slate hover:text-kd-coffee-brown transition-colors duration-200 underline"
                >
                  Resend code
                </button>
              )}
              <button
                type="button"
                disabled={otpLoading || otp.length !== 6}
                onClick={handleOtpSubmit}
                className="kd-btn-coffee disabled:opacity-50 disabled:pointer-events-none"
              >
                {otpLoading ? (
                  <span role="status" className="flex items-center gap-2"><Loader2 className="h-4 w-4 animate-spin motion-reduce:animate-none" aria-hidden /> Verifying…</span>
                ) : (
                  <span>Verify code</span>
                )}
              </button>
            </div>

            {verified && (
              <div className="mt-6 flex items-center gap-2 text-kd-success">
                <CheckCircle2 className="h-5 w-5" aria-hidden />
                <span className="font-semibold text-kd-ink">Mobile number verified.</span>
              </div>
            )}
            <div id="kd-recaptcha-container" />
          </div>
        </section>
      </div>
    </div>
  );
}
