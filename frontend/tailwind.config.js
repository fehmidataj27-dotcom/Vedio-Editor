/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        studio: {
          bg: "#0f1015",
          panel: "#161822",
          surface: "#1f2232",
          card: "#262a3e",
          border: "#2e334a",
          accent: "#6366f1",
          accentHover: "#4f46e5",
          highlight: "#06b6d4"
        }
      }
    },
  },
  plugins: [],
}
