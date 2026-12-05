# Loading necessary packages
library(tidyverse)

# Loading the Chicago NOAA stations
noaa_stations <- read_csv("noaa_stations.csv")

# Dropping unneeded variables
noaa_stations <- noaa_stations %>%
  select(-c(id, start_date, end_date, tmax_noaa, tmin_noaa))

# Restricting to only the Midway NOAA station
midway <- noaa_stations %>%
  filter(name == "CHICAGO MIDWAY AIRPORT, IL US")
rm(noaa_stations)

# Deduplicating MIDWAY
midway <- distinct(midway)

# Adding an id variable
midway <- midway %>%
  mutate(id = row_number())

# Adding start_date and end_date variables for July 13, 1995
midway <- midway %>%
  mutate(start_date = as_date("1995-07-13"),
         end_date = as_date("1995-07-13"))

# Reordering the variables
midway <- midway %>%
  relocate(id, station, name, lat, lon, start_date, end_date)

# Writing the prepped Midway data out
write_csv(midway, "midway.csv")