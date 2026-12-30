library(tidyverse)

# Which research projects take the most hours compared to their grant?
result <- read_bigquery("
  SELECT project_name, SUM(hours) AS hours, ANY_VALUE(amount_eur) AS grant_eur,
         ROUND(ANY_VALUE(amount_eur) / SUM(hours)) AS eur_per_hour
  FROM project_hours.timesheets
  JOIN research_grants.grants USING (project_id)
  GROUP BY project_name
  ORDER BY eur_per_hour
")

print(result)

ggplot(result, aes(eur_per_hour, reorder(project_name, -eur_per_hour))) +
  geom_col() +
  labs(x = "Grant in euros per hour worked", y = NULL)
