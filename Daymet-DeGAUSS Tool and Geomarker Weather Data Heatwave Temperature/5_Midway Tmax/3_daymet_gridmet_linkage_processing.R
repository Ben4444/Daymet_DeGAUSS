# Loading the necessary packages
library(tidyverse)

# Importing the linked Daymet temperature data
daymet_data <- read_csv("midway_daymet.csv")

# Renaming the Daymet variable
daymet_data <- daymet_data %>%
  rename(tmax_daymet = tmax)

# Dropping unneeded variables
daymet_data <- daymet_data %>%
  select(-id)

# Importing the linked gridMET temperature data
gridmet_data <- read_csv("midway_gridmet.csv")

# Converting gridMET temperature from Kelvin to Celsius
gridmet_data <- gridmet_data %>%
  mutate(tmax_gridmet = tmax_gridmet - 273.15)

# Merging the linked Daymet data with the linked gridMET data
midway_daymet_gridmet <- inner_join(daymet_data, gridmet_data, by = c("station", "name", "date"))
rm(daymet_data, gridmet_data)

# Removing observations with any missing
midway_daymet_gridmet <- midway_daymet_gridmet[rowSums(is.na(midway_daymet_gridmet)) == 0, ]

# Rounding the temperature variables to the hundreths decimal place to allow for a fair comparison
midway_daymet_gridmet <- midway_daymet_gridmet %>%
  mutate_at(vars(tmax_daymet, tmax_gridmet), ~ round(., 2))

# Reordering the variables
midway_daymet_gridmet <- midway_daymet_gridmet %>%
  relocate(station, name, date, tmax_daymet, tmax_gridmet)

# Writing the results out as a CSV file
write_csv(midway_daymet_gridmet, "midway_daymet_gridmet.csv")