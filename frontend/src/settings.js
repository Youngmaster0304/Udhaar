const KEY = "bolti-bahi-settings";

export const defaults = { language: "hi", rate: 0.95, stt: "browser" };

export function loadSettings() {
  try {
    return { ...defaults, ...JSON.parse(localStorage.getItem(KEY) || "{}") };
  } catch {
    return { ...defaults };
  }
}

export function saveSettings(next) {
  localStorage.setItem(KEY, JSON.stringify(next));
  return next;
}
