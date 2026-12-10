# Contributing to Weather Geek

Check the skill index and weather data catalog before starting. Extend an existing skill when its workflow fits. Add a skill when a distinct workflow needs its own inputs, steps, and checks. For a correction or a new route, include the provider, product, place, and UTC interval. [Skill index](README.md#agent-skills) · [Weather data catalog](references/weather-sources.md)

## Write or update a skill

1. Put each workflow in `skills/<name>/SKILL.md`. Use the directory name as the YAML `name` and write a `description` that explains what the skill does and when to use it. Use strings for keys and values under `metadata`.
2. Include the required inputs, steps, expected output, a worked example, and the limitations that affect the result. Keep essential references inside the skill folder and check that the main workflow is usable from an individual copy.
3. Add new skills to the README index. Keep source and product detail in the relevant skill reference or catalog. [Agent Skills specification](https://agentskills.io/specification)

## Add or verify a data source

Start with the original producer or network operator. Record the native site or collection ID, coverage, format, time interval, access requirements, and reuse terms where known. State whether the tested route returned metadata, display imagery, or numerical data.

Record the strongest check you completed for the exact product. A provider document, an endpoint response, a downloaded sample, and a decoded value each establish different facts. For a decode, include the sample or query, UTC time, value, units, a tolerance when needed, and a relevant quality flag or coverage check. If access fails, record the request, response, and any documented route still available. [Product verification status](references/product-verification-status.md)

## Verify and submit a change

- Check Markdown links and skill metadata. For data or code changes, replay the affected examples and report the inputs, dependency versions, and expected results.
- For toolkit changes, exercise the affected command and any format, missing-data, or coverage case changed by the patch. [CLI quick start](references/cli.md)
- In a pull request, summarize the changes, checks run, and any remaining coverage or access gaps. Keep credentials, local configuration, and downloaded weather files out of the commit. [Code of conduct](CODE_OF_CONDUCT.md)
