// Optional alert sound for a supervisor's offer or a new request on the open list (ADR-0014). Off by default; turning it on is a tap, which also unlocks audio playback.
// The task card is always the way an assignment is discovered; the sound only draws attention to it.
const KEY = "sallimha.sound";
let context: AudioContext | null = null;

function stored(): boolean {
  try {
    return window.localStorage.getItem(KEY) === "1";
  } catch {
    return false;
  }
}

// The choice lives here; storage only keeps it across reloads, so blocked storage never silences a sound the
// toggle shows as on (B08-04).
let enabled = stored();

export function soundEnabled(): boolean {
  return enabled;
}

/** Browsers start audio only from a tap: after a reload the context is created or resumed on the next tap, so a
 *  sound left on keeps working (B08-04). */
function unlock() {
  if (!enabled) return;
  try {
    context ??= new AudioContext();
    if (context.state !== "running") void context.resume();
  } catch {
    // no audio on this device
  }
}
window.addEventListener("pointerdown", unlock, { passive: true });
window.addEventListener("keydown", unlock);

export function setSound(on: boolean) {
  enabled = on;
  try {
    window.localStorage.setItem(KEY, on ? "1" : "0");
  } catch {
    // storage unavailable: the choice lasts until the page closes
  }
  unlock();
}

export function chime() {
  if (!enabled) return;
  try {
    context ??= new AudioContext();
    if (context.state !== "running") void context.resume(); // may wait for the next tap (see unlock)
    const now = context.currentTime;
    for (const [i, freq] of [880, 1175].entries()) {
      const osc = context.createOscillator();
      const gain = context.createGain();
      osc.frequency.value = freq;
      gain.gain.setValueAtTime(0.0001, now + i * 0.18);
      gain.gain.exponentialRampToValueAtTime(0.25, now + i * 0.18 + 0.02);
      gain.gain.exponentialRampToValueAtTime(0.0001, now + i * 0.18 + 0.16);
      osc.connect(gain).connect(context.destination);
      osc.start(now + i * 0.18);
      osc.stop(now + i * 0.18 + 0.17);
    }
    navigator.vibrate?.([120, 60, 120]);
  } catch {
    // no audio on this device: the card is still shown
  }
}
