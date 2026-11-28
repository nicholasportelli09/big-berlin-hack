// Offline build for the iOS WKWebView (see context/research/toolchain-check.md on lane/prep):
// relative paths, one classic (IIFE) script, no module preload, no CDN.
import { defineConfig } from 'vite';

const classicScript = () => ({
  name: 'classic-script',
  enforce: 'post',
  transformIndexHtml: (html) =>
    html.replace(/<script type="module" crossorigin src="([^"]+)"><\/script>/, '<script defer src="$1"></script>'),
});

// three's KTX2Loader builds a default transcoder address from import.meta.url, which a classic script does not have
// (the page would stop with "Invalid base URL"). src/detail.js sets its own path, public/basis/, so the default goes.
const noDefaultTranscoder = () => ({
  name: 'ktx2-no-default-transcoder',
  transform(code, id) {
    if (!id.includes('KTX2Loader')) return null;
    return code.replace(/new URL\(\s*'\.\.\/libs\/basis\/basis_transcoder\.(?:wasm|js)',\s*import\.meta\.url\s*\)\.toString\(\)/g, "''");
  },
});

export default defineConfig({
  base: './',
  plugins: [classicScript(), noDefaultTranscoder()],
  build: {
    assetsInlineLimit: 0,
    modulePreload: false,
    rollupOptions: { output: { format: 'iife', inlineDynamicImports: true } },
  },
});
