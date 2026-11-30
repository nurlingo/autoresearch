// Run Tilawa over recordings and save every event plus the decoded phonemes.
//
//   node run.mjs <manifest.json> <out dir> <declared|free>
//
// manifest: [{ case_id, audio, surah, fromAyah, toAyah }]. Audio is decoded with
// ffmpeg to 16 kHz mono float32 and pushed in 300 ms chunks, as a live stream would
// be. Everything runs locally; only the model and reference are downloaded (once,
// sha256-checked by the SDK).
import { spawnSync } from "node:child_process";
import { mkdirSync, readFileSync, writeFileSync, existsSync } from "node:fs";
import { join } from "node:path";
import { createTilawa } from "@tilawa/core/node";

const [manifestPath, outDir, mode] = process.argv.slice(2);
if (!manifestPath || !outDir || !["declared", "free"].includes(mode)) {
  console.error("usage: node run.mjs <manifest.json> <out dir> <declared|free>");
  process.exit(2);
}
mkdirSync(outDir, { recursive: true });
const manifest = JSON.parse(readFileSync(manifestPath, "utf8"));

function decode(path) {
  const r = spawnSync("ffmpeg", ["-v", "error", "-i", path, "-f", "f32le", "-ac", "1", "-ar", "16000", "-"],
    { maxBuffer: 1 << 30 });
  if (r.status !== 0) throw new Error(`ffmpeg failed on ${path}: ${r.stderr}`);
  const b = r.stdout;
  return new Float32Array(b.buffer, b.byteOffset, b.byteLength / 4);
}

const tilawa = await createTilawa({ tier: "full", recordEvidence: true });
const t0 = Date.now();
let done = 0;
for (const item of manifest) {
  const out = join(outDir, `${item.case_id}.json`);
  if (existsSync(out)) { done++; continue; }
  const samples = decode(item.audio);
  const session = mode === "declared"
    ? tilawa.startMemorization({ surah: item.surah, fromAyah: item.fromAyah, toAyah: item.toAyah })
    : tilawa.startFreeRecitation();
  const events = [];
  session.subscribe((e) => {
    if (e.type === "position") {
      // Keep the best candidate only; the full ranked list is large and not needed here.
      const { observed, trace, hypotheses, ...rest } = e;
      events.push({ ...rest, best: observed?.[0] ?? null, n_candidates: observed?.length ?? 0 });
    } else {
      events.push(e);
    }
  });
  const step = 4800; // 300 ms
  for (let i = 0; i < samples.length; i += step) session.pushAudio(samples.subarray(i, i + step), 16000);
  await session.end();
  const evidence = session.evidence().map((ev) => ({
    inventory: ev.inventory, frameMs: ev.frameMs,
    phonemes: ev.phonemes.map(({ p, start, end, conf }) => ({ p, start, end, conf })),
  }));
  writeFileSync(out, JSON.stringify({
    case_id: item.case_id, mode, passage: { surah: item.surah, fromAyah: item.fromAyah, toAyah: item.toAyah },
    seconds: samples.length / 16000, mistakes: session.mistakes(), events, evidence,
  }));
  session.dispose();
  done++;
  console.error(`${done}/${manifest.length} ${item.case_id} ${(samples.length / 16000).toFixed(0)}s, ` +
    `${session.mistakes().length} mistakes, ${((Date.now() - t0) / 1000).toFixed(0)}s elapsed`);
}
await tilawa.dispose();
