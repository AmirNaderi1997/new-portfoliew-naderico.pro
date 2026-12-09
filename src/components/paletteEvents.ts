/** Opens the command palette from anywhere: a window event, so no prop drilling. */
export const OPEN_PALETTE_EVENT = 'portfolew:open-palette';
export const openCommandPalette = () =>
  window.dispatchEvent(new CustomEvent(OPEN_PALETTE_EVENT));
