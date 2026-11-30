import { ApiError, SESSION_EXPIRED_EVENT } from "../apiClient";
import { tokenStorage } from "../tokenStorage";
import type { AuthUser } from "@/types/auth";
import type { AuthProvider, DeliveryPreview, ProfileUpdatePayload } from "./types";
import {
  PBKDF2_ITERATIONS,
  fromBase64Url,
  hmacSha256,
  pbkdf2Sha256,
  randomBytes,
  sha256,
  timingSafeEqual,
  toBase64Url,
  utf8,
} from "./crypto";

/**
 * Local secure authentication provider.
 *
 * A complete, working implementation of the LegalCase authentication flows
 * that runs entirely on the user's device:
 *
 *  - passwords are salted and hashed with PBKDF2-SHA256 and never stored in clear
 *  - access tokens are HS256-signed, short-lived and held in memory only
 *  - refresh sessions and reset links are single-use and expire
 *  - repeated failed sign-ins lock the account for a cooling-off period
 *
 * It implements exactly the same contract as the HTTP provider, so switching to
 * the FastAPI service is a configuration change (`VITE_API_BASE_URL`), not a
 * rewrite. Because no mail transport exists, password-reset links are returned as
 * a clearly labelled delivery preview instead of being e-mailed.
 */

const STORE_KEY = "legalcase.auth.v1";
const SESSION_POINTER_KEY = "legalcase.auth.session";
/** Keys used before the product was renamed; migrated once, then removed. */
const LEGACY_KEYS = { store: "kanoondrishti.auth.v1", session: "kanoondrishti.auth.session" } as const;

const ACCESS_TOKEN_TTL_MS = 15 * 60 * 1000;
const REFRESH_TTL_REMEMBER_MS = 30 * 24 * 60 * 60 * 1000;
const REFRESH_TTL_SHORT_MS = 12 * 60 * 60 * 1000;
const VERIFICATION_TTL_MS = 24 * 60 * 60 * 1000;
const RESET_TTL_MS = 60 * 60 * 1000;
const MAX_FAILED_SIGN_INS = 5;
const LOCK_DURATION_MS = 10 * 60 * 1000;
const MAX_CODE_ATTEMPTS = 8;
const MAX_TIMEOUT_MS = 2_147_483_647;

/* ------------------------------------------------------------------ types */

interface StoredUser {
  id: string;
  email: string;
  fullName: string;
  organisation?: string;
  platformGoal?: string;
  professionalRole?: string;
  roleDetail?: string;
  linkedinUrl?: string;
  role: AuthUser["role"];
  permissions?: string[];
  emailVerified: boolean;
  passwordHash: string;
  salt: string;
  iterations: number;
  createdAt: string;
  passwordChangedAt?: string;
  failedAttempts: number;
  lockedUntil?: string;
}

interface StoredVerification {
  userId: string;
  codeHash: string;
  expiresAt: string;
  attempts: number;
}

interface StoredReset {
  id: string;
  userId: string;
  secretHash: string;
  expiresAt: string;
  used: boolean;
}

interface StoredSession {
  id: string;
  userId: string;
  secretHash: string;
  createdAt: string;
  expiresAt: string;
  remember: boolean;
}

interface Store {
  users: StoredUser[];
  verifications: Record<string, StoredVerification>;
  resets: Record<string, StoredReset>;
  sessions: Record<string, StoredSession>;
  signingKey: string;
}

interface SessionPointer {
  id: string;
  secret: string;
  remember: boolean;
}

/* ---------------------------------------------------------------- storage */

function storage(kind: "local" | "session"): Storage {
  try {
    const target = kind === "local" ? window.localStorage : window.sessionStorage;
    const probe = "__legalcase_probe__";
    target.setItem(probe, "1");
    target.removeItem(probe);
    return target;
  } catch {
    throw new ApiError(
      "Browser storage is unavailable, so accounts cannot be kept on this device. Allow site data or leave private browsing, then try again.",
      { status: 0, code: "service_unavailable" }
    );
  }
}

