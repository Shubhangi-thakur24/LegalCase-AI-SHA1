import { useEffect } from "react";
import { useLocation } from "react-router-dom";
import { AuthProvider } from "@/hooks/useAuth";
import { ActiveMatterProvider } from "@/context/ActiveMatterContext";
import AppRoutes from "@/AppRoutes";

/**
 * Scroll restoration between routes. In-page anchors on the landing page are left
 * alone so section links keep their behaviour.
 */
function ScrollToTop() {
  const { pathname, hash } = useLocation();

  useEffect(() => {
    if (hash) return;
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    window.scrollTo({ top: 0, behavior: reduce ? "auto" : "auto" });
  }, [pathname, hash]);

  return null;
}

export default function App() {
  return (
    <AuthProvider>
      <ActiveMatterProvider>
        <ScrollToTop />
        <AppRoutes />
      </ActiveMatterProvider>
    </AuthProvider>
  );
}
