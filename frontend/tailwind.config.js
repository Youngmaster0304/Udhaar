/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#14231d",
        leaf: "#0f5c43",
        mint: "#e7f2ec",
        cream: "#f7f3e8",
        amber: "#f2a516",
        danger: "#b3261e",
      },
      fontFamily: {
        sans: ["Inter", "Noto Sans Devanagari", "Segoe UI", "system-ui", "sans-serif"],
      },
    },
  },
  plugins: [],
};
