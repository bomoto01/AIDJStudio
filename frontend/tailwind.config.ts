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
          bg: "#1D2329",
          panel: "#262E36",
          elevated: "#303A44",
          border: "#3D4956",
          cyan: "#FF8C1A",
          violet: "#EA580C",
          amber: "#FBBF24",
          emerald: "#4ADE80",
          rose: "#F43F5E",
        },
      },
    },
  },
  plugins: [],
};
export default config;
