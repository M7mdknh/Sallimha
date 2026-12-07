/** True only for the Vite dev server and for builds made with VITE_SALLIMHA_DEV_TOOLS=1 (the local demo and the
 *  browser tests); set in vite.config.ts with `define`, so every use is replaced by a literal at build time and a
 *  production build drops the WhatsApp simulator page, its API calls and its copy. The server refuses the
 *  /api/dev/sim/* routes outside local/test in any case. Changing it needs a rebuild of the console. */
declare const __SALLIMHA_DEV_TOOLS__: boolean;
