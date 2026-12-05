my first try at building a working data pipeline in databricks serverless used 2 api, might make it larger seems shallow didnt get to bringing value of the data i collect yet
 https://ssd-api.jpl.nasa.gov/cad.api  (near earth objects)
 https://ssd-api.jpl.nasa.gov/sbdb_query.api   (also including orbital elem and phisical characteristics)
 wrote the scrips
 tested locally with pytest, they kinda work
 in data bricks i made the job that runs the notebooks that call the api every 10 days(as tasks), stores in bronze, silver(data_cleaning,type_conversion,validation and deduplication) then gold for dunno the reason yet some visualisation that i didnt get to yet, i also combined them in the second gold  cad left join sbdb so i dont lose from cad but i get the extra stuff for matching.
 couldnt upload the job directly to github so i just copied the code and uploded the job as .yml file
