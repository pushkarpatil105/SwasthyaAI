/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      fontFamily: { sans: ['"DM Sans Variable"', "system-ui", "sans-serif"] },
      colors: {
        slate: { 50: "#f5f8fd", 200: "#dfe7f2", 500: "#59708c", 600: "#465b76", 900: "#102344" },
        teal: {
          50: "#eff6ff", 100: "#dceafe", 200: "#c2dafe", 300: "#94c1ff",
          400: "#609afe", 500: "#3878ee", 600: "#2468ef", 700: "#175ee5",
          800: "#154cc3", 900: "#163e87", 950: "#142b58",
        },
      },
    },
  },
  plugins: [],
};
