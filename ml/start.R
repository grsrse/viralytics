stopifnot(file.exists("VIRALYTICS.Rproj"))
if (tolower(normalizePath(".", winslash = "/")) == "d:/kse/team" &&
    dir.exists("../.local/lib")) .libPaths(c("../.local/lib", .libPaths()))
versions <- read.csv("ml/versions.csv")
versions$current <- vapply(versions$package, function(p) {
  if (!requireNamespace(p, quietly = TRUE)) return("missing")
  as.character(packageVersion(p))
}, character(1))
print(versions, row.names = FALSE)
if (any(versions$current != versions$version)) message("Check version differences above.")
