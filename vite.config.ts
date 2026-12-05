import { defineConfig } from 'vite';

// Relative base: the built site works from any folder, including https://<user>.github.io/<repo>/ on GitHub Pages.
// Routes are hash-based (#/gunsmith), so the page itself never moves.
export default defineConfig({ base: './' });
