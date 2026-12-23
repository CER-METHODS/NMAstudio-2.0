# R packages used by NMAstudio (R_Codes/all_R_functions.R). Run once on a new installation: Rscript init.R
#
# netmeta is kept at version 3.7-0 (the version of the server): CRAN now has 3.9-0, which changes some results and
# needs BigDataStatMeth and Rhdf5lib (Bioconductor, compiled on Linux); see docs/SERVER_UPDATE_NETMETA.md for the
# update when it is decided.

repos <- "https://cloud.r-project.org"
NETMETA_VERSION <- "3.7-0"

install_if_missing <- function(p) {
  if (!requireNamespace(p, quietly = TRUE)) install.packages(p, repos = repos)
}

# CRAN packages (digest: keys of the model cache in all_R_functions.R; brglm2: penalised likelihood,
# netmetabin(method = "LRP"), which stops without it)
invisible(sapply(c("meta", "metafor", "dplyr", "tidyverse", "digest", "brglm2"), install_if_missing))

# netmeta at the version above, from the CRAN archive (install.packages() would install the latest)
if (!requireNamespace("netmeta", quietly = TRUE) ||
    packageVersion("netmeta") != package_version(NETMETA_VERSION)) {
  install.packages(paste0("https://cran.r-project.org/src/contrib/Archive/netmeta/netmeta_", NETMETA_VERSION, ".tar.gz"),
                   repos = NULL, type = "source")
}
cat("netmeta", as.character(packageVersion("netmeta")), "\n")
