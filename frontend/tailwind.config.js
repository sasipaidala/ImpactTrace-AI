const colors = [
  "bg", "surface", "raised", "text", "muted", "subtle", "border", "focus",
  "brand", "action", "action-text", "hover", "selected", "success", "warning", "danger", "info",
]

export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: Object.fromEntries(colors.map(name => [name, "var(--" + name + ")"])),
      boxShadow: { panel: "var(--panel-shadow)" },
      transitionDuration: { fast: "var(--duration-fast)", normal: "var(--duration-normal)" },
      transitionTimingFunction: { standard: "var(--ease-standard)" },
    },
  },
}
