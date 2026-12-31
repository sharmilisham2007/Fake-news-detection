import type { Config } from "tailwindcss";

const config: Config = {
  darkMode: "class",
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        navy: "#14213D",
        canvas: {
          light: "#F5F7FA",
          dark: "#0D1321",
        },
        card: {
          light: "#FFFFFF",
          dark: "#162033",
        },
        verdict: {
          credible: "#2EAD67",
          "credible-bg": "#E6F7EE",
          misleading: "#F4B942",
          "misleading-bg": "#FEF6E2",
          false: "#C62835",
          "false-accent": "#E63946",
          "false-bg": "#FDECEC",
          unverified: "#64748B",
          "unverified-bg": "#F1F5F9",
        },
      },
      fontFamily: {
        sans: ["var(--font-inter)", "var(--font-noto-tamil)", "system-ui", "sans-serif"],
        tamil: ["var(--font-noto-tamil)", "var(--font-inter)", "sans-serif"],
        mono: ["var(--font-jetbrains-mono)", "ui-monospace", "monospace"],
      },
      borderRadius: {
        DEFAULT: "10px",
      },
    },
  },
  plugins: [],
};

export default config;
