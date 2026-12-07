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
       "Run the boxes **one at a time, top to bottom** (click ▶ on each, wait until it finishes).\n\n"
       "GPT-SoVITS is MIT-licensed, so the trained voice can be used commercially.\n\n"
       "This notebook installs its own Python 3.10 in a separate folder, so it does not change Colab's own Python."),
    md("## Step 1 — Connect Google Drive and build the training set\n"
       "Allow access when Colab asks. The box finds **Rubric Hunting Part 1.mp3** anywhere in your Drive, copies it, and cuts it into short clips with transcripts (2 to 4 minutes)."),
    code("from google.colab import drive\n"
         "drive.mount('/content/drive')\n"
         "import glob, os, subprocess, shutil, time, json\n"
         "AUDIO_NAME = 'Rubric Hunting Part 1.mp3'\n"
         "hits = glob.glob('/content/drive/MyDrive/**/' + AUDIO_NAME, recursive=True)\n"
         "assert hits, 'Could not find ' + AUDIO_NAME + ' in your Drive. Put it in My Drive and run again.'\n"
         "print('Found', hits[0])\n"
         "for attempt in range(5):\n"
         "    try:\n"
         "        shutil.copy(hits[0], '/content/voice.mp3'); break\n"
         "    except OSError as e:\n"
         "        print('Drive was slow, retrying...', e); time.sleep(5)\n"
         "FF = '/usr/bin/ffmpeg' if os.path.exists('/usr/bin/ffmpeg') else 'ffmpeg'\n"
         "def ff(*args):\n"
         "    r = subprocess.run([FF, '-y', '-v', 'error', *args], capture_output=True, text=True)\n"
         "    if r.returncode: raise RuntimeError('ffmpeg failed: ' + r.stderr[-800:])\n"
         f"CLIPS = {json.dumps(clips, ensure_ascii=False)}\n"
         f"REF = {ref_idx}\n"
         "os.makedirs('/content/dataset/wavs', exist_ok=True)\n"
         "ff('-i', '/content/voice.mp3', '-ac', '1', '-ar', '32000', '/content/dataset/full.wav')\n"
         "rows = []\n"
         "for i, (s, e, t) in enumerate(CLIPS):\n"
         "    p = f'/content/dataset/wavs/clip_{i:04d}.wav'\n"
         "    ff('-i', '/content/dataset/full.wav', '-ss', str(max(0, s - 0.15)), '-to', str(e + 0.2), p)\n"
         "    rows.append(f'{p}|myvoice|en|{t}')\n"
         "open('/content/dataset/voice.list', 'w').write('\\n'.join(rows) + '\\n')\n"
         "os.makedirs('/content/drive/MyDrive/AIR-voice-model', exist_ok=True)\n"
         "ref_wav = f'/content/dataset/wavs/clip_{REF:04d}.wav'\n"
         "shutil.copy(ref_wav, '/content/drive/MyDrive/AIR-voice-model/reference.wav')\n"
         "open('/content/drive/MyDrive/AIR-voice-model/reference_text.txt', 'w').write(CLIPS[REF][2])\n"
         "print(len(rows), 'clips ready, total', round(sum(e - s for s, e, _ in CLIPS) / 60, 1), 'min')\n"
         "print('Reference text:', CLIPS[REF][2])"),
    md("## Step 2 — Install GPT-SoVITS (about 15–20 minutes)\n"
       "Lots of text will scroll past. Wait until the box shows **ALL DONE**."),
    code("%%bash\n"
         "set -e\n"
         "cd /content\n"
         "if [ ! -d /content/miniforge ]; then\n"
         "  wget -q https://github.com/conda-forge/miniforge/releases/latest/download/Miniforge3-Linux-x86_64.sh -O miniforge.sh\n"
         "  bash miniforge.sh -b -p /content/miniforge > /dev/null\n"
         "fi\n"
         "source /content/miniforge/bin/activate\n"
         "conda env list | awk '{print $1}' | grep -Fxq GPTSoVITS || conda create -y -q -n GPTSoVITS python=3.10 > /dev/null\n"
         "conda activate GPTSoVITS\n"
         "python --version\n"
         "[ -d GPT-SoVITS ] || git clone -q https://github.com/RVC-Boss/GPT-SoVITS.git\n"
         "cd GPT-SoVITS\n"
         "bash install.sh --device CU126 --source HF\n"
         "echo ALL DONE"),
    md("## Step 3 — Open the training web page\n"
       "Press ▶. In 1–3 minutes it prints a **trycloudflare.com** link. Click it, then follow the steps below in that page. "
       "The page keeps running in the background, so you can still use the other boxes.\n\n"
       "**A. Tab `1-GPT-SoVITS-TTS` → `1A-Dataset Formatting Tool`**\n"
       "- *Experiment/model name*: `myvoice`\n"
       "- *Text labelling file*: `/content/dataset/voice.list`\n"
       "- *Audio dataset folder*: leave **empty**\n"
       "- Click **Open Training Set One-Click Formatting** and wait until it says it finished.\n\n"
       "**B. Tab `1B-Fine-Tuning`**\n"
       "- SoVITS Training: keep defaults → click **Open SoVITS Training**, wait for it to finish.\n"
       "- GPT Training: keep defaults → click **Open GPT Training**, wait for it to finish.\n\n"
       "**C. Tab `1C-Inference`** (test it)\n"
       "- Click **refreshing model paths**, choose the newest `myvoice` entries in both lists.\n"
       "- Click **Open TTS Inference WebUI**, then run **Step 3b** below to get its link."),
    code("import subprocess, socket, time\n"
         "ENV = 'source /content/miniforge/bin/activate GPTSoVITS && '\n"
         "# the newest web libraries break this older web page, so pin compatible versions\n"
         "subprocess.run(['bash', '-c', ENV + \"pip install -q 'fastapi[standard]==0.115.12' 'starlette<0.47'\"], check=True)\n"
         "subprocess.run(['bash', '-c', 'pkill -f webui.py || true'])\n"
         "log = open('/content/webui.log', 'w')\n"
         "webui = subprocess.Popen(['bash', '-c', ENV + 'cd /content/GPT-SoVITS && export is_share=False && python webui.py en_US'],\n"
         "                         stdout=log, stderr=subprocess.STDOUT)\n"
         "def port_open(port):\n"
         "    with socket.socket() as s:\n"
         "        return s.connect_ex(('127.0.0.1', port)) == 0\n"
         "import os, re\n"
         "def open_link(port):\n"
         "    # Cloudflare quick link: keeps the page's live updates working (Colab's own link drops them)\n"
         "    if not os.path.exists('/content/cloudflared'):\n"
         "        subprocess.run(['wget', '-q', '-O', '/content/cloudflared',\n"
         "                        'https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64'], check=True)\n"
         "        os.chmod('/content/cloudflared', 0o755)\n"
         "    lf = f'/content/tunnel_{port}.log'\n"
         "    subprocess.Popen(['/content/cloudflared', 'tunnel', '--no-autoupdate', '--url', f'http://127.0.0.1:{port}'],\n"
         "                     stdout=open(lf, 'w'), stderr=subprocess.STDOUT)\n"
         "    for _ in range(60):\n"
         "        m = re.search(r'https://[a-z0-9-]+\\.trycloudflare\\.com', open(lf).read())\n"
         "        if m:\n"
         "            return m.group(0)\n"
         "        time.sleep(1)\n"
         "    return 'Link not ready: ' + open(lf).read()[-1500:]\n"
         "for _ in range(300):\n"
         "    if port_open(9874) or webui.poll() is not None:\n"
         "        break\n"
         "    time.sleep(1)\n"
         "if port_open(9874):\n"
         "    print('Training page is ready. Open this link:')\n"
         "    print(open_link(9874))\n"
         "else:\n"
         "    print('The page did not start. Last lines of the log:')\n"
         "    print(open('/content/webui.log').read()[-3000:])"),
    md("## Step 3b — Link for the test (inference) page\n"
       "Run this only after clicking **Open TTS Inference WebUI** in tab 1C. In the page it opens:\n"
       "- Upload `reference.wav` from Drive folder **AIR-voice-model**, paste the text from `reference_text.txt` into *Text for reference audio*, language **English**.\n"
       "- Type a sentence in *Inference text*, language **English**, click **Start inference**."),
    code("import socket, time\n"
         "for _ in range(300):\n"
         "    with socket.socket() as s:\n"
         "        if s.connect_ex(('127.0.0.1', 9872)) == 0:\n"
         "            break\n"
         "    time.sleep(1)\n"
         "print('Test page link:')\n"
         "print(open_link(9872))"),
    md("## Step 4 — Save your trained voice model to Google Drive\n"
       "Saves into **My Drive → AIR-voice-model**, so you do not need to train again."),
    code("!mkdir -p /content/drive/MyDrive/AIR-voice-model\n"
         "!cp -v /content/GPT-SoVITS/GPT_weights*/myvoice* /content/GPT-SoVITS/SoVITS_weights*/myvoice* /content/drive/MyDrive/AIR-voice-model/\n"
         "!ls -la /content/drive/MyDrive/AIR-voice-model"),
]
nb = {"cells": cells, "metadata": {"accelerator": "GPU", "colab": {"provenance": [], "gpuType": "T4"},
      "kernelspec": {"display_name": "Python 3", "name": "python3"}}, "nbformat": 4, "nbformat_minor": 0}
json.dump(nb, open(out, "w"), ensure_ascii=False, indent=1)
print(len(clips), "clips; reference clip", ref_idx, clips[ref_idx])
