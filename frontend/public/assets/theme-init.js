// Resolve before first paint, including while the application bundle is loading.
const preference = localStorage.getItem("impacttrace-theme")
document.documentElement.dataset.theme = preference === "light" || preference === "dark"
  ? preference : matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light"
