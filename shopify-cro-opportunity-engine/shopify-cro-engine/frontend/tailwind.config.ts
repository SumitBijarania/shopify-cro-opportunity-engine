import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        paper: "#F5F6F3",
        ink: {
          DEFAULT: "#12182B",
          muted: "#4B5468",
          faint: "#8A93A6",
        },
        line: "#DBDEE3",
        card: "#FFFFFF",
        brass: {
          DEFAULT: "#B8862F",
          light: "#E9C77E",
          dark: "#8A6420",
        },
        pass: {
          DEFAULT: "#3F7A56",
          bg: "#E7F0EA",
        },
        risk: {
          DEFAULT: "#B44B3E",
          bg: "#F6E9E7",
        },
        category: {
          homepage: "#5B6EE1",
          catalog: "#3F7A56",
          collections: "#B8862F",
          pdp: "#B44B3E",
          cart: "#7B4FA6",
          merchandising: "#2E8B9E",
        },
      },
      fontFamily: {
        display: ["var(--font-display)", "sans-serif"],
        body: ["var(--font-body)", "sans-serif"],
        mono: ["var(--font-mono)", "monospace"],
      },
      boxShadow: {
        card: "0 1px 2px rgba(18,24,43,0.04), 0 1px 12px rgba(18,24,43,0.05)",
      },
      backgroundImage: {
        "grain": "radial-gradient(circle at 1px 1px, rgba(18,24,43,0.035) 1px, transparent 0)",
      },
      backgroundSize: {
        grain: "16px 16px",
      },
    },
  },
  plugins: [],
};

export default config;
