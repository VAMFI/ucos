# Publish the documentation on GitHub

This package is a **documentation overlay**, not a repository release or a live deployed service. Extract it and review all files. Preserve any existing README, docs, license and history; merge deliberately instead of replacing them blindly.

1. Copy `README.md`, `docs/`, `CONTRIBUTING.md`, `SECURITY.md`, `PUBLISHING.md`, and `scripts/` into the chosen repository after reviewing the diff. The canonical protocol is under `docs/protocol/`; preserve its original checksum.
2. Choose a license, verify distribution rights, review public artifacts, and configure a private vulnerability channel. Do not publish raw experiment logs or personal configuration.
3. From the repo root run:

   ```sh
   python3 scripts/check_docs.py
   python3 -m http.server 8000 --bind 127.0.0.1 --directory docs
   ```

   Open http://127.0.0.1:8000/ (stop the server with Ctrl+C). You can also open `docs/index.html` directly.
4. After you have reviewed and committed the documentation, push the chosen branch using your usual repository workflow.
5. In GitHub repository **Settings → Pages**, choose **Deploy from a branch**, your intended branch (e.g. main), and the **/docs** folder. Save. The supplied `.nojekyll` file requests plain static serving. GitHub Pages availability depends on your repository/plan and permissions.
6. After the deployment completes, inspect the site and add its actual public URL to README. Avoid inventing a repository or project URL before it exists.

Official guide: [Configure a GitHub Pages publishing source](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site). GitHub Pages may be public even if a repository is private. Do not publish until reviewed.

The interactive exercises run entirely in the browser. No account connection, analytics, inference, or configuration-writing is included.
