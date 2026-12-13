# Singapore Public Holidays (ICS)

A subscribable Singapore public holiday calendar generated directly from the **Ministry of Manpower (MOM)** consolidated dataset on **data.gov.sg**. It refreshes every day and includes only the official records, including observed holidays and any special public holidays published in the source.

## Subscribe

Once GitHub Pages has been enabled for `main` / `(root)`, subscribe to this calendar URL (do not import it as a one-time file):

```text
https://cpfan.github.io/singapore_public_holiday_ics/singapore-public-holidays.ics
```

Use the calendar subscription feature in Google Calendar, Apple Calendar, Microsoft Outlook or Proton Calendar. Subscriptions refresh according to the calendar provider's own schedule, which may not be immediate after an update.

The generated file is also available directly from the repository at:

```text
https://raw.githubusercontent.com/cpfan/singapore_public_holiday_ics/main/singapore-public-holidays.ics
```

## Calendar coverage

The subscription uses a rolling three-calendar-year window based on Singapore time (Asia/Singapore): the previous year, current year and next year.

For example, in 2026 the feed includes 2025–2027. On 1 January 2027, the window advances to 2026–2028. Future holidays appear only once published in the official MOM dataset; no dates are predicted. Older events are removed from the feed as the window advances, and subscribed calendar clients may remove them on their next refresh.

## Holiday naming

Holiday names and dates follow the official MOM dataset, except that the suffix `(Observed)` is displayed as `(In Lieu)` to reflect common Singapore terminology. This is a display-only change; the source records, dates and event identifiers are unchanged.

## How it works

- A GitHub Actions workflow runs daily at **06:00 SGT (22:00 UTC)** and can also be started manually.
- The Python generator makes **one request** to the public [data.gov.sg datastore search API](https://guide.data.gov.sg/developer-guide/dataset-apis/search-and-filter-within-dataset), using `limit=10000`.
- It checks that the full consolidated dataset is returned, validates dates and names, filters to the rolling window, and creates RFC 5545 all-day calendar events.
- Event IDs are independent of dates so clients can update an event if a holiday moves.
- The ICS file is committed only when the published holiday records or display labels change, including when the rolling window advances. On API or validation errors, the previous file is preserved and the workflow fails visibly.

There is no database, API key, paid hosting or third-party Python dependency. A one-request-per-day approach assumes the dataset continues to fit within 10,000 rows; if the API ever reports more rows than returned, the workflow fails rather than publishing a partial calendar.

## Local use

```sh
python3 -m unittest discover -s tests -v
python3 generate.py
```

## Publish using GitHub Pages

In the repository, open **Settings → Pages → Build and deployment**, select **Deploy from a branch**, then select **`main`** and **`/(root)`**. After the calendar is generated on `main`, the subscription URL above will be available.

In **Settings → Actions → General → Workflow permissions**, allow **Read and write permissions** so the workflow can commit updates. Repository or organisation policies may override workflow permissions.

## Data source and licensing

- Source: [MOM — Singapore Public Holidays (consolidated)](https://data.gov.sg/datasets/d_8ef23381f9417e4d4254ee8b4dcdb176/view), published on data.gov.sg.
- Government data is provided under the [Singapore Open Data Licence](https://data.gov.sg/open-data-licence). The generated calendar contains data derived from this dataset.
- Source code in this repository is licensed under the [MIT License](LICENSE).

This is an independent project, not an official government calendar service. Always refer to MOM for authoritative announcements, particularly when holiday dates are subject to revision.

---

*Created with the help of OpenAI Codex.*
