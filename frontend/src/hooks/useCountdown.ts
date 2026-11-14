import { useEffect, useState } from "react";

/** Simple decrementing cooldown used for "resend e-mail" actions. */
export function useCountdown(startAt = 0) {
  const [seconds, setSeconds] = useState(startAt);

  useEffect(() => {
    if (seconds <= 0) return;
    const id = window.setInterval(() => setSeconds((s) => (s <= 1 ? 0 : s - 1)), 1000);
    return () => window.clearInterval(id);
  }, [seconds]);

  return {
    seconds,
    active: seconds > 0,
    start: (value?: number) => setSeconds(value ?? startAt),
    reset: () => setSeconds(0),
  };
}
