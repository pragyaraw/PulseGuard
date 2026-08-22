/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#0B0A08",
        "ink-raised": "#15130F",
        "ink-line": "rgba(242,233,220,0.08)",
        cream: "#F2E9DC",
        "cream-dim": "#9B9384",
        amber: "#E3A857",
        ember: "#C2542E",
        moss: "#7A9471",
      },
      fontFamily: {
        display: ["'Space Grotesk'", "sans-serif"],
        body: ["'IBM Plex Sans'", "sans-serif"],
        mono: ["'IBM Plex Mono'", "monospace"],
      },
      keyframes: {
        pulseTravel: {
          "0%": { strokeDashoffset: "1000" },
          "100%": { strokeDashoffset: "0" },
        },
      },
      animation: {
        pulseTravel: "pulseTravel 3.5s linear infinite",
      },
    },
  },
  plugins: [],
}
