"""Build a Google Colab notebook that fine-tunes GPT-SoVITS (MIT) on one long voice recording.

Usage: python build_notebook.py <transcript.json> <out.ipynb>
transcript.json: list of {"s": start_sec, "e": end_sec, "t": text, "lp": avg_logprob} from faster-whisper.
"""
import json, sys

tjson, out = sys.argv[1], sys.argv[2]
segs = json.load(open(tjson))

# Merge adjacent confident segments into 3-12 s training clips.
clips, cur = [], None
for s in segs:
    if s["lp"] < -0.6:
        if cur and cur["e"] - cur["s"] >= 3:
            clips.append(cur)
        cur = None
        continue
    if cur and s["s"] - cur["e"] < 0.5 and s["e"] - cur["s"] <= 12:
        cur["e"] = s["e"]
        cur["t"] += " " + s["t"]
    else:
        if cur and cur["e"] - cur["s"] >= 3:
            clips.append(cur)
        cur = dict(s=s["s"], e=s["e"], t=s["t"])
if cur and cur["e"] - cur["s"] >= 3:
    clips.append(cur)
clips = [[round(c["s"], 1), round(c["e"], 1), " ".join(c["t"].replace("|", " ").split())] for c in clips]

# Reference clip for inference: GPT-SoVITS needs 3-10 s. Prefer one near 15:00 (calm explaining).
cands = [i for i, c in enumerate(clips) if 6 <= c[1] - c[0] <= 9.5]
ref_idx = min(cands, key=lambda i: abs(clips[i][0] - 900))

def md(src):
    return {"cell_type": "markdown", "metadata": {}, "source": src}

