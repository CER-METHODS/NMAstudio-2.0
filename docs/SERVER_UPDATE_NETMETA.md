# Updating netmeta to 3.9 on the NREC server

> **Status (24 December 2026): decided.** The whole app was tested with netmeta 3.9-0 (analysis, binary methods,
> Results, CINeMA, NMA-KIT, imported results). `init.R` now installs netmeta 3.9-0 or later, with Rhdf5lib
> (Bioconductor) and BigDataStatMeth.
>
> **The NREC server differs from the generic steps below:** the app runs as the systemd service `nmaapp`
> (gunicorn), and R comes from the conda environment `nma`, whose packages are installed from R. There:
>
> 1. Rhdf5lib: done (BiocManager).
> 2. `MAKEFLAGS=-j4 /home/cloud-user/miniconda3/envs/nma/bin/Rscript -e 'install.packages(c("BigDataStatMeth", "netmeta"), repos = "https://cloud.r-project.org")'`
>    (with meta first if it is older than 9.0).
> 3. `sudo systemctl restart nmaapp`, when no one is using the app.

netmeta 3.9 fixes results that NMAstudio reports:

- REML τ² no longer depends on the reference treatment.
- t-distribution intervals are applied in node-splitting and league tables.
- SUCRA and rankograms account for covariances in the simulations.

It needs a new package, **BigDataStatMeth**. That package depends on **Rhdf5lib**, which comes from Bioconductor, not CRAN, and both are compiled on Linux.

These steps install the new packages next to the current ones and check them with a second copy of the app first, so the running app is not affected until the last step.

Tested on macOS with R 4.6.1:

- **Installation:** about 59 MB of disk.
- **Running:** about 30 MB more memory per R process.
- **Speed:** the demo analysis ran in 81 s instead of 115 s.

## What you need

- SSH access to the VM, and `sudo` for the system packages.
- **To find out first:**
  - where the app is installed (below: `/path/to/NMAstudio`);
  - which port the live app uses (below: `8080`);
  - how it is started (gunicorn, systemd service, …).
- A free port for the test copy (below: `8091`).

## 1. System packages (Ubuntu)

```bash
sudo apt-get update
sudo apt-get install -y build-essential cmake libcurl4-openssl-dev zlib1g-dev
```

Most of these are probably already there. They are only needed to compile packages.

## 2. Install the new packages into a separate folder

The live app keeps using the current packages.

```bash
mkdir -p ~/R-test-lib
export MAKEFLAGS=-j4        # compile with the 4 vCPUs
Rscript -e '
lib <- path.expand("~/R-test-lib")
.libPaths(c(lib, .libPaths()))
install.packages("BiocManager", lib = lib, repos = "https://cloud.r-project.org")
BiocManager::install("Rhdf5lib", lib = lib, update = FALSE, ask = FALSE)
install.packages(c("BigDataStatMeth", "netmeta", "digest"), lib = lib, repos = "https://cloud.r-project.org")
library(netmeta); cat("netmeta", as.character(packageVersion("netmeta")), "\n")'
```

This takes about 5–10 minutes. It should end with `netmeta 3.9.0`, or later.

## 3. Start a test copy of the app on another port

```bash
cd /path/to/NMAstudio
R_LIBS=~/R-test-lib PORT=8091 nohup venv/bin/python app.py > ~/nmastudio-test.log 2>&1 &
```

`R_LIBS` puts the test folder first, so only this copy uses netmeta 3.9. Open `http://<server>:8091` (or tunnel it with `ssh -L 8091:localhost:8091 …`) and check:

1. **Demo project:**
   - Results: forest plot, league table, ranking, consistency, funnel plot.
   - CINeMA evaluation: a few domains.
   - NMA-KIT.
2. **An uploaded dataset:** Setup → Set up analysis → Run analysis (all steps ✓), then Results.
3. **Import existing results** with one of the example files.

There should be no `Traceback` in the log:

```bash
grep -c Traceback ~/nmastudio-test.log
```

Then stop the test copy:

```bash
kill $(lsof -ti tcp:8091)
```

## 4. Switch the live app to netmeta 3.9

```bash
cd /path/to/NMAstudio
MAKEFLAGS=-j4 Rscript init.R     # installs Rhdf5lib, BigDataStatMeth and netmeta >= 3.9 into the main library
```

Then restart the live app the way it is normally restarted, for example `sudo systemctl restart <service>`, or stop and start gunicorn.

After the restart, CINeMA evaluations are computed again once: their cache keys include the netmeta version, so results of 3.7 and 3.9 are never mixed.

## If something goes wrong

- **Before step 4:** nothing has changed for the live app. Delete `~/R-test-lib`.
- **After step 4:** reinstall the previous netmeta into the main library and restart the app:

  ```r
  install.packages("https://cran.r-project.org/src/contrib/Archive/netmeta/netmeta_3.7-0.tar.gz", repos = NULL, type = "source")
  ```

  BigDataStatMeth and Rhdf5lib can stay installed; netmeta 3.7 does not use them.

## Results that change with 3.9

Most results are identical, apart from rounding. Checked with the demo dataset:

| | 3.7 → 3.9 |
|---|---|
| PASI90 estimates, league table, P-scores, global test, funnel, CINeMA contributions | identical |
| SAE τ² (REML) | 0.0012 → ~0; point estimates unchanged, intervals slightly narrower |
| PASI90 from arm-level data, random effects | first comparison OR 1.665 → 1.704 |
| Node-splitting with t intervals | wider intervals; p-values change by ≤ 0.003 |
| SUCRA / rankograms | SUCRA by ≤ 0.02; probabilities of single ranks by up to 0.19 |
