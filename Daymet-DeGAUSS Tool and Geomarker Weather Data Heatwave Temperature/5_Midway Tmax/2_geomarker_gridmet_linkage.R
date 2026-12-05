# Loading necessary packages
library(tidyverse)
library(geomarker)
library(dht)

# Importing the Midway dataset
midway <- read_csv("midway.csv")

# Dropping the ID variable
midway <- midway %>%
  select(-id)

# Expanding the dates between start_date and end_date
midway$start_date <- check_dates(midway$start_date, allow_missing = TRUE)
midway$end_date <- check_dates(midway$end_date, allow_missing = TRUE)
midway <- expand_dates(midway, by = "day") %>%
  select(-c(start_date, end_date))

# Creating a full-resolution S2 cell column, from lat and lon
midway$s2_cell <- s2::as_s2_cell(s2::s2_lnglat(midway$lon, midway$lat))
midway <- midway %>%
  select(-c(lat, lon))

# Transposing dates into a list
midway <- midway %>%
  group_by(name) %>%
  mutate(var = row_number()) %>%
  ungroup()
midway_wide <- midway %>%
  group_by(name) %>%
  pivot_wider(names_from = var, names_prefix = "date_", values_from = date) %>%
  ungroup()
midway_wide <- midway_wide %>%
  rowwise() %>%
  mutate(dates = list(c_across(starts_with("date_")))) %>%
  ungroup()
midway_wide <- midway_wide %>%
  select(name, s2_cell, dates)
midway_wide <- midway_wide %>%
  mutate(dates = map(dates, ~ .x[!is.na(.x)]))

# Creating an s2_cell_dates vector
midway_s2cd <- as_s2cd(midway_wide)
rm(midway_wide)

# Linking in gridMET surface temperature data
midway_gridmet_tmmx <- get_gridmet_data(midway_s2cd, gridmet_var = "tmmx")
rm(midway_s2cd)

# Transposing the gridMET surface temperature data
for (i in 1:length(midway_gridmet_tmmx)) {
  midway_gridmet_df <- as.data.frame(midway_gridmet_tmmx[i])
  midway_gridmet_df <- as.data.frame(t(midway_gridmet_df))
  midway_gridmet_df <- rownames_to_column(midway_gridmet_df, var = "s2_cell")
  midway_gridmet_df <- midway_gridmet_df %>%
    rename_with(~ gsub("^V", "gridmet_tmmx", .x))
  assign(paste0("gridmet_tmmx_", i), midway_gridmet_df)
}
rm(midway_gridmet_df, i, midway_gridmet_tmmx)

# Processing the gridMET surface temperature data for a merge with the Midway dataset
midway_gridmet_tmmx <- bind_rows(mget(ls(pattern = "^gridmet_tmmx_")))
rm(list = ls(pattern = "^gridmet_tmmx_[0-9]"))
midway_gridmet_tmmx$s2_cell <- str_remove_all(midway_gridmet_tmmx$s2_cell, "^X")
midway_gridmet_tmmx <- midway_gridmet_tmmx %>%
  pivot_longer(
    cols = starts_with("gridmet_tmmx"),
    names_to = "var",
    values_to = "gridmet_tmmx")
midway_gridmet_tmmx$var <- str_remove_all(midway_gridmet_tmmx$var, "gridmet_tmmx")
midway_gridmet_tmmx$var <- as.integer(midway_gridmet_tmmx$var)
midway_gridmet_tmmx <- midway_gridmet_tmmx %>%
  filter(!is.na(gridmet_tmmx))

# Merging the gridMET temperature data with the Midway dataset
midway$s2_cell <- as.character(midway$s2_cell)
midway_gridmet <- midway %>%
  inner_join(midway_gridmet_tmmx, by = c("s2_cell", "var"))
rm(midway, midway_gridmet_tmmx)
midway_gridmet <- midway_gridmet %>%
  select(-c(s2_cell, var))
midway_gridmet <- midway_gridmet %>%
  rename(tmax_gridmet = gridmet_tmmx)

# Writing the linked gridMET temperature data out
write_csv(midway_gridmet, "midway_gridmet.csv")