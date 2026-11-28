// Light mode for a slow computer: the figure drawn at 30 frames a second and at 1 canvas pixel per CSS pixel (a
// Retina screen otherwise draws 4x the pixels). Opt in once with ?lite=1 on any page, which is remembered in this
// browser; ?lite=0 turns it off. Off by default.
export function lite() {
  if (typeof window === 'undefined') return false;
  const q = new URLSearchParams(window.location.search).get('lite');
  if (q !== null) q === '0' ? localStorage.removeItem('avatarLite') : localStorage.setItem('avatarLite', '1');
  return localStorage.getItem('avatarLite') === '1';
}
