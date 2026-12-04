# Frontend integration requirements

The active frontend runs from the repository root. The independently configured `frontend/` counterpart is also retained, with its own reference-video assets. Both use Vite, React and TypeScript.

From either frontend directory, install the locked dependencies with `npm ci`, then run `npm run dev`. Validate with `npx tsc -p tsconfig.app.json --noEmit` and `npm run build`. The root playback tests run with `node tests/text-to-sign.test.cjs`.

The frontend defaults to `http://127.0.0.1:5001`. Override using `VITE_API_BASE_URL` if needed. The older `.env.example` specifies port 5000; do not copy that value unchanged when using the completed backend on port 5001.

Required backend capabilities:
- Existing `/health`, `/predict`, `/text` and `/action` contracts for camera recognition, generated text, keyboard/cursor actions and backend-owned TTS.
- `POST /predict_word` for word recognition.
- `GET /supported_signs`: success and dictionary entries containing phrase, sign and has_avatar_animation. The completed backend exposes 17 playable signs.
- `POST /text_to_sign` with `{text}`: ordered token_details with input, sign and playable/unavailable/unsupported status. Preserve multiword matching, repetitions and input order.
- `GET /avatar_sign?sign=SIGN_NAME&animation=true`: success, sign, frames, fps, canvas_size, animation_frames (JPEG data URLs), and final_frame_hold_ms. Current responses contain 30 frames at 1280x720, 20 FPS and a 300ms final hold.
- CORS must allow the frontend origin.

This frontend-only commit intentionally does not supply backend updates, models or landmarks. The target branch's older backend does not provide word prediction or avatar endpoints; use the separately completed compatible backend to run these features. No alphabet animation fallback is included.

Frontend playback defaults to 0.5x, with 0.75x and 1x options, fixed final hold, cancellation handling and bounded caching. Reference videos are served from `/reference-videos/` in each frontend's public directory. These are vocabulary examples, not avatar playback inputs.

All 15 acceptance tests were reported passed by the project owner before publication. Automated checks do not replace browser acceptance testing. Known greeting landmark hand-detection gaps remain unchanged.

## Stable branch update
This stable branch includes the compatible integrated backend, models and landmarks. The earlier frontend-only branch warning above describes the parent commit, not this stable snapshot. Follow STABLE_SETUP.md for current setup instructions and requirements-runtime.txt for integrated runtime dependencies.
