
# Render Deployment

This guide explains how to deploy the **Voice-Enabled Multi-Agent RAG Assistant** on [Render](https://render.com/) using Docker and a GitHub repository.

Render provides a free web service option that can run the application's Flask backend and frontend together in a Docker container. This is suitable for demonstrations and evaluation purposes.

## Prerequisites

Before deploying, ensure that you have:

- A Render account.
- The project pushed to a GitHub repository.
- A valid Groq API key.
- A `Dockerfile` in the root directory of the repository.

## Deployment Steps

### 1. Create a Web Service

1. Sign in to [Render](https://render.com/).
2. Connect your GitHub account and grant access to the `voice-rag-assistant` repository.
3. Select **New → Web Service**.
4. Choose the `voice-rag-assistant` repository.
5. Select the `main` branch.
6. Set the **Root Directory** to the repository root.

### 2. Configure the Deployment

Configure the following settings:

| Setting | Value |
|---|---|
| Runtime / Language | Docker |
| Branch | `main` |
| Root Directory | Leave empty |
| Instance Type | Free |
| Dockerfile Path | `./Dockerfile` |

Render automatically detects the Dockerfile in the repository root.

### 3. Configure Environment Variables

Under **Environment Variables**, add the following:

| Variable | Description |
|---|---|
| `GROQ_API_KEY` | API key used for Groq-powered language model requests. |
| `ADMIN_TOKEN` | Secret token required for administrative operations, including analytics and document uploads. |
| `SEED_SAMPLE_DOCS` | Set to `true` to load the sample documents during startup. |

Do not commit API keys, passwords, or other secrets to the GitHub repository.

### 4. Configure Health Check

Under **Advanced Settings**, configure the health check path:

```text
/api/health
```

This endpoint allows Render to check the health of the deployed application.

### 5. Deploy the Application

1. Review the configuration.
2. Select **Create Web Service**.
3. Open the **Logs** tab to monitor the Docker build and application startup.
4. Wait until Render reports that the service is live.
5. Open the generated `onrender.com` URL to access the application.

The initial deployment may take several minutes because Docker needs to build the application image and install its dependencies.

## Application Initialization

After deployment, the application initializes its backend services and loads the sample documents when `SEED_SAMPLE_DOCS=true` is configured.

The health endpoint can be accessed at:

```text
https://<your-render-service>.onrender.com/api/health
```

Use this endpoint to check the application's health and initialization status.

## Deployment Limitations

The free Render instance has resource and availability limitations that should be considered:

- **Cold starts:** The service may spin down after 15 minutes of inactivity. The first request after inactivity can take approximately a minute or longer to respond.
- **Non-persistent storage:** The free instance does not provide persistent disk storage. Uploaded documents and analytics data may be lost when the service restarts or redeploys.
- **Sample documents:** Sample documents are loaded again at startup when `SEED_SAMPLE_DOCS=true` is configured.
- **Memory constraints:** The free instance has limited memory. Loading embedding models and processing documents may cause memory-related failures.
- **Performance:** Initial requests and document processing may be slower because of the limited CPU and memory resources.

For production deployments, consider an instance with more memory and a persistent disk.

## Troubleshooting

| Issue | Possible Cause | Suggested Action |
|---|---|---|
| Docker build fails | Dependency installation or Docker configuration error | Check the deployment logs and verify the Dockerfile and dependencies. |
| Application fails to start | Missing environment variables or startup errors | Verify the configured environment variables and inspect the logs. |
| Application runs out of memory | Embedding model or document processing exceeds available memory | Consider a higher-memory instance. |
| Documents are missing after restart | Free instances do not provide persistent storage | Enable sample document seeding or configure persistent storage on a suitable plan. |
| First request is slow | Service has spun down after inactivity | Open the application URL and allow the service to start. |
| Health check fails | Application is not responding at the configured endpoint | Verify that `/api/health` is available and the backend has started successfully. |

## Important Notes

- Do not use Render Static Sites for this project. The application requires a running Flask backend to handle API requests, document retrieval, and query processing.
- Keep API keys and administrative credentials in Render's environment variables.
- For live demonstrations, open the deployed application shortly before the session to allow the service to wake up.
- The free instance is intended for testing and demonstrations, not production workloads.
- Render's available plans, resource limits, and pricing may change. Check the [Render documentation](https://render.com/docs/free) for the latest details.

## Deployment URL

After a successful deployment, Render provides a public URL in the following format:

```text
https://<your-render-service>.onrender.com
```

Use this URL to access the deployed Voice RAG Assistant.
