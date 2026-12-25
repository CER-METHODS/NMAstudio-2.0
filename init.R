# R packages used by NMAstudio (R_Codes/all_R_functions.R). Run once on a new installation: Rscript init.R
#
# netmeta 3.9-0 or later (checked with 3.9-0). It needs BigDataStatMeth, which needs Rhdf5lib: Rhdf5lib is on
# Bioconductor, not CRAN, so it is installed first with BiocManager. On Linux both are compiled: they need C/C++
# compilers, cmake and the curl development library (RCurl); MAKEFLAGS=-j4 Rscript init.R uses 4 cores.

repos <- "https://cloud.r-project.org"
NETMETA_MIN <- "3.9-0"

install_if_missing <- function(p) {
  if (!requireNamespace(p, quietly = TRUE)) install.packages(p, repos = repos)
}

# Rhdf5lib from Bioconductor (for BigDataStatMeth, needed by netmeta); update = FALSE: the other packages stay as they are
if (!requireNamespace("Rhdf5lib", quietly = TRUE)) {
  install_if_missing("BiocManager")
  BiocManager::install("Rhdf5lib", update = FALSE, ask = FALSE)
}

# CRAN packages (digest: keys of the model cache in all_R_functions.R; brglm2: penalised likelihood,
# netmetabin(method = "LRP"), which stops without it)
invisible(sapply(c("meta", "metafor", "dplyr", "tidyverse", "digest", "brglm2", "BigDataStatMeth"), install_if_missing))

# netmeta at least the version above (its dependency meta >= 9.0 is updated with it if needed)
if (!requireNamespace("netmeta", quietly = TRUE) || packageVersion("netmeta") < package_version(NETMETA_MIN)) {
  if (requireNamespace("meta", quietly = TRUE) && packageVersion("meta") < "9.0-0") install.packages("meta", repos = repos)
  install.packages("netmeta", repos = repos)
}
cat("netmeta", as.character(packageVersion("netmeta")), "\n")
