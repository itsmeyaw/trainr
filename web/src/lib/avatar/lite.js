// Settings for a slow computer, opted into once per browser with a query parameter on any page (remembered; =0 undoes):
// ?lite=1   the figure drawn at 30 frames a second, at 1 canvas pixel per CSS pixel, its frames kept decoded;
// ?figure=0 no moving figure at all: the still portrait instead (voice only). Both off by default.
function flag(param, key, dflt) {
  if (typeof window === 'undefined') return dflt;
  const q = new URLSearchParams(window.location.search).get(param);
  if (q !== null) q === String(Number(dflt)) ? localStorage.removeItem(key) : localStorage.setItem(key, q);
  const v = localStorage.getItem(key);
  return v === null ? dflt : v === '1';
}

export const lite = () => flag('lite', 'avatarLite', false);
// NEXT_PUBLIC_PATIENT_FIGURE=off at build time: the still portrait for everyone on that build
export const figureOn = () => process.env.NEXT_PUBLIC_PATIENT_FIGURE !== 'off' && flag('figure', 'avatarFigure', true);
