# Deployment

## Recommended: one service on Render

The backend needs a persistent disk (ChromaDB, SQLite, uploads) and holds conversation memory in process, so it runs as a long-lived service. It cannot run on serverless platforms such as Vercel functions. The Docker image builds the React app and serves it from the same Flask service, so there is one URL, no cross-origin setup, and the microphone works because Render serves HTTPS.

### Steps
1. Push the repository to GitHub.
2. In Render choose **New, Blueprint**, select the repository. Render reads `render.yaml`.
3. Set `GROQ_API_KEY` when prompted. `ADMIN_TOKEN` is generated; read it under **Environment**.
4. Deploy. The first build downloads the embedding model into the image (several minutes).
5. Open the service URL. With `SEED_SAMPLE_DOCS=true` the three sample domains load on the first start; wait until `/api/health` shows `"seeding": false`.
6. Open **Analytics** and enter the admin token. Run `python demo_traffic.py https://<service>.onrender.com` to fill the dashboard.

### Sizing
| Plan | Suitable for |
|---|---|
| Standard (2 GB) | Recommended. The image runs ChromaDB and an ONNX embedding model |
| Starter (512 MB) | May run out of memory during ingestion. Persistent disks need a paid plan |
| Free | No persistent disk and spins down when idle; data is lost on restart. Acceptable only for a throwaway demo with `SEED_SAMPLE_DOCS=true` |

### Production checklist
- `ADMIN_TOKEN` is set (uploads, removal and analytics are open when it is empty).
- `GROQ_API_KEY` is set (`/api/health` reports `llm_configured: true`).
- The disk is mounted at `/var/data` (`RAG_DATA_DIR`).
- Keep `--workers 1` (set in the Dockerfile); scale with threads or a larger plan.
- Health check path is `/api/health`.
- Back up the disk (Render snapshots) if analytics history matters.

## Alternative: frontend on Vercel, API on Render

Use this only if you want Vercel hosting for the interface.

1. Deploy the API on Render as above. Set `CORS_ORIGINS=https://<your-app>.vercel.app`.
2. In Vercel import the repository with **Root Directory** `frontend`, framework Vite, build command `npm run build`, output directory `dist`.
3. Add the environment variable `VITE_API_URL=https://<service>.onrender.com`, then redeploy.

The admin token is entered in the interface and kept in the browser session only.

## Hugging Face Spaces (free)

A Docker Space runs the same image with 16 GB of memory on the free tier. Storage is not persistent: uploaded documents and analytics are cleared when the Space restarts, and the sample documents are loaded again on start.

1. Create a Space at huggingface.co/new-space. Choose **Docker** (Blank) and **Public** or **Private**.
2. Under **Settings → Variables and secrets** add the secrets `GROQ_API_KEY` and `ADMIN_TOKEN`, and the variable `SEED_SAMPLE_DOCS` with the value `true`.
3. Create a write access token at huggingface.co/settings/tokens.
4. Clone the Space, copy the project into it and add the Space header to `README.md`:

```
---
title: Voice RAG Assistant
emoji: 📚
colorFrom: blue
colorTo: indigo
sdk: docker
app_port: 10000
pinned: false
---
```

5. Commit and push. Git asks for the username and the token as the password. The build takes several minutes.
6. Open the direct address `https://<user>-<space>.hf.space`. The microphone does not work inside the embedded Space page, so use the direct address for voice.

## Other hosts

Any host that runs a Docker container with a persistent volume works (Fly.io, Railway, a VM). Set `PORT`, mount a volume at `/var/data`, and pass the same environment variables. Hugging Face Spaces (Docker) offers more memory on the free tier, but storage is not persistent without a paid volume; use `SEED_SAMPLE_DOCS=true`.

## Operations

| Task | How |
|---|---|
| Add documents | Library panel, or `POST /api/upload` with the admin token |
| Change retrieval settings | Environment variables, then redeploy. Chunk settings apply to newly uploaded documents; re-upload to re-index |
| Rotate the admin token | Change `ADMIN_TOKEN` in Render and redeploy |
| Reset analytics | Analytics, **Reset analytics data** |
| Check health | `GET /api/health` |
