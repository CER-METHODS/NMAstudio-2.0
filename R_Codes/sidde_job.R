# Node-splitting by SIDDE in its own R process (started by tools/sidde_jobs.py), so that the R session of the app,
# shared by every user, is not blocked: SIDDE refits the model for every design and can take very long.
#
#   Rscript R_Codes/sidde_job.R <job directory> <app directory>
#
# The job directory holds data.csv (the data of the analysis) and job.json ({"i": outcome index (0-based),
# "opts": options of the outcome, "mode": "sidde" | "backcalc", "limit": seconds}). The tables are written to
# netsplit.csv and netsplit_all.csv (as league_rank_new returns them), then "done" to the file status; on an error,
# "error" and the message.

args <- commandArgs(trailingOnly = TRUE)
job_dir <- args[1]
app_dir <- args[2]

status <- function(txt) writeLines(txt, file.path(job_dir, "status"))

tryCatch({
  suppressMessages(source(file.path(app_dir, "R_Codes", "all_R_functions.R")))
  cfg <- jsonlite::fromJSON(file.path(job_dir, "job.json"), simplifyVector = TRUE)
  first <- read.csv(file.path(job_dir, "data.csv"), nrows = 1, check.names = FALSE)
  text_cols <- intersect(names(first), c("studlab", "treat1", "treat2", "treat", "study_name"))
  cls <- setNames(rep("character", length(text_cols)), text_cols)
  dat <- read.csv(file.path(job_dir, "data.csv"), check.names = FALSE, stringsAsFactors = FALSE,
                  na.strings = c("", "NA"), colClasses = cls)
  i <- as.integer(cfg$i)
  opts <- lapply(cfg$opts, as.character)
  opts$split_defer <- NULL
  fit <- lt_fit(dat, i, opts)
  nma <- fit$nma
  if (identical(cfg$mode, "backcalc")) {
    sp <- list(ne = netsplit(nma, method = "Back-calculation"), method = as.character(cfg$method))
  } else {
    t0 <- Sys.time()
    ne <- tryCatch({
      setTimeLimit(elapsed = as.numeric(cfg$limit), transient = TRUE)
      netsplit(nma, method = "SIDDE")
    }, error = function(e) e)
    setTimeLimit(elapsed = Inf)
    secs <- as.numeric(difftime(Sys.time(), t0, units = "secs"))
    cat(sprintf("SIDDE: %.0f seconds (netmeta %s)\n", secs, as.character(packageVersion("netmeta"))))
    if (inherits(ne, "error")) {
      # only the time limit is a timeout; any other error (e.g. an older netmeta without SIDDE) is reported as such
      if (grepl("time limit", conditionMessage(ne), fixed = TRUE) || secs >= as.numeric(cfg$limit) - 5) {
        status("timeout")
      } else {
        status(paste("error", conditionMessage(ne)))
      }
      quit(save = "no", status = 0)
    }
    sp <- list(ne = ne, method = "SIDDE")
  }
  st <- split_tables(nma, sp, fit$sm)
  write.csv(st[[1]], file.path(job_dir, "netsplit.csv"), row.names = FALSE)
  write.csv(st[[2]], file.path(job_dir, "netsplit_all.csv"), row.names = FALSE)
  status("done")
}, error = function(e) {
  status(paste("error", conditionMessage(e)))
})
