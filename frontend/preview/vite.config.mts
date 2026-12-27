import path from "node:path";
import react from "@vitejs/plugin-react";
import { defineConfig, type Plugin } from "vite";

const root = path.resolve(import.meta.dirname, ".."), shim = (f: string) => path.resolve(import.meta.dirname, "shim", f);
/** The preview uses the app's pages as they are, apart from these words and the redirect, which cannot leave the page here. */
const SWAPS: Record<string, [string, string][]> = {
  "app/login/page.tsx": [['[email, setEmail] = useState("")', '[email, setEmail] = useState("executive@demo.more360")'], ['[password, setPassword] = useState("")', '[password, setPassword] = useState("demo-more360")'], ["Choose a role to fill in its email. The demo password is in the README. All records are synthetic.", "Choose a role, then Sign in. The demo password is filled in. All records are synthetic."], ['window.location.assign("/")', 'go("/")']],
  "components/shell.tsx": [["Demonstration workspace.", "Preview 1.7 with demo data."], [" All people, projects and figures are synthetic.", " Everything is synthetic, and changes are not saved."], ['window.location.assign("/login")', 'go("/login")']],
  "lib/api.ts": [['window.location.assign("/login")', 'go("/login")'], ["window.location.pathname", "location.hash"], ['!== "/login" ', '!== "#view-login" ']],
};
const swap: Plugin = { name: "preview-swaps", enforce: "pre", transform(code, id) {
  const list = SWAPS[path.relative(root, id.split("?")[0])];
  if (!list) return;
  for (const [a, b] of list) { if (!code.includes(a)) throw new Error(`Preview text not found in ${id}: ${a}`); code = code.replace(a, b); }
  return code.replace(/^("use client";\n)?/, (m) => `${m}import { go } from "${shim("router.ts")}";\n`);
} };

export default defineConfig({
  root: import.meta.dirname, base: "./", plugins: [swap, react()],
  css: { postcss: root },
  resolve: { alias: [{ find: "next/link", replacement: shim("link.tsx") }, { find: "next/image", replacement: shim("image.tsx") }, { find: "next/navigation", replacement: shim("router.ts") }, { find: "geist/font-file", replacement: path.resolve(root, "node_modules/geist/dist/fonts/geist-sans/Geist-Variable.woff2") }, { find: "@", replacement: root }] },
  build: { outDir: process.env.PREVIEW_OUT ?? "dist", emptyOutDir: true, assetsInlineLimit: 0, chunkSizeWarningLimit: 3000 },
});
