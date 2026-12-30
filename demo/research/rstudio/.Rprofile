options(
  tidyverse.quiet = TRUE,
  defaultPackages = c(getOption("defaultPackages"), "tidyverse", "bigrquery")
)

bigquery_login <- function() {
  bigrquery::bq_auth(token = httr::oauth2.0_token(
    httr::oauth_endpoints("google"),
    httr::oauth_app("demo", "demo", "demo"),
    credentials = list(access_token = readLines("/run/gcp/token")),
    cache = FALSE
  ))
}

read_bigquery <- function(sql) {
  bigquery_login()
  bigrquery::bq_project_query(Sys.getenv("GCP_PROJECT_ID"), sql) |>
    bigrquery::bq_table_download()
}

write_bigquery <- function(data, table) {
  bigquery_login()
  bigrquery::bq_table_upload(
    paste0(Sys.getenv("GCP_PROJECT_ID"), ".", table), data,
    fields = bigrquery::as_bq_fields(data),
    create_disposition = "CREATE_NEVER", write_disposition = "WRITE_TRUNCATE"
  )
  message(nrow(data), " rows written to ", table)
}

setHook("rstudio.sessionInit", function(newSession) {
  rstudioapi::navigateToFile("~/share_result.R")
  rstudioapi::navigateToFile("~/project_budget_check.R")
}, action = "append")
