# Q-DendriTwin API.
#
# Build context is the REPOSITORY ROOT, not `backend/`. `app/config.py` resolves
# REPO_ROOT as `parents[2]` of itself and reads `experiments/results` from
# there -- the recorded QKD and conformer results the API serves are checked-in
# evidence, not user data (ADR-0003), so they belong in the image. Building from
# `backend/` would put them out of reach and every figure endpoint would 404.
#
#   docker build -t qdt-api .
#   docker run -p 8000:8000 qdt-api            # the trained models
#   docker run -p 8000:8000 -e QDT_ADAPTERS=fake qdt-api   # labelled fixtures
#
# Python 3.11 is not a preference: 3.14 has no wheels for onnxruntime or the
# rest of the scientific stack (backend/requirements.txt).
FROM python:3.11-slim

# curl is for the container healthcheck below; nothing at runtime needs it.
RUN apt-get update \
    && apt-get install --no-install-recommends -y curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Dependencies first, so a code change does not re-download onnxruntime.
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt

COPY backend/ backend/
COPY experiments/results/ experiments/results/

# Model artefacts, if the repository carries them. The segmenter and the rule
# engine total about 3 MB (unet_busi_v1.onnx is 480 KB), so they fit an image
# comfortably -- ADR-0003 keeps them off `C:` for disk reasons, and says
# explicitly that paths are configuration so another machine can relocate them.
#
# `backend/models/` always exists and always holds at least its README, so this
# The trained segmenter, its sidecar and the classifier -- 496 KB, committed to
# the repository, so this COPY always has something real to take and the image
# can serve the model rather than fixtures. If the directory is ever reduced to
# its README, the image still builds and the API must then run with
# QDT_ADAPTERS=fake, whose output is labelled SYNTHETIC in every response and
# badged in the interface. See that README for what each artefact is.
COPY backend/models/ /models/

# The commit this image was built from. `.dockerignore` excludes `.git`, so the
# running container cannot work it out for itself, and `/api/health` plus every
# run record would report "unknown" -- results that cannot name the code that
# produced them. Pass it at build time:
#
#     docker build --build-arg GIT_SHA=$(git rev-parse HEAD) -t qdt-api .
#
# Left empty the image still builds and still runs; it just admits the gap.
# Render needs no build argument: it sets RENDER_GIT_COMMIT at runtime, which
# `app/config.py` reads as the second source.
ARG GIT_SHA=""

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    QDT_HOST=0.0.0.0 \
    QDT_PORT=8000 \
    QDT_DATA_ROOT=/data \
    QDT_MODEL_DIR=/models \
    QDT_ADAPTERS=real \
    QDT_GIT_SHA=$GIT_SHA

# `/data` holds the SQLite file, uploaded scans, predicted masks and cached
# meshes. The twin endpoint reads back a mask that `diagnostics/analyse` wrote
# on an EARLIER request, so this directory must survive between requests. On a
# single long-lived container it does. On a serverless platform it does not,
# which is why this image exists rather than a Vercel function.
RUN mkdir -p /data
VOLUME ["/data"]

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD curl -fsS http://127.0.0.1:${QDT_PORT}/api/health || exit 1

WORKDIR /app/backend

# Hosts inject the port they want; honour it, and fall back to QDT_PORT.
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-${QDT_PORT:-8000}}"]
