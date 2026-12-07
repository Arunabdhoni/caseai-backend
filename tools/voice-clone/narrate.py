# Generate each script line in the cloned voice, verify it with Whisper, retry if words are off.
# Usage: python narrate.py <voice_ref.wav> <script.txt> <outdir> ['{"17": 3.2}']
# Settings: EXAGGERATION (expressiveness, default 0.5) and CFG (pace, default 0.5) env vars.
# Pauses: 0.6 s inside a topic; end a script line with " ||" for a longer 1.1 s topic break.
import sys, os, json, re, difflib, torch, torchaudio as ta
from chatterbox.tts import ChatterboxTTS
from faster_whisper import WhisperModel
ref, script, outdir = sys.argv[1], sys.argv[2], sys.argv[3]
pause_after = json.loads(sys.argv[4]) if len(sys.argv) > 4 else {}
EX, CFG = float(os.environ.get("EXAGGERATION", 0.5)), float(os.environ.get("CFG", 0.5))
raw = [l.strip() for l in open(script) if l.strip()]
breaks = {i for i, l in enumerate(raw) if l.endswith("||")}
lines = [l.rstrip("|").strip() for l in raw]
m = ChatterboxTTS.from_pretrained(device="cpu"); m.prepare_conditionals(ref, exaggeration=EX)
asr = WhisperModel('small', device='cpu', compute_type='int8')
norm = lambda s: re.sub(r'[^a-z ]', '', s.lower().replace('-', ' ')).split()
parts, timeline, t = [], [], 0.0
for i, line in enumerate(lines):
    best = None
    for attempt in range(3):
        torch.manual_seed(1000 + 37 * i + attempt)
        wav = m.generate(line, exaggeration=EX, cfg_weight=CFG)
        ta.save(f"{outdir}/line_{i:02d}.wav", wav, m.sr)
        heard = " ".join(s.text for s in asr.transcribe(f"{outdir}/line_{i:02d}.wav")[0])
        score = difflib.SequenceMatcher(None, norm(line), norm(heard)).ratio()
        if best is None or score > best[0]: best = (score, wav, heard)
        if score >= 0.9: break
    score, wav, heard = best
    ta.save(f"{outdir}/line_{i:02d}.wav", wav, m.sr)
    dur = wav.shape[-1] / m.sr
    gap = float(pause_after.get(str(i), 1.1 if i in breaks else 0.6))
    timeline.append(dict(i=i, start=round(t, 3), end=round(t + dur, 3), text=line))
    parts += [wav, torch.zeros(1, int(m.sr * gap))]
    t += dur + gap
    print(f"line {i} score {score:.2f} {dur:.1f}s | {heard.strip()[:80]}", flush=True)
full = torch.cat(parts, -1); ta.save(f"{outdir}/narration.wav", full, m.sr)
json.dump(dict(lines=timeline, total=round(t, 3)), open(f"{outdir}/lines.json", "w"), indent=1)
print("saved", round(t, 1), "sec")
