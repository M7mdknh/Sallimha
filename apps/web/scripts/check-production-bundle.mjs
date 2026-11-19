// Fails when a production console build contains development tools (the WhatsApp simulator, its API calls or its
// copy). Run after `npm run build` without VITE_SALLIMHA_DEV_TOOLS; CI and the image build run it.
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";

const dist = new URL("../dist/", import.meta.url).pathname;
const markers = ["/api/dev/sim", "/dev/simulator", "simOutage", "محاكي واتساب", "WhatsApp simulator"];
const files = [];
const walk = (dir) => {
  for (const entry of readdirSync(dir, { withFileTypes: true })) {
    const path = join(dir, entry.name);
    if (entry.isDirectory()) walk(path);
    else if (/\.(js|html|css)$/.test(entry.name)) files.push(path);
  }
};
walk(dist);
const found = files.flatMap((file) => {
  const text = readFileSync(file, "utf8");
  return markers.filter((m) => text.includes(m)).map((m) => `${file.slice(dist.length)}: ${m}`);
});
if (!files.length) {
  console.error("check-production-bundle: no built files in dist/ (run npm run build first)");
  process.exit(1);
}
if (found.length) {
  console.error("Development tools found in the production bundle:\n  " + found.join("\n  "));
  process.exit(1);
}
console.log(`check-production-bundle: ${files.length} files, no development tools`);
