# Log backends and field names

Each environment may sit on a different Kibana/Elasticsearch, with a **different log schema**.
The script knows nothing in advance: everything is read from `~/.dev-cli/.env` (`DEV_CLI_HOME` changes the folder).

## Choosing the backend by environment

`APP_LOGS_BACKENDS` maps environment → configuration block prefix. Default `staging:staging`:

| Environment | Configuration block |
|---|---|
| `staging` | `APP_LOGS_STAGING_*` |
| every other environment (`uat`, `production`, ...) | `APP_LOGS_*` |

A key missing in its own block is taken from the `APP_LOGS_*` block, and only then the default value. To
split off one more backend: `APP_LOGS_BACKENDS=staging:staging,production:prod` → production reads
`APP_LOGS_PROD_*`.

`APP_LOGS_ENV_ALIASES` (default `prod:production,stg:staging,uat:uat`) turns the name the user types
into the real environment name.

## Keys of a backend

| Key | Default | Meaning |
|---|---|---|
| `URL` | — | the root of Kibana (mode `kibana`) or of Elasticsearch (mode `elasticsearch`) |
| `INDEX` | — | index pattern, e.g. `app-logs-*`, `staging-*` |
| `USER`, `PASSWORD` | — | HTTP Basic; leave empty when the backend is open |
| `CA_BUNDLE` | — | PEM file of the internal CA, when the host uses a self-signed certificate |
| `MODE` | `kibana` | `kibana` = call through `/api/console/proxy`; `elasticsearch` = call `_search` directly |
| `INSTANCE_TEMPLATE` | `{env}-{service}` | how the instance value is built |
| `INSTANCE_MATCH` | `phrase` | `phrase` when the instance field is `text`, `term` when it is `keyword` |
| `FIELD_INSTANCE` | `kubernetes.labels.app_kubernetes_io/instance` | field that filters the service |
| `FIELD_LEVEL` | `level` | log level (`log.level` in the ECS schema) |
| `FIELD_POD` | `kubernetes.pod_name` | pod name |
| `FIELD_MESSAGE` | `message` | content |
| `FIELD_LOGGER` | `class` | logger/class name (`log.logger` in the ECS schema) |
| `FIELD_IMAGE` | `kubernetes.container_image` | running image |
| `FIELD_TIME` | `@timestamp` | time field |
| `NOISE` | `actuator` | phrases excluded from the message, separated by commas |

The full name is prefix + key: `APP_LOGS_INDEX`, `APP_LOGS_STAGING_FIELD_LEVEL`... An environment variable
with the same name wins over the value in the file, for one run.

## Finding the right field names

```bash
python3 scripts/app_logs.py fields <service> --env <env>
```

Prints one real document of the index with all its field names. Compare them with the `FIELD_*` keys.

Two traps:

- **A `text` field cannot be grouped.** Elasticsearch raises no error, it just returns **0 groups**. When
  `summary`/`pods` print the warning `field '...' grouped nothing although there are lines`, switch
  to the `.keyword` sub-field (e.g. `kubernetes.pod_name.keyword`).
- **A `keyword` field does not match with `match_phrase` when the value has hyphens.** The other way round,
  `term` on a `text` field also returns 0 results without an error. That is what
  `INSTANCE_MATCH` is for: `phrase` for `text`, `term` for `keyword`.

Two cases met so far:

| | Backend A | Backend B |
|---|---|---|
| instance | `...app_kubernetes_io/instance` is `text` → `INSTANCE_MATCH=phrase` | `...app_kubernetes_io/instance.keyword` → `INSTANCE_MATCH=term` |
| level | `level` | `log.level` |
| logger | `class` | `log.logger` |

## Internal certificates

An HTTPS host using a certificate issued by an internal CA fails TLS (exit 5). Get that CA's certificate chain
and declare its path:

```bash
APP_LOGS_STAGING_CA_BUNDLE=~/.dev-cli/ca/internal-ca.pem
```

**Do not** use `curl -k` or turn certificate verification off: logs crossing an internal network are still production data.

## Total line count

Elasticsearch's `hits.total` stops at 10000 unless `track_total_hits` is on — the script turns it on, but
a wide time range still makes the query heavy. Narrow with `--since` before raising `--scan`.

## Grouping errors

`errors` and `summary` replace the variable parts of a message (UUIDs, numbers, times, strings in
double quotes, long hex strings) with placeholders and group by the result. Two consequences:

- The same error with different ids → **one group**: the `Count` column is the number of repeats, not the number of different errors.
- A message built entirely from variables is grouped wrongly. Look at the `Message` column (a real sample) before concluding.

Only the newest `--scan` lines (default 500) are grouped; the last line of the output says so when the real line count is larger.

## Plain HTTP and internal CA

- A URL `http://...` is accepted as it is: without TLS no `CA_BUNDLE` is needed.
- A URL `https://...` with a certificate issued by an internal CA (error `CERTIFICATE_VERIFY_FAILED ... self-signed
  certificate in certificate chain`, exit 5): declare `APP_LOGS_<BLOCK>_CA_BUNDLE` pointing to that CA's
  PEM file. Never turn certificate checking off.

## Merging configuration from your own script

A configuration like `KIBANA_URL` / `KIBANA_USER` / `KIBANA_PASSWORD` / `INDEX_PATTERN` of another
log-reading script maps directly onto one block here: `APP_LOGS_<BLOCK>_URL` (drop the trailing `/`),
`_USER`, `_PASSWORD`, `_INDEX`, `MODE=kibana` if that script calls `/api/console/proxy`. Which environment
uses which block is declared in `APP_LOGS_BACKENDS` (the Settings page of `dev-cli web` does this itself).
- Python 3.13+ turns `VERIFY_X509_STRICT` on by default and rejects an internal CA without `keyUsage`
  (`CA cert does not include key usage extension`). For a CA declared in `CA_BUNDLE`, the script drops just
  that flag; the certificate chain and the host name are still checked.
