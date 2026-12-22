import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        studio: {
          bg: "#0B0718",
          panel: "#140D28",
          elevated: "#1E143B",
          border: "#34235C",
          cyan: "#EC4899",
          violet: "#A855F7",
          amber: "#F472B6",
          emerald: "#34D399",
          rose: "#FB7185",
        },
      },
    },
  },
  plugins: [],
};
export default config;
