const KEY = "udhaar-settings";
const LEGACY_KEY = "bolti-bahi-settings";

export const defaults = { language: "hi", rate: 0.95, stt: "browser" };

export function loadSettings() {
  try {
    const saved = localStorage.getItem(KEY) ?? localStorage.getItem(LEGACY_KEY) ?? "{}";
    return { ...defaults, ...JSON.parse(saved) };
  } catch {
    return { ...defaults };
  }
}

export function saveSettings(next) {
  localStorage.setItem(KEY, JSON.stringify(next));
  return next;
}
