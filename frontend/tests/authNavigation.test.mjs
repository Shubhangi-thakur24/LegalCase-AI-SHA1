import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";

const read = (path) => readFile(new URL(path, import.meta.url), "utf8");

test("landing sign-in and explore links target active guest routes", async () => {
  const [nav, routes, intro, auth] = await Promise.all([
    read("../src/components/Navbar.tsx"),
    read("../src/AppRoutes.tsx"),
    read("../src/pages/LandingPage.tsx"),
    read("../src/hooks/useAuth.tsx"),
  ]);
  assert.match(nav, /to="\/login"[\s\S]*?Sign In/);
  assert.match(nav, /to="\/register"[\s\S]*?Explore Platform/);
  assert.match(routes, /path="\/login"[\s\S]*?<RequireGuest>/);
  assert.match(routes, /path="\/register"[\s\S]*?<RequireGuest>/);
  assert.match(intro, /<Navbar entranceReady=\{intro\.entranceReady\} \/>/);
  assert.doesNotMatch(intro, /inert=\{intro\.blocked/);
  assert.match(auth, /SESSION_RESTORE_TIMEOUT_MS = 5_000/);
  assert.match(auth, /Promise\.race\(\[[\s\S]*?authService\.getSession\(controller\.signal\)/);
  assert.match(auth, /endpoints\.firebaseConfig/);
});

test("firebase config supports JSON, individual VITE_FIREBASE_* vars, and trimmed apiClient base URL", async () => {
  const [firebaseSrc, apiClientSrc, apiUrlSrc, loginFormSrc, registerFormSrc] = await Promise.all([
    read("../src/services/firebase.ts"),
    read("../src/services/apiClient.ts"),
    read("../src/utils/apiUrl.ts"),
    read("../src/components/auth/forms/LoginForm.tsx"),
    read("../src/components/auth/forms/RegisterForm.tsx"),
  ]);
  assert.match(firebaseSrc, /VITE_FIREBASE_CONFIG/);
  assert.match(firebaseSrc, /VITE_FIREBASE_API_KEY/);
  assert.match(firebaseSrc, /setRuntimeFirebaseConfig/);
  assert.match(apiClientSrc, /API_V1_BASE/);
  assert.match(apiUrlSrc, /\.trim\(\)/);
  assert.doesNotMatch(loginFormSrc, /\{firebaseAvailable\s*&&/);
  assert.doesNotMatch(registerFormSrc, /\{firebaseAvailable\s*&&/);
});
