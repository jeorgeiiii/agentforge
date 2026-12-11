# Medical Office demo (synthetic data)

Eight agents of a virtual medical office running on Hephaestus over invented patients. Nothing here is real
patient data, and the cases have not been reviewed by a clinician. The story is in `medical_office/story.md`.

## Run it on your Mac

1. Start Hephaestus as usual, with `APP_ENV=development` and `FHIR_ALLOW_PRIVATE_HOSTS=true` in `.env` - the API
   and the worker must both see them. The switch only reaches this machine (localhost / 127.0.0.1) or hosts you list
   in `FHIR_DEV_HOSTS`, and the worker refuses to start with it unless APP_ENV is development or test.
2. Create the data and start the synthetic EHR (keep this terminal open):

       python -m demo.medical_office.data .devkit/demo-data
       export FHIR_SIM_ADMIN_TOKEN=$(openssl rand -hex 16) FHIR_SIM_READ_TOKEN=$(openssl rand -hex 16)
       python -m demo.fhir_sim.app --bundle .devkit/demo-data/fhir_bundle.json --port 8090

3. Put your Claude key in `.devkit/secrets/claude.env` (one line: `ANTHROPIC_API_KEY=...`; git-ignored).
4. In a second terminal (same two FHIR_SIM_* values exported), make a workspace just for the demo, then:

       DEMO_PASSWORD=... python -m demo.medical_office.setup --email you@aavya.com --workspace <id> --model rehearsal

   `--model final` uses the stronger model for the recording. Running setup again updates, never duplicates.
5. Before every run-through: `python -m demo.medical_office.reset --email you@aavya.com --workspace <id>`
   (seed data dated today, open tasks cancelled, waiting approvals rejected, EHR reset; run history is kept).

## Record the video

    DEMO_PYTHON=<python with apps/api + apps/worker installed> PG_BIN=<postgres bin dir> \
    PLAYWRIGHT_MODULE=<path to node_modules/playwright> [PG_LIB=<postgres lib dir if needed>] bash demo/video/run_chapters.sh rehearsal seed title morning
    ... more chapters with `keep` instead of `seed` ...
    bash demo/video/build.sh ~/mo-video/clips demo/video/out/medical-office-demo.mp4

`run_chapters.sh` starts PostgreSQL, the whole stack in one process (API, worker on Temporal's test server, the
synthetic EHR) and the web app (`apps/web/.next-build`), records the chapters and stops everything. Use `stub`
instead of `rehearsal`/`final` for a pipeline check without a key (the AI's words are then scripted placeholders -
set `PREVIEW=1` so the title card says so). The demo login is made once and kept in `~/mo-video/login.json`.
