// Offline build for the iOS WKWebView (see context/research/toolchain-check.md on lane/prep):
// relative paths, one classic (IIFE) script, no module preload, no CDN.
import { defineConfig } from 'vite';

const classicScript = () => ({
  name: 'classic-script',
  enforce: 'post',
  transformIndexHtml: (html) =>
    html.replace(/<script type="module" crossorigin src="([^"]+)"><\/script>/, '<script defer src="$1"></script>'),
});

export default defineConfig({
  base: './',
  plugins: [classicScript()],
  build: {
    assetsInlineLimit: 0,
    modulePreload: false,
    rollupOptions: { output: { format: 'iife', inlineDynamicImports: true } },
  },
});
