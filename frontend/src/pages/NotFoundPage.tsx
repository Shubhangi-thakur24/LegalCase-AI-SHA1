import { Link } from "react-router-dom";
import { StateScreen } from "@/components/auth/states/StateScreen";

export default function NotFoundPage() {
  return (
    <StateScreen
      eyebrow="Page not found"
      tone="neutral"
      title="There is nothing at this address."
      description="The page you asked for has moved or never existed. Nothing has been changed on your account."
      primary={{ label: "Back to home", to: "/" }}
      secondary={{ label: "Sign in", to: "/login" }}
      narrow
    >
      <p className="border-t border-line pt-6 text-[13.5px] text-muted">
        Looking for the platform overview?{" "}
        <Link to="/" className="link-brass">
          Read about LegalCase AI
        </Link>
        .
      </p>
    </StateScreen>
  );
}