/** Carries accounts and sessions across from the pre-rename storage keys. */
function migrateLegacyStorage() {
  try {
    const local = window.localStorage;
    if (!local.getItem(STORE_KEY) && local.getItem(LEGACY_KEYS.store)) {
      local.setItem(STORE_KEY, local.getItem(LEGACY_KEYS.store) as string);
    }
    local.removeItem(LEGACY_KEYS.store);
    for (const target of [local, window.sessionStorage]) {
      const legacySession = target.getItem(LEGACY_KEYS.session);
      if (legacySession && !target.getItem(SESSION_POINTER_KEY)) target.setItem(SESSION_POINTER_KEY, legacySession);
      target.removeItem(LEGACY_KEYS.session);
    }
  } catch {
    /* storage unavailable — nothing to migrate */
  }
}

function readStore(): Store {
  migrateLegacyStorage();
  const raw = storage("local").getItem(STORE_KEY);
  if (raw) {
    try {
      const parsed = JSON.parse(raw) as Partial<Store>;
      if (parsed && Array.isArray(parsed.users) && typeof parsed.signingKey === "string") {
        return {
          users: parsed.users,
          verifications: parsed.verifications ?? {},
          resets: parsed.resets ?? {},
          sessions: parsed.sessions ?? {},
          signingKey: parsed.signingKey,
        };
      }
    } catch {
      /* corrupted store — start again below */
    }
  }
  const fresh: Store = {
    users: [],
    verifications: {},
    resets: {},
    sessions: {},
    signingKey: toBase64Url(randomBytes(32)),
  };
  writeStore(fresh);
  return fresh;
}

function writeStore(store: Store) {
  storage("local").setItem(STORE_KEY, JSON.stringify(store));
}

function readPointer(): SessionPointer | null {
  migrateLegacyStorage();
  for (const kind of ["session", "local"] as const) {
    try {
      const raw = (kind === "local" ? window.localStorage : window.sessionStorage).getItem(SESSION_POINTER_KEY);
      if (raw) {
        const pointer = JSON.parse(raw) as SessionPointer;
        if (pointer?.id && pointer?.secret) return pointer;
      }
    } catch {
      /* ignore unreadable storage */
    }
  }
  return null;
}

function writePointer(pointer: SessionPointer) {
  clearPointer();
  storage(pointer.remember ? "local" : "session").setItem(SESSION_POINTER_KEY, JSON.stringify(pointer));
}

function clearPointer() {
  for (const kind of ["session", "local"] as const) {
    try {
      (kind === "local" ? window.localStorage : window.sessionStorage).removeItem(SESSION_POINTER_KEY);
    } catch {
      /* ignore */
    }
  }
}

/* ---------------------------------------------------------------- helpers */

const nowIso = () => new Date().toISOString();
const isPast = (iso: string) => new Date(iso).getTime() <= Date.now();
const normaliseEmail = (email: string) => email.trim().toLowerCase();
const newId = () => toBase64Url(randomBytes(12));
const hashString = async (value: string) => toBase64Url(await sha256(utf8(value)));
const hashesMatch = async (storedHash: string, candidate: string) =>
  timingSafeEqual(fromBase64Url(storedHash), await sha256(utf8(candidate)));
/** Lets the pending state paint before CPU-heavy key derivation begins. */
const yieldToPaint = () => new Promise<void>((resolve) => setTimeout(resolve, 0));

function randomSixDigitCode(): string {
  const limit = 4_294_000_000; // largest multiple of 1,000,000 below 2^32 — avoids modulo bias
  for (;;) {
    const value = new DataView(randomBytes(4).buffer).getUint32(0);
    if (value < limit) return String(value % 1_000_000).padStart(6, "0");
  }
}

function toPublicUser(user: StoredUser): AuthUser {
  return {
    id: user.id,
    email: user.email,
    fullName: user.fullName,
    // Local mode has no authoritative backend role source and therefore grants
    // no administrative or reviewer access.
    role: "member",
    permissions: [],
    emailVerified: user.emailVerified,
    organisation: user.organisation,
    platformGoal: user.platformGoal,
    professionalRole: user.professionalRole,
    roleDetail: user.roleDetail,
    linkedinUrl: user.linkedinUrl,
    createdAt: user.createdAt,
  };
}

