/** Colors are CSS variables so light/dark themes swap without touching components. */
const v = (name) => `rgb(var(--${name}) / <alpha-value>)`;
export default {
  darkMode: ["class", '[data-theme="dark"]'],
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: v("ink"), paper: v("paper"), surface: v("surface"), line: v("line"),
        text: v("text"), muted: v("muted"), accent: v("accent"), "accent-fg": v("accent-fg"),
        signal: v("signal"), danger: v("danger"), ok: v("ok"), nav: v("nav"), "nav-text": v("nav-text"),
      },
      fontFamily: { sans: ['"IBM Plex Sans"', "ui-sans-serif", "system-ui", "-apple-system", "Segoe UI", "sans-serif"] },
      borderRadius: { DEFAULT: "6px", lg: "10px" },
    },
  },
  plugins: [],
};
