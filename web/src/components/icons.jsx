// Ícones SVG inline (sem dependência externa). stroke = currentColor.
const base = { fill: "none", stroke: "currentColor", strokeWidth: 1.8, strokeLinecap: "round", strokeLinejoin: "round" };

export const Icon = {
  home: (p) => (
    <svg viewBox="0 0 24 24" width="18" height="18" {...base} {...p}>
      <path d="M3 10.5 12 3l9 7.5" /><path d="M5 9.5V20h14V9.5" /><path d="M9.5 20v-6h5v6" />
    </svg>
  ),
  list: (p) => (
    <svg viewBox="0 0 24 24" width="18" height="18" {...base} {...p}>
      <path d="M8 6h13M8 12h13M8 18h13" /><circle cx="3.5" cy="6" r="1" /><circle cx="3.5" cy="12" r="1" /><circle cx="3.5" cy="18" r="1" />
    </svg>
  ),
  scroll: (p) => (
    <svg viewBox="0 0 24 24" width="18" height="18" {...base} {...p}>
      <path d="M6 4h11a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2V4Z" /><path d="M6 4a2 2 0 0 0-2 2v2h2" /><path d="M9 9h7M9 13h7M9 17h4" />
    </svg>
  ),
  alert: (p) => (
    <svg viewBox="0 0 24 24" width="18" height="18" {...base} {...p}>
      <path d="M10.3 4 2.6 17.5A2 2 0 0 0 4.3 20.5h15.4a2 2 0 0 0 1.7-3L13.7 4a2 2 0 0 0-3.4 0Z" /><path d="M12 9v4" /><circle cx="12" cy="16.5" r="0.6" fill="currentColor" />
    </svg>
  ),
  bell: (p) => (
    <svg viewBox="0 0 24 24" width="20" height="20" {...base} {...p}>
      <path d="M6 9a6 6 0 0 1 12 0c0 5 2 6 2 6H4s2-1 2-6Z" /><path d="M10 19a2 2 0 0 0 4 0" />
    </svg>
  ),
  search: (p) => (
    <svg viewBox="0 0 24 24" width="16" height="16" {...base} {...p}>
      <circle cx="11" cy="11" r="7" /><path d="m20 20-3.2-3.2" />
    </svg>
  ),
  plus: (p) => (
    <svg viewBox="0 0 24 24" width="16" height="16" {...base} {...p}>
      <path d="M12 5v14M5 12h14" />
    </svg>
  ),
  refresh: (p) => (
    <svg viewBox="0 0 24 24" width="16" height="16" {...base} {...p}>
      <path d="M21 12a9 9 0 1 1-2.6-6.4" /><path d="M21 3v5h-5" />
    </svg>
  ),
  chevronLeft: (p) => (
    <svg viewBox="0 0 24 24" width="16" height="16" {...base} {...p}>
      <path d="m15 6-6 6 6 6" />
    </svg>
  ),
  check: (p) => (
    <svg viewBox="0 0 24 24" width="16" height="16" {...base} {...p}>
      <path d="M20 6 9 17l-5-5" />
    </svg>
  ),
  scale: (p) => (
    <svg viewBox="0 0 24 24" width="18" height="18" {...base} {...p}>
      <path d="M12 3v18M7 21h10M5 7h14M5 7 3 13h4L5 7Zm14 0-2 6h4l-2-6Z" /><path d="M5 7l7-2 7 2" />
    </svg>
  ),
  doc: (p) => (
    <svg viewBox="0 0 24 24" width="16" height="16" {...base} {...p}>
      <path d="M6 3h8l4 4v14H6Z" /><path d="M14 3v4h4" /><path d="M9 13h6M9 17h6" />
    </svg>
  ),
  x: (p) => (
    <svg viewBox="0 0 24 24" width="18" height="18" {...base} {...p}>
      <path d="M6 6l12 12M18 6 6 18" />
    </svg>
  ),
};
