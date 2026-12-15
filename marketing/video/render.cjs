// Renders promo.html to MP4 with its sound: seek(t) and screenshot every frame, synthesise the soundtrack from the
// page's SOUNDS (audio.py), and encode both (H.264 + AAC, yuv420p, faststart). From the repository root:
//   node marketing/video/render.cjs ar marketing/video/out/sallimhum-ar.mp4 [fps]
// Needs Google Chrome (Playwright's "chrome" channel), ffmpeg and uv (for numpy). Nothing is sent anywhere.
const fs = require("fs");
const os = require("os");
const path = require("path");
const { spawn, spawnSync } = require("child_process");
const { chromium } = require(path.join(__dirname, "../../tests/e2e/node_modules/playwright"));

const W = 1080, H = 2340;

async function main() {
  const [lang = "ar", outFile = `sallimhum-${lang}.mp4`, fpsArg = "30"] = process.argv.slice(2);
  const fps = Number(fpsArg);
  const browser = await chromium.launch({ channel: "chrome" });
  const page = await browser.newPage({ viewport: { width: W, height: H }, deviceScaleFactor: 1 });
  await page.goto(`file://${path.join(__dirname, "promo.html")}?lang=${lang}`);
  await page.evaluate(() => window.ready);
  const duration = await page.evaluate(() => window.DURATION);
  const sounds = await page.evaluate(() => window.SOUNDS);

  const work = fs.mkdtempSync(path.join(os.tmpdir(), "sallimhum-video-"));
  const cues = path.join(work, "sounds.json");
  const wav = path.join(work, "sound.wav");
  fs.writeFileSync(cues, JSON.stringify(sounds));
  const audio = spawnSync("uv", ["run", "--quiet", "--with", "numpy", "python", path.join(__dirname, "audio.py"), cues,
    String(duration), wav], { stdio: "inherit" });
  if (audio.status !== 0) throw new Error("audio.py failed");

  const frames = Math.round(duration * fps);
  const ffmpeg = spawn("ffmpeg", ["-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", String(fps), "-i", "-",
    "-i", wav, "-c:v", "libx264", "-preset", "slow", "-crf", "21", "-pix_fmt", "yuv420p", "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-c:a", "aac", "-b:a", "160k",
    "-movflags", "+faststart", "-t", String(duration), outFile], { stdio: ["pipe", "inherit", "inherit"] });
  const frame = await page.$("#frame");
  for (let i = 0; i < frames; i += 1) {
    await page.evaluate((t) => window.seek(t), i / fps);
    const png = await frame.screenshot({ type: "png" });
    if (!ffmpeg.stdin.write(png)) await new Promise((r) => ffmpeg.stdin.once("drain", r));
    if (i % (fps * 10) === 0) process.stdout.write(`${lang}: ${(i / fps).toFixed(0)}s / ${duration}s\n`);
  }
  ffmpeg.stdin.end();
  await new Promise((resolve, reject) => ffmpeg.on("close", (code) => (code === 0 ? resolve() : reject(new Error(`ffmpeg ${code}`)))));
  await browser.close();
  fs.rmSync(work, { recursive: true, force: true });
  process.stdout.write(`${lang}: wrote ${outFile} (${frames} frames)\n`);
}

main().catch((err) => { console.error(err); process.exit(1); });
