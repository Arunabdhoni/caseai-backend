# Writing narration scripts for the cloned voice

The voice model guesses rhythm and stress from the text. These rules keep it sounding human.

1. **One idea per sentence.** Aim for 6 to 14 words. Split long lists into two sentences.
2. **Commas where a teacher breathes.** "But he drinks only a little, again and again."
3. **No bare letters.** Write "R is for restlessness", not "R, restlessness".
4. **Numbers in words.** "between one and two o'clock", "three, two, one".
5. **Hard names: use the spelling that tested right** (see the pronunciation list below). Keep the
   correct spelling on screen and in subtitles; only the narration text changes.
6. **Avoid words the model mangles.** Found so far: "Ailments" (said as "elements"), so write
   "Complaints come from...".
7. **Topic breaks.** End the last line of a topic with ` ||` for a longer pause. Other lines get a
   short 0.6 s pause.
8. **Every line is checked by speech-to-text**; any line that drifts is regenerated
   (`fix_lines.py`) with the key words that must be heard.

## Pronunciation list
Fill in from the pronunciation test as choices are made.

| Word | Narration spelling |
|---|---|
| Abrotanum | (pending) |
| Natrum muriaticum | (pending) |
| Bryonia | (pending) |

## Voice settings
Default reference: a calm 17 s stretch of the high-quality Rubric Hunting recording (about 40 dB
between voice and background).

Chosen from the voice settings test: takes 4, 5 and 6, which all use the slower pace (`CFG` 0.3).
Expressiveness changes per line with a tag at the start of the line:

| Tag | Expressiveness | Use for |
|---|---|---|
| `[calm]` | 0.35 (take 4) | keynotes, definitions, modalities |
| `[teach]` | 0.5 (take 5), the default | explanations, comparisons |
| `[lively]` | 0.7 (take 6) | opening hook, "examiners love this", quiz, answer, recap |

## Audio clean-up
`denoise.py` removes steady background hiss using a profile from the quietest moments inside speech.
The final mix uses a 70 Hz high-pass and loudness normalisation to -16 LUFS.
