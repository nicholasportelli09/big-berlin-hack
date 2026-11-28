// Inline stroke icons (no icon font, no network). 24 px grid, currentColor.
const svg = (d, extra = '') =>
  `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" ${extra}>${d}</svg>`;

export const icon = {
  mic: svg('<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0"/><path d="M12 18v3"/>'),
  layers: svg('<path d="M12 3l9 5-9 5-9-5 9-5z"/><path d="M3 13l9 5 9-5"/>'),
  camera: svg('<path d="M4 8h3l2-3h6l2 3h3v11H4z"/><circle cx="12" cy="13" r="3.5"/>'),
  locate: svg('<circle cx="12" cy="12" r="3"/><path d="M12 2v4M12 18v4M2 12h4M18 12h4"/>'),
  plus: svg('<path d="M12 5v14M5 12h14"/>'),
  minus: svg('<path d="M5 12h14"/>'),
  back: svg('<path d="M15 5l-7 7 7 7"/>'),
  warn: svg('<path d="M12 3l10 18H2L12 3z"/><path d="M12 10v5M12 18v.5"/>'),
  mountain: svg('<path d="M2 20l7-12 4 6 2-3 7 9H2z"/>'),
  route: svg('<circle cx="5" cy="18" r="2"/><circle cx="19" cy="6" r="2"/><path d="M7 18h7a3 3 0 0 0 0-6h-4a3 3 0 0 1 0-6h7"/>'),
  slope: svg('<path d="M3 20h18L3 6v14z"/><path d="M9 20a6 6 0 0 0-1.5-4"/>'),
  contour: svg('<path d="M3 12c2-6 16-6 18 0-2 6-16 6-18 0z"/><path d="M8 12c1-2.5 7-2.5 8 0-1 2.5-7 2.5-8 0z"/>'),
  snow: svg('<path d="M12 2v20M3.5 7l17 10M20.5 7l-17 10"/>'),
  speaker: svg('<path d="M11 5L6 9H2v6h4l5 4V5z"/><path d="M15.5 8.5a5 5 0 0 1 0 7"/>'),
  sms: svg('<path d="M4 5h16v11H9l-5 4V5z"/>'),
  check: svg('<path d="M5 12l5 5 9-10"/>'),
  phone: svg('<path d="M6 3h4l2 5-2.5 1.5a11 11 0 0 0 5 5L16 12l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 4 5a2 2 0 0 1 2-2z"/>'),
  close: svg('<path d="M6 6l12 12M18 6L6 18"/>'),
  pov: svg('<circle cx="12" cy="7.5" r="3.2"/><path d="M5.5 20a6.5 6.5 0 0 1 13 0"/>'),
  // a phone with turn arrows: the view follows the phone
  look: svg('<rect x="8.5" y="4.5" width="7" height="15" rx="1.8"/><path d="M11 16.5h2"/><path d="M5.5 8.5a8 8 0 0 0 0 7"/><path d="M18.5 8.5a8 8 0 0 1 0 7"/><path d="M4 9.6l1.5-1.4 1.5 1.6"/><path d="M20 14.4l-1.5 1.4-1.5-1.6"/>'),
  // navigation: a route arrow in a diamond sign
  nav: svg('<path d="M12 2.8l9.2 9.2-9.2 9.2L2.8 12z"/><path d="M9.5 14.5v-2.2a1.6 1.6 0 0 1 1.6-1.6h3.7"/><path d="M13 8.9l1.9 1.8-1.9 1.8"/>'),
  eye: svg('<path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>'),
};

// Compass rose: a quiet ring of twelve short ticks and a small north mark (accent) on the rim, clear of the letters
// in the middle. The HUD rotates it against the camera bearing.
export const compassRose = `<svg viewBox="-30 -30 60 60" aria-hidden="true">
  <g stroke="rgba(10,10,11,0.28)" stroke-width="1">
    ${Array.from({ length: 11 }, (_, i) => `<path d="M0 -27.5v${(i + 1) % 3 === 0 ? 4 : 2.2}" transform="rotate(${(i + 1) * 30})"/>`).join('')}
  </g>
  <path d="M0 -29l3.3 6h-6.6z" fill="#ff5a1f"/>
  </svg>`;
