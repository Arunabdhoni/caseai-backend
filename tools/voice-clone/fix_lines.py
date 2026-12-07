# Regenerate specific lines until required phrases are heard, then rebuild narration + timeline.
import sys, os, json, torch, torchaudio as ta
from chatterbox.tts import ChatterboxTTS
from faster_whisper import WhisperModel
d, fixes = sys.argv[1], json.loads(sys.argv[2])   # {"14": ["arsenicum patient"], ...}
lines = [l.strip() for l in open(f"{d}/script.txt") if l.strip()]
m = ChatterboxTTS.from_pretrained(device="cpu"); import os; m.prepare_conditionals(os.environ.get("VOICE_REF", "voice/default_voice_ref.wav"), exaggeration=0.5)
asr = WhisperModel('small', device='cpu', compute_type='int8')
for i, must in fixes.items():
    i = int(i); best = None
    for seed in range(6):
        torch.manual_seed(int(os.environ.get("SEED_BASE", 9000)) + 13 * i + seed); wav = m.generate(lines[i], cfg_weight=0.5)
        ta.save(f"{d}/audio/try.wav", wav, m.sr)
        heard = " ".join(s.text for s in asr.transcribe(f"{d}/audio/try.wav")[0]).lower()
        hits = sum(p in heard for p in must)
        print(i, seed, hits, heard[:90], flush=True)
        if best is None or hits > best[0]: best = (hits, wav)
        if hits == len(must): break
    ta.save(f"{d}/audio/line_{i:02d}.wav", best[1], m.sr)
L = json.load(open(f"{d}/audio/lines.json")); gaps = {int(k): v for k, v in json.load(open(f"{d}/audio/gaps.json")).items()} if False else {17: 3.2}
parts, t, out = [], 0.0, []
for i in range(len(lines)):
    w, sr = ta.load(f"{d}/audio/line_{i:02d}.wav"); dur = w.shape[-1] / sr; gap = gaps.get(i, 0.8)
    out.append(dict(i=i, start=round(t, 3), end=round(t + dur, 3), text=lines[i])); parts += [w, torch.zeros(1, int(sr * gap))]; t += dur + gap
ta.save(f"{d}/audio/narration.wav", torch.cat(parts, -1), sr)
json.dump(dict(lines=out, total=round(t, 3)), open(f"{d}/audio/lines.json", "w"), indent=1); print("total", round(t, 1))
