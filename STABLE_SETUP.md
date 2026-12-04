# HandTalk AI stable backup

This branch includes the working React frontends, integrated Flask backend, runtime recognition models, reference videos and all 198 word avatar landmark sequences. Application source and runtime binaries are copied unchanged from the accepted local application.

## Supported environment and startup

Verified with Windows, Python 3.11.9 and Node.js 24.19.0. Windows SAPI5 is the primary TTS engine; other platforms have not been tested. Python must include Tkinter. From this repository root:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-runtime.txt
npm.cmd ci
.\.venv\Scripts\python.exe -B python/api.py
```

In a second terminal at the repository root:

```powershell
npm.cmd run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

Open http://127.0.0.1:5173. Avatar conversion is at http://127.0.0.1:5173/text-to-sign. The backend defaults to http://127.0.0.1:5001; an optional positional port is supported (`python -B python/api.py 5002`). The frontend reads VITE_API_BASE_URL, with the matching port 5001 default. `.env.example` is safe and matches this configuration.

The root frontend is active. `frontend/` is a separately runnable counterpart; run `npm ci` and `npm run dev` there instead if required. Do not run both on the same port. Each retains its existing 17 reference-video paths.

`requirements-runtime.txt` declares the direct integrated runtime dependencies at versions read from the working installation, including Flask, Flask-CORS and Windows TTS support missing from the historical `requirements.txt`. The historical file is preserved unchanged. No clean-environment dependency installation was performed during backup; validation reused installed third-party dependencies.

## Runtime structure

- `src/`, `public/`, `frontend/`: landing/navigation, letter and word recognition, camera display, keyboard/cursor/TTS controls, collapsible vocabulary, video popup and Text-to-Sign playback.
- `python/api.py`: integrated Flask endpoints; `predict.py`, `config.py`, `utils.py`, `word_recognition.py`, `speech.py`, `text_to_sign_service.py`: runtime services.
- `models/sign_model_final.keras`, `models/labels.npy`, `models/scaler.pkl`: active alphabet model and preprocessing artifacts.
- `modules/words/models/word_model_normalized_attention.keras`, `word_labels.npy`: active 17-class word model and labels.
- `modules/alphabet/python/` and matching three model/support files: preserved standalone alphabet inference module.
- `modules/words/python/`: standalone live word inference and its helpers.
- `modules/text_to_sign/python/avatar_sign.py` and `text_to_sign.py`: original renderer and phrase matching/video utility.
- `Dataset/Words_Landmarks/`: eight animal samples and 190 files under Greetings, covering all 17 supported signs.
- `public/reference-videos/` and `frontend/public/reference-videos/`: 17 videos each, unchanged.
- `RUNTIME_ASSET_SHA256.json`: raw binary asset checksums.

## Verification and limitations

Validation uses the backup's own source, model and dataset paths with existing installed dependencies. Frontend TypeScript/build checks and playback tests are run in both frontend locations where applicable. Backend checks include model inference, API contracts, 17-sign availability and decoding all frames for Hello, Cat, Fish and Thank you. Synthetic letter inputs and blank-image API requests are smoke tests, not recognition-accuracy evaluation. No new camera/browser/TTS audible acceptance test or fresh-machine installation is claimed. The owner previously reported all 15 acceptance tests passed.

Sentence Recognition remains Coming Soon. Alphabet avatar animation is not implemented because Alphabet_Landmarks is absent. Standalone text_to_sign.py video/image display expects Dataset/Sign_Output and Dataset/Alphabet, which are absent in the original workspace; phrase matching and browser word-avatar playback do not require them. Known greeting hand-detection gaps are preserved. Optional standalone voice input requires a microphone and may use an external speech-recognition service.

Original training images, raw CSV data, raw word-video training datasets, ZIP backups, alternate unused models, environments, dependencies, caches, generated builds, logs and frontend backup folders are not part of this runtime snapshot. Historical training data already committed on the parent remains in Git history, but is excluded from this branch's current tree. Training-only legacy scripts inherited from the parent are not needed to run the web app and may reference excluded data. No datasets or models were retrained or altered.

No explicit redistribution restriction was found alongside the selected local runtime files; third-party/team provenance has not been independently legally certified. This backup does not grant a new dataset or model license.
