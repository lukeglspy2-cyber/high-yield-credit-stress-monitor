# Part 8 — Automated daily refresh and hosted dashboard

This additive update keeps LGCSI v1.0 and the local Part 7 refresh unchanged. It adds a **private** GitHub Actions scheduler and hosted Streamlit entry point. The workflow fetches current source observations independently of your computer, validates the index, and uploads a private snapshot artifact. Streamlit reads that artifact on visits or interactions, with a five-minute cache. A browser left idle is not a real-time ticker.

## 1. Save and install locally

Back up the existing project directory first. Extract this ZIP into the existing `high-yield-credit-stress-monitor` folder (the directory containing `part1.py`). Replace `credit_dashboard.py` and `requirements.txt` with these versions after preserving any personal edits. Copy the `.github` folder too. Append these lines to your existing `.gitignore` (do not replace it):

```
refresh_state/
cloud_research/
cloud_publish/
.streamlit/secrets.toml
.pytest_cache/
```

Keep the existing `data/raw/`, `data/processed/` and `outputs/` exclusions. Do not commit vendor data, local notebook outputs containing restricted data, credentials or generated archives. If already tracked, ignoring files does not remove them from Git history. Keep the repository private during setup.

Open Anaconda Prompt and run these commands separately:

```bat
conda activate finance
cd /d "%USERPROFILE%\OneDrive\Documents\Python\High_Yield_Credit_Part1\high-yield-credit-stress-monitor"
python -m pip install -r requirements.txt
python -m pytest -q
python -m streamlit run credit_dashboard.py --server.port 8503 --server.address 127.0.0.1
```

The existing local dashboard should still load your 83.64 snapshot (or a newer snapshot if refreshed). No need to rerun Parts 1–5.

## 2. Publish code to the existing PRIVATE GitHub repository

Upload the Python source files from Parts 1–8, test files, requirements files, README files and `.gitignore`. Ensure `.github/workflows/lgcsi_refresh.yml` is committed on `main` (GitHub web upload may omit dot folders; create that path via Add file > Create new file if necessary). Inspect staged files before committing. Do not upload the local data or notebook outputs. The workflow intentionally skips public repositories.

Open repository > Actions > LGCSI daily refresh (private) > Run workflow. Choose `main`. First run rebuilds historical research automatically. Inspect the logs and confirm the run has a green check and an artifact called `lgcsi-validated-snapshot`. The weekday triggers are 4:35 PM and 8:17 PM Pacific time; the later attempt allows for credit data publication delays. Scheduled runs can be delayed or skipped; source releases and provider access are not guaranteed. GitHub plan quotas apply. Subsequent runs restore the previous successful artifact, check for regressing source dates, refresh the index and scenario inputs, and preserve the historical Part 4/5 research unless you choose `rebuild_research` manually. Artifacts expire after 30 days; this is a rolling archive, not a permanent vintage database. If every artifact expires, the next run starts without a prior comparison. A failed run does not overwrite the last successful artifact.

## 3. Deploy the private hosted dashboard

Create a GitHub fine-grained personal access token at GitHub Settings > Developer settings > Personal access tokens > Fine-grained tokens. Restrict it to the existing private `high-yield-credit-stress-monitor` repository, with **Actions: Read-only** (metadata read is implicit). Set an expiry and renew before expiration. Do not paste the token into a notebook, chat, terminal command or GitHub file.

In Streamlit Community Cloud deploy from the existing private repository, branch `main`, main file path `cloud_dashboard.py`. In Advanced settings (or app Settings > Secrets), set:

```toml
LGCSI_CLOUD_REPO = "lukeglspy2-cyber/high-yield-credit-stress-monitor"
LGCSI_CLOUD_TOKEN = "YOUR_FINE_GRAINED_TOKEN"
```

Select private app visibility and restrict viewers during testing. The app retrieves the latest successful snapshot; if a later job failed it shows a warning. A failed download can fall back only to a previously validated snapshot in the current browser session; on a cold start without an accessible valid artifact, it reports an error rather than displaying made-up data. The five-minute cache is not a scheduler; GitHub is the scheduler. Community Cloud can hibernate. A private GitHub repository and token protect the stored artifact, not the values a public app displays.

## 4. Acceptance checklist

- Local dashboard still matches the previous local snapshot.
- All unit tests pass; manual GitHub Actions run succeeds with real providers.
- Hosted app loads all six tabs; index and HYG reference dates match workflow logs.
- Historical research tab has data and its own input date; scenario controls remain responsive.
- Next scheduled run succeeds without the laptop or browser running; check the timestamp and actual observation dates, even if the same score persists due to data delays.
- Test a failed fetch on a test branch or use offline tests, never delete the last production artifact for a test.
- Confirm no secrets or restricted data were committed. Provider terms may restrict server-side storage, data access or display; verify authorization before hosted use or public redistribution. Publish a separate code-only public repository for recruiters, or enable a public app only when the relevant display rights are established. A public demonstration can use separately licensed data or explicitly fictional inputs; no fictional input is included in this package.

## Verification scope

Part 8 transport tests use synthetic fixtures only. The local Part 6/7 tests and Part 8 tests pass in the build environment. GitHub credentials, live providers, workflow execution and hosted Streamlit UI must be verified on your account. No changes to LGCSI formula, weights, scenario duration assumptions or predictive validation conclusion. The schedule has not been registered and the app has not been deployed by this package.
