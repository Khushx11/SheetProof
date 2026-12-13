# Vercel build

Deploy the repository root with the FastAPI preset. To reproduce a standalone build, run `sh hosting/stage.sh` and deploy the printed directory as a FastAPI project. The patch keeps browser persistence separate from the desktop SQLite workflow. No database credentials are needed.

Use fictional sheets only. Each request uses a temporary directory. Browser Cache Storage retains scans and reviews, and local storage tracks session metadata. Export before clearing site data. This demo trusts browser-provided reports and is unsuitable for authoritative inventory records.

On a Vercel preview's unique deployment hostname, GET /check exercises sample extraction, one approval and both export formats. Expect six rows, three approved units and HTTP 200 for each export.