def code(src):
    return {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": src}

cells = [
    md("# Train your own voice model (GPT-SoVITS, free on Colab)\n\n"
       "**Before you start:** menu **Runtime → Change runtime type → T4 GPU → Save**.\n\n"
       "Run the cells **one at a time, top to bottom** (click ▶ on each, wait for it to finish).\n\n"
       "GPT-SoVITS is MIT-licensed, so the trained voice can be used commercially."),
    md("## Step 1 — Install Conda (the runtime will restart, that is expected)\n"
       "After this cell finishes, Colab says the session crashed/restarted. That is normal. Continue with Step 2."),
    code("%pip install -q condacolab\n"
         "import condacolab\n"
         "condacolab.install_from_url(\"https://repo.anaconda.com/archive/Anaconda3-2024.10-1-Linux-x86_64.sh\")"),
    md("## Step 2 — Connect Google Drive and build the training set\n"
       "Allow access when Colab asks. The cell finds **Rubric Hunting Part 1.mp3** anywhere in your Drive and cuts it into short clips with transcripts."),
    code("from google.colab import drive\n"
         "drive.mount('/content/drive')\n"
         "import glob, os, subprocess, json\n"
         "AUDIO_NAME = 'Rubric Hunting Part 1.mp3'\n"
         "hits = glob.glob('/content/drive/MyDrive/**/' + AUDIO_NAME, recursive=True)\n"
         "assert hits, 'Could not find ' + AUDIO_NAME + ' in your Drive. Put it in My Drive and run again.'\n"
         "AUDIO = hits[0]; print('Using', AUDIO)\n"
         f"CLIPS = {json.dumps(clips, ensure_ascii=False)}\n"
         f"REF = {ref_idx}\n"
         "os.makedirs('/content/dataset/wavs', exist_ok=True)\n"
         "subprocess.run(['ffmpeg','-y','-v','error','-i',AUDIO,'-ac','1','-ar','32000','/content/dataset/full.wav'], check=True)\n"
         "rows = []\n"
         "for i, (s, e, t) in enumerate(CLIPS):\n"
         "    p = f'/content/dataset/wavs/clip_{i:04d}.wav'\n"
         "    subprocess.run(['ffmpeg','-y','-v','error','-i','/content/dataset/full.wav','-ss',str(max(0,s-0.15)),'-to',str(e+0.2),p], check=True)\n"
         "    rows.append(f'{p}|myvoice|en|{t}')\n"
         "open('/content/dataset/voice.list','w').write('\\n'.join(rows)+'\\n')\n"
         "os.makedirs('/content/drive/MyDrive/AIR-voice-model', exist_ok=True)\n"
         "ref_wav = f'/content/dataset/wavs/clip_{REF:04d}.wav'\n"
         "subprocess.run(['cp', ref_wav, '/content/drive/MyDrive/AIR-voice-model/reference.wav'], check=True)\n"
         "open('/content/drive/MyDrive/AIR-voice-model/reference_text.txt','w').write(CLIPS[REF][2])\n"
         "print(len(rows), 'clips ready, total', round(sum(e-s for s,e,_ in CLIPS)/60,1), 'min')\n"
         "print('Reference clip for later:', ref_wav)\n"
         "print('Reference text:', CLIPS[REF][2])"),
    md("## Step 3 — Install GPT-SoVITS (about 10–15 minutes)"),
    code("%%bash\n"
         "set -e\n"
         "cd /content\n"
         "[ -d GPT-SoVITS ] || git clone https://github.com/RVC-Boss/GPT-SoVITS.git\n"
         "cd GPT-SoVITS\n"
         "conda env list | awk '{print $1}' | grep -Fxq GPTSoVITS || conda create -n GPTSoVITS python=3.10 -y\n"
         "source activate GPTSoVITS\n"
         "pip install -q ipykernel\n"
         "bash install.sh --device CU126 --source HF"),
    md("## Step 4 — Open the training web page\n"
       "This cell keeps running. Click the **https://….gradio.live** link it prints, then follow the steps below in that page.\n\n"
       "**A. Tab `1-GPT-SoVITS-TTS` → `1A-Dataset Formatting Tool`**\n"
       "- *Experiment/model name*: `myvoice`\n"
       "- *Text labelling file*: `/content/dataset/voice.list`\n"
       "- *Audio dataset folder*: leave **empty**\n"
       "- Click **Open Training Set One-Click Formatting** and wait until it says it finished.\n\n"
       "**B. Tab `1B-Fine-Tuning`**\n"
       "- SoVITS Training: keep defaults (about 8 epochs) → click **Open SoVITS Training**, wait for it to finish (≈15–25 min).\n"
       "- GPT Training: keep defaults (about 15 epochs) → click **Open GPT Training**, wait for it to finish (≈15–25 min).\n\n"
       "**C. Tab `1C-Inference`** (test it)\n"
       "- Click **refreshing model paths**, choose the newest `myvoice` entries in the GPT and SoVITS lists.\n"
       "- Click **Open TTS Inference WebUI**; a second link appears in the cell output. Open it.\n"
       "- Upload `reference.wav` from Drive folder **AIR-voice-model**, paste the text from `reference_text.txt` into *Text for reference audio*, language **English**.\n"
       "- Type your script in *Inference text*, language **English**, click **Start inference**.\n\n"
       "When you are happy, click ■ (stop) on this cell and run Step 5 to save the model."),
    code("!cd /content/GPT-SoVITS && source activate GPTSoVITS && export is_share=True && python webui.py"),
    md("## Step 5 — Save your trained voice model to Google Drive\n"
       "Saves into **My Drive → AIR-voice-model**, so you do not need to train again next time."),
    code("!mkdir -p /content/drive/MyDrive/AIR-voice-model\n"
         "!cp -v /content/GPT-SoVITS/GPT_weights*/myvoice* /content/GPT-SoVITS/SoVITS_weights*/myvoice* /content/drive/MyDrive/AIR-voice-model/\n"
         "!ls -la /content/drive/MyDrive/AIR-voice-model"),
]
nb = {"cells": cells, "metadata": {"accelerator": "GPU", "colab": {"provenance": [], "gpuType": "T4"},
      "kernelspec": {"display_name": "Python 3", "name": "python3"}}, "nbformat": 4, "nbformat_minor": 0}
json.dump(nb, open(out, "w"), ensure_ascii=False, indent=1)
print(len(clips), "clips; reference clip", ref_idx, clips[ref_idx])
