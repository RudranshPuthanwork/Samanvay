/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./case-study/index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    borderRadius: {
      none: "0px",
      DEFAULT: "0px",
    },
    boxShadow: {
      none: "none",
      DEFAULT: "none",
    },
    colors: {
      transparent: "transparent",
      current: "currentColor",
      ground: "var(--color-ground)",
      surface: "var(--color-surface)",
      "surface-raised": "var(--color-surface-raised)",
      rule: "var(--color-rule)",
      "rule-strong": "var(--color-rule-strong)",
      ink: "var(--color-ink)",
      "ink-2": "var(--color-ink-2)",
      "ink-3": "var(--color-ink-3)",
      attention: "var(--color-attention)",
      accent: "var(--color-accent)",
      action: "var(--color-action)",
      "action-ink": "var(--color-action-ink)",
      fact: "var(--color-fact)",
      policy: "var(--color-policy)",
      safety: "var(--color-safety)",
    },
    fontFamily: {
      sans: ['"IBM Plex Sans"', "sans-serif"],
      mono: ['"IBM Plex Mono"', "monospace"],
      devanagari: ['"IBM Plex Sans Devanagari"', "sans-serif"],
    },
    fontSize: {
      xs: ["13px", "1.4"],
      sm: ["15px", "1.45"],
      base: ["17px", "1.4"],
      xl: ["22px", "1.25"],
      "2xl": ["32px", "1.15"],
      "3xl": ["46px", "1.06"],
    },
    extend: {},
  },
  plugins: [],
};
