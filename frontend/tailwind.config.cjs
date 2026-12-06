// Graphite ramp (neutral), three text roles, one kraft accent. Nothing here is tinted toward blue.
module.exports = { content: ["./index.html", "./src/**/*.{ts,tsx}"], theme: { extend: {
  colors: { bg: "#111112", surface: "#18181a", raised: "#202023", line: "rgba(236,236,238,0.08)", t1: "#ececee", t2: "#a2a2a9", t3: "#70707a",
            accent: "#d29a62", good: "#78b890", bad: "#d8837a" },
  fontFamily: { sans: ["IBM Plex Sans", "system-ui", "sans-serif"], mono: ["IBM Plex Mono", "ui-monospace", "monospace"] },
  transitionDuration: { DEFAULT: "150ms" }, transitionTimingFunction: { DEFAULT: "cubic-bezier(0.2, 0, 0, 1)" } } }, plugins: [] };