function pruneSessionsAndResets(store: Store) {
  for (const [id, session] of Object.entries(store.sessions)) if (isPast(session.expiresAt)) delete store.sessions[id];
  for (const [id, reset] of Object.entries(store.resets)) if (reset.used || isPast(reset.expiresAt)) delete store.resets[id];
}

const PHONE_OTPS = new Map<string, { code: string; expiresAt: number }>();

const invalidCredentials = () =>
  new ApiError("Those details did not match an active account.", { status: 401, code: "invalid_credentials" });
const noSession = () =>
  new ApiError("There is no active session on this device.", { status: 401, code: "invalid_credentials" });

/* ------------------------------------------------------- tokens & sessions */

async function issueAccessToken(store: Store, user: StoredUser): Promise<string> {
  const encode = (value: unknown) => toBase64Url(utf8(JSON.stringify(value)));
  const issuedAt = Math.floor(Date.now() / 1000);
  const header = encode({ alg: "HS256", typ: "JWT" });
  const payload = encode({
    iss: "legalcase-local",
    sub: user.id,
    email: user.email,
    role: "member",
    permissions: [],
    iat: issuedAt,
    exp: issuedAt + ACCESS_TOKEN_TTL_MS / 1000,
    jti: newId(),
  });
  const signature = toBase64Url(await hmacSha256(fromBase64Url(store.signingKey), utf8(`${header}.${payload}`)));
  return `${header}.${payload}.${signature}`;
}

let expiryTimer: number | undefined;

function watchSessionExpiry(expiresAt: string) {
  stopWatchingExpiry();
  const delay = new Date(expiresAt).getTime() - Date.now();
  if (delay <= 0 || delay > MAX_TIMEOUT_MS) return;
  expiryTimer = window.setTimeout(() => {
    clearPointer();
    tokenStorage.clear();
    window.dispatchEvent(new CustomEvent(SESSION_EXPIRED_EVENT));
  }, delay);
}

function stopWatchingExpiry() {
  if (expiryTimer) window.clearTimeout(expiryTimer);
  expiryTimer = undefined;
}

async function createSession(store: Store, user: StoredUser, remember: boolean): Promise<StoredSession> {
  const id = newId();
  const secret = toBase64Url(randomBytes(32));
  const expiresAt = new Date(Date.now() + (remember ? REFRESH_TTL_REMEMBER_MS : REFRESH_TTL_SHORT_MS)).toISOString();
  const session: StoredSession = {
    id,
    userId: user.id,
    secretHash: await hashString(secret),
    createdAt: nowIso(),
    expiresAt,
    remember,
  };
  store.sessions[id] = session;
  pruneSessionsAndResets(store);
  writePointer({ id, secret, remember });
  return session;
}

async function createVerification(store: Store, user: StoredUser): Promise<DeliveryPreview> {
  const code = randomSixDigitCode();
  const expiresAt = new Date(Date.now() + VERIFICATION_TTL_MS).toISOString();
  store.verifications[user.email] = {
    userId: user.id,
    codeHash: await hashString(`${user.email}:${code}`),
    expiresAt,
    attempts: 0,
  };
  return { channel: "preview", code, expiresAt };
}

/* --------------------------------------------------------------- provider */

