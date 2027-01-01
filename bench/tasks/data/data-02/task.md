`events.json` in the working directory holds a JSON list of event objects, each with the keys `id`, `service`, `status` and `duration_ms`. An event is an error when its `status` is 400 or greater.

Write `error_counts.csv` with the header line `service,errors`, followed by one line per service that appears in `events.json`: the service name and the number of its error events as a plain decimal integer. Include services with zero errors, and sort the lines by service name in ascending alphabetical order. Use commas with no spaces around them.

Do not change `events.json`. Only `error_counts.csv` is checked.
