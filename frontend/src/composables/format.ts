import type { DokanEvent } from "../api";

const TZ = "Asia/Dhaka";

export const time = (iso: string) =>
  new Date(iso).toLocaleTimeString("en-GB", { timeZone: TZ, hour: "2-digit", minute: "2-digit", second: "2-digit" });

export const shortTime = (iso: string) =>
  new Date(iso).toLocaleTimeString("en-GB", { timeZone: TZ, hour: "2-digit", minute: "2-digit" });

export function dayLabel(iso: string): string {
  const d = new Date(iso);
  const fmt = (x: Date) => x.toLocaleDateString("en-CA", { timeZone: TZ });
  const today = new Date();
  const yesterday = new Date(Date.now() - 86_400_000);
  if (fmt(d) === fmt(today)) return "Today";
  if (fmt(d) === fmt(yesterday)) return "Yesterday";
  return d.toLocaleDateString("en-GB", { timeZone: TZ, day: "numeric", month: "short" });
}

/** The badge shown for an event: theft/normal until someone reviews it. */
export function badgeOf(e: DokanEvent): { key: string; label: string } {
  if (e.status === "confirmed") return { key: "confirmed", label: "Confirmed" };
  if (e.status === "false_alarm") return { key: "false_alarm", label: "False alarm" };
  if (e.status === "checking") return { key: "checking", label: "Checking" };
  return e.type === "theft" ? { key: "theft", label: "Theft" } : { key: "normal", label: "Normal" };
}

export const confidenceText = (e: DokanEvent) => `${e.level} (${e.confidence.toFixed(2)})`;
