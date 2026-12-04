/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: { 950: "#0a0e14", 900: "#0f141c", 800: "#151b25", 700: "#1d2531", 600: "#2a3444", 500: "#3a4658" },
        brand: { 400: "#5eead4", 500: "#2dd4bf", 600: "#14b8a6" },
      },
      fontFamily: {
        sans: ["Inter", "ui-sans-serif", "system-ui", "Segoe UI", "sans-serif"],
        mono: ["JetBrains Mono", "ui-monospace", "Consolas", "monospace"],
      },
    },
  },
  plugins: [],
};
