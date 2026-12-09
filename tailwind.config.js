/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'sans-serif'],
      },
      colors: {
        navy: {
          950: '#0a1628',
          900: '#0f2038',
          800: '#162d4d',
          700: '#1e3a63',
        },
      },
    },
  },
  plugins: [],
};
