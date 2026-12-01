import { ref } from "vue";

const STORAGE_KEY = "dokaneye_alert_sound";

function loadMuted(): boolean {
  try {
    return localStorage.getItem(STORAGE_KEY) === "muted";
  } catch {
    return false;
  }
}

const muted = ref(loadMuted());

/** Short two-tone chime via Web Audio API (no external audio files needed). */
export function playAlertBeep(): void {
  if (muted.value || typeof window === "undefined") return;
  const Ctx = window.AudioContext || (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
  if (!Ctx) return;
  try {
    const ctx = new Ctx();
    const now = ctx.currentTime;
    [880, 1175].forEach((freq, i) => {
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = "sine";
      osc.frequency.value = freq;
      gain.gain.setValueAtTime(0.18, now + i * 0.16);
      gain.gain.exponentialRampToValueAtTime(0.001, now + i * 0.16 + 0.14);
      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start(now + i * 0.16);
      osc.stop(now + i * 0.16 + 0.15);
    });
    window.setTimeout(() => ctx.close().catch(() => {}), 500);
  } catch {
    // Browser autoplay policy may block audio until first user interaction.
  }
}

export function useAlertSound() {
  function toggleMute(): void {
    muted.value = !muted.value;
    try {
      localStorage.setItem(STORAGE_KEY, muted.value ? "muted" : "on");
    } catch {
      // Ignore storage errors in private browsing modes.
    }
    if (!muted.value) playAlertBeep();
  }
  return { muted, toggleMute, playAlertBeep };
}