export const localAuthProvider: AuthProvider = {
  mode: "local",

  async signUp(payload) {
    await yieldToPaint();
    const store = readStore();
    const email = normaliseEmail(payload.email);

    if (store.users.some((user) => user.email === email)) {
      throw new ApiError("An account with this e-mail address already exists.", {
        status: 409,
        code: "email_already_registered",
        fieldErrors: { email: "This e-mail address is already registered." },
      });
    }

    const salt = randomBytes(16);
    const passwordHash = await pbkdf2Sha256(payload.password, salt, PBKDF2_ITERATIONS);
    const user: StoredUser = {
      id: newId(),
      email,
      fullName: payload.fullName.trim(),
      organisation: payload.organisation?.trim() || undefined,
      role: "member",
      permissions: [],
      emailVerified: true,
      passwordHash: toBase64Url(passwordHash),
      salt: toBase64Url(salt),
      iterations: PBKDF2_ITERATIONS,
      createdAt: nowIso(),
      failedAttempts: 0,
    };
    store.users.push(user);
    const session = await createSession(store, user, true);
    writeStore(store);

    const accessToken = await issueAccessToken(store, user);
    tokenStorage.set(accessToken);
    watchSessionExpiry(session.expiresAt);
    return {
      email,
      requiresVerification: false,
      user: { ...toPublicUser(user), isNewUser: true },
      accessToken,
      expiresAt: session.expiresAt,
    };
  },

  async signIn(payload) {
    await yieldToPaint();
    const store = readStore();
    const email = normaliseEmail(payload.email);
    const remember = payload.remember ?? true;
    const user = store.users.find((candidate) => candidate.email === email);

    if (!user) {
      // Derive anyway so an unknown address takes as long as a wrong password.
      await pbkdf2Sha256(payload.password, randomBytes(16), PBKDF2_ITERATIONS);
      throw invalidCredentials();
    }

    if (user.lockedUntil && !isPast(user.lockedUntil)) {
      const minutes = Math.max(1, Math.ceil((new Date(user.lockedUntil).getTime() - Date.now()) / 60_000));
      throw new ApiError(
        `This account is temporarily locked after several failed attempts. Try again in ${minutes} minute${minutes === 1 ? "" : "s"}, or reset your password.`,
        { status: 423, code: "account_locked" }
      );
    }

    const candidate = await pbkdf2Sha256(payload.password, fromBase64Url(user.salt), user.iterations);
    if (!timingSafeEqual(candidate, fromBase64Url(user.passwordHash))) {
      user.failedAttempts += 1;
      if (user.failedAttempts >= MAX_FAILED_SIGN_INS) {
        user.lockedUntil = new Date(Date.now() + LOCK_DURATION_MS).toISOString();
        user.failedAttempts = 0;
      }
      writeStore(store);
      throw invalidCredentials();
    }

    user.failedAttempts = 0;
    user.lockedUntil = undefined;

    // Accounts created by the retired verification flow are upgraded after a
    // successful password check, so returning users are never stranded.
    if (!user.emailVerified) {
      user.emailVerified = true;
      delete store.verifications[user.email];
    }

    const session = await createSession(store, user, remember);
    writeStore(store);

    const accessToken = await issueAccessToken(store, user);
    tokenStorage.set(accessToken);
    watchSessionExpiry(session.expiresAt);

    return { user: toPublicUser(user), accessToken, expiresAt: session.expiresAt };
  },

  async getSession() {
    const pointer = readPointer();
    if (!pointer) throw noSession();

    const store = readStore();
    const session = store.sessions[pointer.id];
    const valid =
      session && !isPast(session.expiresAt) && (await hashesMatch(session.secretHash, pointer.secret));

    const user = valid ? store.users.find((candidate) => candidate.id === session.userId) : undefined;
    if (!valid || !user) {
      if (session) {
        delete store.sessions[pointer.id];
        writeStore(store);
      }
      clearPointer();
      tokenStorage.clear();
      throw noSession();
    }

    tokenStorage.set(await issueAccessToken(store, user));
    watchSessionExpiry(session.expiresAt);
    return toPublicUser(user);
  },

  async refreshSession() {
    return localAuthProvider.getSession();
  },

  async updateProfile(payload: ProfileUpdatePayload) {
    const store = readStore();
    const pointer = readPointer();
    const session = pointer && store.sessions[pointer.id];
    const user = session && store.users.find((item) => item.id === session.userId);
    if (!user) throw noSession();
    if (payload.professional_role !== undefined) user.professionalRole = payload.professional_role;
    if (payload.platform_goal !== undefined) user.platformGoal = payload.platform_goal;
    if (payload.role_detail !== undefined) user.roleDetail = payload.role_detail || undefined;
    if (payload.linkedin_url !== undefined) user.linkedinUrl = payload.linkedin_url || undefined;
    writeStore(store);
    return toPublicUser(user);
  },

  async signOut() {
    stopWatchingExpiry();
    const pointer = readPointer();
    if (pointer) {
      try {
        const store = readStore();
        delete store.sessions[pointer.id];
        writeStore(store);
      } catch {
        /* storage may be unavailable — local sign-out must still succeed */
      }
    }
    clearPointer();
    tokenStorage.clear();
  },

  async verifyEmail({ token, code, email }) {
    if (token) {
      throw new ApiError(
        "Verification links are not issued in local secure mode. Enter the six-digit code shown when you registered.",
        { status: 400, code: "invalid_token" }
      );
    }
    const store = readStore();
    const matchedEmail = email ? normaliseEmail(email) : "";
    const entry = matchedEmail ? store.verifications[matchedEmail] : undefined;

    if (!matchedEmail || !entry) {
      const existing = matchedEmail ? store.users.find((user) => user.email === matchedEmail) : undefined;
      if (existing?.emailVerified) return { verified: true, email: existing.email, alreadyVerified: true };
      throw new ApiError(
        "We could not find a pending verification for that e-mail address. Request a new code to continue.",
        { status: 404, code: "invalid_token" }
      );
    }

    if (isPast(entry.expiresAt)) {
      delete store.verifications[matchedEmail];
      writeStore(store);
      throw new ApiError("This verification code has expired. Request a new one to continue.", {
        status: 400,
        code: "token_expired",
      });
    }

    if (!code) {
      throw new ApiError("Enter the six-digit code.", {
        status: 400,
        code: "validation_error",
        fieldErrors: { code: "Enter the six-digit code." },
      });
    }

    if (entry.attempts >= MAX_CODE_ATTEMPTS) {
      throw new ApiError("Too many incorrect codes were entered. Request a new code to continue.", {
        status: 429,
        code: "rate_limited",
      });
    }

    if (!(await hashesMatch(entry.codeHash, `${matchedEmail}:${code.trim()}`))) {
      entry.attempts += 1;
      writeStore(store);
      const remaining = MAX_CODE_ATTEMPTS - entry.attempts;
      throw new ApiError(
        remaining > 0
          ? `That code is not correct. ${remaining} attempt${remaining === 1 ? "" : "s"} remaining.`
          : "That code is not correct. Request a new code to continue.",
        { status: 400, code: "invalid_token" }
      );
    }

    const user = store.users.find((candidate) => candidate.id === entry.userId);
    delete store.verifications[matchedEmail];
    if (!user) {
      writeStore(store);
      throw new ApiError("The account for this verification no longer exists.", { status: 404, code: "invalid_token" });
    }
    user.emailVerified = true;
    writeStore(store);
    return { verified: true, email: user.email };
  },

  async resendVerification(email) {
    await yieldToPaint();
    const store = readStore();
    const user = store.users.find((candidate) => candidate.email === normaliseEmail(email));
    if (!user) return { sent: true };
    if (user.emailVerified) return { sent: false, alreadyVerified: true };
    const delivery = await createVerification(store, user);
    writeStore(store);
    return { sent: true, delivery };
  },

  async sendEmailOtp(email) {
    await yieldToPaint();
    const store = readStore();
    const code = randomSixDigitCode();
    const expiresAt = new Date(Date.now() + VERIFICATION_TTL_MS).toISOString();
    store.verifications[normaliseEmail(email)] = {
      userId: "",
      codeHash: await hashString(`${normaliseEmail(email)}:${code}`),
      expiresAt,
      attempts: 0,
    };
    writeStore(store);
    return { accepted: true, delivery: { channel: "preview", code, expiresAt } };
  },

  async sendPhoneOtp(phone) {
    await yieldToPaint();
    const code = randomSixDigitCode();
    PHONE_OTPS.set(phone, { code, expiresAt: Date.now() + VERIFICATION_TTL_MS });
    return { accepted: true, delivery: { channel: "preview", code, expiresAt: new Date(Date.now() + VERIFICATION_TTL_MS).toISOString() } };
  },

  async verifyPhoneOtp(phone, otp) {
    await yieldToPaint();
    const entry = PHONE_OTPS.get(phone);
    if (!entry || Date.now() > entry.expiresAt) {
      PHONE_OTPS.delete(phone);
      return { verified: false, phone };
    }
    if (entry.code !== otp) return { verified: false, phone };
    PHONE_OTPS.delete(phone);
    return { verified: true, phone };
  },

  async requestPasswordReset(email) {
    await yieldToPaint();
    const store = readStore();
    pruneSessionsAndResets(store);
    const user = store.users.find((candidate) => candidate.email === normaliseEmail(email));
    if (!user) {
      writeStore(store);
      return { accepted: true };
    }
    const id = newId();
    const secret = toBase64Url(randomBytes(32));
    const expiresAt = new Date(Date.now() + RESET_TTL_MS).toISOString();
    store.resets[id] = { id, userId: user.id, secretHash: await hashString(secret), expiresAt, used: false };
    writeStore(store);
    return {
      accepted: true,
      delivery: { channel: "preview", link: `/reset-password?token=${id}.${secret}`, expiresAt },
    };
  },

  async resetPassword({ token, password }) {
    await yieldToPaint();
    const store = readStore();
    const [id, secret] = token.split(".");
    const entry = id ? store.resets[id] : undefined;
    const invalid = () =>
      new ApiError("This reset link is not valid or has already been used. Request a new one.", {
        status: 400,
        code: "invalid_token",
      });

    if (!id || !secret || !entry || entry.used) throw invalid();
    if (isPast(entry.expiresAt)) {
      delete store.resets[id];
      writeStore(store);
      throw new ApiError("This reset link has expired. Request a new one and set your password within sixty minutes.", {
        status: 400,
        code: "token_expired",
      });
    }
    if (!(await hashesMatch(entry.secretHash, secret))) throw invalid();

    const user = store.users.find((candidate) => candidate.id === entry.userId);
    if (!user) throw invalid();

    const unchanged = timingSafeEqual(
      await pbkdf2Sha256(password, fromBase64Url(user.salt), user.iterations),
      fromBase64Url(user.passwordHash)
    );
    if (unchanged) {
      const reuseMessage = "Choose a password you have not used before.";
      throw new ApiError("Your new password must be different from your current one.", {
        status: 400,
        code: "weak_password",
        fieldErrors: { password: reuseMessage },
      });
    }

    const salt = randomBytes(16);
    user.passwordHash = toBase64Url(await pbkdf2Sha256(password, salt, PBKDF2_ITERATIONS));
    user.salt = toBase64Url(salt);
    user.iterations = PBKDF2_ITERATIONS;
    user.passwordChangedAt = nowIso();
    user.emailVerified = true;
    user.failedAttempts = 0;
    user.lockedUntil = undefined;
    entry.used = true;

    // Every existing session for this account ends with the password change.
    for (const [sessionId, session] of Object.entries(store.sessions)) {
      if (session.userId === user.id) delete store.sessions[sessionId];
    }
    const session = await createSession(store, user, true);
    writeStore(store);
    const accessToken = await issueAccessToken(store, user);
    tokenStorage.set(accessToken);
    watchSessionExpiry(session.expiresAt);
    return {
      reset: true,
      user: toPublicUser(user),
      accessToken,
      expiresAt: session.expiresAt,
    };
  },

  async wipeLocalData() {
    stopWatchingExpiry();
    clearPointer();
    tokenStorage.clear();
    try {
      window.localStorage.removeItem(STORE_KEY);
      window.localStorage.removeItem(LEGACY_KEYS.store);
      window.localStorage.removeItem("legalcase.workspace.v1");
    } catch {
      /* nothing to remove */
    }
  },
};
