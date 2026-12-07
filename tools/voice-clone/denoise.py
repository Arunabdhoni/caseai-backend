# Spectral noise reduction using a noise profile learned from the quietest moments inside speech.
import sys, numpy as np, torch, torchaudio as ta, noisereduce as nr
src, dst = sys.argv[1], sys.argv[2]
w, sr = ta.load(src); x = w[0].numpy()
fr = int(sr * .03); n = len(x) // fr
rms = np.array([np.sqrt((x[i*fr:(i+1)*fr]**2).mean()) for i in range(n)])
idx = [i for i in range(n) if rms[i] > 1e-6]; thr = np.quantile(rms[idx], 0.08)
noise = np.concatenate([x[i*fr:(i+1)*fr] for i in idx if rms[i] <= thr])
y = nr.reduce_noise(y=x, sr=sr, y_noise=noise, stationary=True, prop_decrease=0.9, n_fft=1024)
ta.save(dst, torch.tensor(y, dtype=torch.float32).unsqueeze(0), sr)
