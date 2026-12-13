/**
 * Shared page chrome: the light/dark switch and the current-page marker.
 *
 * Loaded on every page. The theme is applied before paint by a tiny inline head script, so this
 * module only synchronises the button's label and aria state with the attribute already on <html>.
 */

const STORAGE_KEY = 'atlas-theme';
const root = document.documentElement;

function currentTheme(): 'dark' | 'light' {
  return root.dataset.theme === 'light' ? 'light' : 'dark';
}

function label(button: HTMLButtonElement, theme: 'dark' | 'light'): void {
  const next = theme === 'dark' ? 'light' : 'dark';
  button.textContent = next === 'light' ? 'Light' : 'Dark';
  button.setAttribute('aria-label', `Switch to ${next} theme`);
  button.setAttribute('title', `Switch to ${next} theme`);
}

const toggle = document.querySelector<HTMLButtonElement>('#theme-toggle');
if (toggle) {
  label(toggle, currentTheme());
  toggle.addEventListener('click', () => {
    const next = currentTheme() === 'dark' ? 'light' : 'dark';
    root.dataset.theme = next;
    try {
      localStorage.setItem(STORAGE_KEY, next);
    } catch {
      // Private mode or a blocked storage partition: the theme still changes for this page.
    }
    label(toggle, next);
    toggle.dispatchEvent(new CustomEvent('themechange', { bubbles: true, detail: next }));
  });
}

// The URL is the state, including which instrument is open. Mark it without duplicating a list of
// paths in every page.
const here = location.pathname.replace(/\/index\.html$/, '/');
for (const link of document.querySelectorAll<HTMLAnchorElement>('.site-nav a')) {
  const target = new URL(link.href, location.href).pathname.replace(/\/index\.html$/, '/');
  if (target === here) link.setAttribute('aria-current', 'page');
}
