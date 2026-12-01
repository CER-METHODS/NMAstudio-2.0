# Example results of the demonstration dataset (db/psoriasis_long_complete.csv), made with netmeta outside
# NMAstudio: what a user would upload in "Import existing results" (pages/import_results.py).
# Usage: Rscript assets/templates/make_examples.R db/psoriasis_long_complete.csv assets/templates
suppressPackageStartupMessages(library(netmeta))
args <- commandArgs(trailingOnly = TRUE)
dat <- read.csv(args[1]); out <- args[2]
outcomes <- list(
  PASI90 = list(event = "rPASI90", n = "nPASI90", small = "undesirable"),  # higher response is better
  SAE    = list(event = "rSAE",    n = "nSAE",    small = "desirable")     # fewer serious adverse events is better
)
het <- list()
r4 <- function(x) round(x, 4)
for (o in names(outcomes)) {
  s <- outcomes[[o]]
  d <- dat[!is.na(dat[[s$event]]) & !is.na(dat[[s$n]]), ]
  pw <- pairwise(treat = treat, event = d[[s$event]], n = d[[s$n]], studlab = name, data = d, sm = "RR")
  nm <- netmeta(pw, common = FALSE, random = TRUE, small.values = s$small)
  ns <- netsplit(nm)
  tr <- sort(nm$trts)
  rows <- list()
  for (i in seq_along(tr)) for (j in seq_along(tr)) if (i < j) {
    a <- tr[i]; b <- tr[j]; comp <- paste(a, b, sep = ":")
    k <- match(comp, ns$comparison)
    flip <- is.na(k)
    if (flip) k <- match(paste(b, a, sep = ":"), ns$comparison)
    g <- function(x) { v <- x[k]; if (flip) -v else v }      # log scale, a vs b
    gl <- function(lo, up) if (flip) -up[k] else lo[k]
    gu <- function(lo, up) if (flip) -lo[k] else up[k]
    R <- ns$random; D <- ns$direct.random; I <- ns$indirect.random
    has_dir <- !is.na(D$TE[k])
    rows[[length(rows) + 1]] <- data.frame(
      treat1 = a, treat2 = b,
      nma = r4(exp(nm$TE.random[a, b])), nma_lci = r4(exp(nm$lower.random[a, b])), nma_uci = r4(exp(nm$upper.random[a, b])),
      direct = if (has_dir) r4(exp(g(D$TE))) else NA,
      direct_lci = if (has_dir) r4(exp(gl(D$lower, D$upper))) else NA,
      direct_uci = if (has_dir) r4(exp(gu(D$lower, D$upper))) else NA,
      indirect = if (!is.na(I$TE[k])) r4(exp(g(I$TE))) else NA,
      indirect_lci = if (!is.na(I$TE[k])) r4(exp(gl(I$lower, I$upper))) else NA,
      indirect_uci = if (!is.na(I$TE[k])) r4(exp(gu(I$lower, I$upper))) else NA,
      p_consistency = if (has_dir && !is.na(I$TE[k])) r4(ns$compare.random$p[k]) else NA,
      pi_lci = r4(exp(nm$lower.predict[a, b])), pi_uci = r4(exp(nm$upper.predict[a, b]))
    )
  }
  write.csv(do.call(rbind, rows), file.path(out, paste0("example_", o, "_effects.csv")), row.names = FALSE, na = "")
  ps <- netrank(nm, small.values = s$small)$ranking.random
  write.csv(data.frame(intervention = names(ps), pscore = r4(as.numeric(ps)))[order(names(ps)), ],
            file.path(out, paste0("example_", o, "_ranking.csv")), row.names = FALSE)
  dbt <- decomp.design(nm)$Q.inc.random
  het[[o]] <- data.frame(outcome = o, tau2 = r4(nm$tau2), Q = r4(dbt$Q), df = dbt$df, p = r4(dbt$pval))
}
write.csv(do.call(rbind, het), file.path(out, "example_heterogeneity_inconsistency.csv"), row.names = FALSE)
cat("done\n")
