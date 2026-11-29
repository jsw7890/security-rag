/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: {
          950: "#0b1220",
          900: "#111827",
          800: "#1f2937",
        },
        accent: {
          DEFAULT: "#2563eb",
          soft: "#dbeafe",
        },
        warn: "#d97706",
        ok: "#059669",
        bad: "#dc2626",
      },
    },
  },
  plugins: [],
};