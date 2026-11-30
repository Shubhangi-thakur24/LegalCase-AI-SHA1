export interface HearingUrgency {
  tier: "today" | "tomorrow" | "urgent" | "upcoming" | "past";
  label: string;
}

export function getHearingUrgency(hearingDate: string | Date): HearingUrgency {
  const target = new Date(hearingDate);
  const now = new Date();
  
  // Set to midnight for clean day comparison
  const targetDateOnly = new Date(target.getFullYear(), target.getMonth(), target.getDate());
  const nowDateOnly = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  const diffDays = Math.round((targetDateOnly.getTime() - nowDateOnly.getTime()) / (1000 * 60 * 60 * 24));

  if (diffDays < 0) {
    return { tier: "past", label: "Concluded" };
  }
  if (diffDays === 0) {
    return { tier: "today", label: "Today" };
  }
  if (diffDays === 1) {
    return { tier: "tomorrow", label: "Tomorrow" };
  }
  if (diffDays <= 7) {
    return { tier: "urgent", label: `In ${diffDays} days` };
  }
  return { tier: "upcoming", label: `In ${diffDays} days` };
}

export interface IcsCalendarOptions {
  caseId: string;
  caseTitle: string;
  caseNumber?: string;
  courtName?: string;
  hearingDate: string;
}

export function exportToIcsCalendar(options: IcsCalendarOptions): void {
  const date = new Date(options.hearingDate);
  if (isNaN(date.getTime())) return;

  const pad = (n: number) => (n < 10 ? `0${n}` : `${n}`);
  const formatIcsDate = (d: Date) =>
    `${d.getUTCFullYear()}${pad(d.getUTCMonth() + 1)}${pad(d.getUTCDate())}T${pad(d.getUTCHours())}${pad(d.getUTCMinutes())}00Z`;

  const endDate = new Date(date.getTime() + 60 * 60 * 1000);
  const title = `Court Hearing: ${options.caseNumber ? `[${options.caseNumber}] ` : ""}${options.caseTitle}`;
  const description = `LegalCase AI Court Hearing\\nCase: ${options.caseTitle}\\nCourt: ${options.courtName || "Jurisdictional Court"}`;
  const location = options.courtName || "Court";

  const icsContent = [
    "BEGIN:VCALENDAR",
    "VERSION:2.0",
    "PRODID:-//LegalCase AI//Hearing Calendar//EN",
    "BEGIN:VEVENT",
    `UID:${options.caseId}-${date.getTime()}@legalcase.ai`,
    `DTSTAMP:${formatIcsDate(new Date())}`,
    `DTSTART:${formatIcsDate(date)}`,
    `DTEND:${formatIcsDate(endDate)}`,
    `SUMMARY:${title}`,
    `DESCRIPTION:${description}`,
    `LOCATION:${location}`,
    "STATUS:CONFIRMED",
    "END:VEVENT",
    "END:VCALENDAR",
  ].join("\r\n");

  const blob = new Blob([icsContent], { type: "text/calendar;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.setAttribute("download", `Hearing-${options.caseNumber || options.caseId}.ics`);
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(url);
}
