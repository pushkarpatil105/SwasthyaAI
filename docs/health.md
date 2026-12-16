# Personal health tools

Sign in as a patient and open **My health** or **Report analyser** from Overview. Use fictional data until a clinical and privacy review is complete. The Django endpoints below use the existing authenticated API under `/api/screening/`.

## Readings and follow-ups

- `readings/` accepts GET and POST. Submit `measured_at` with timezone plus one or more measurements. Delete a mistaken entry with DELETE `readings/<id>/`. The charts use the latest 12 values per metric in measurement order, equally spaced. Full dates and values are in Reading history. BMI requires both kg and cm in one entry.
- `reminders/` accepts GET and POST with a title and due date. PATCH `reminders/<id>/` to mark done or reopen. DELETE removes the reminder. Dates use the browser's local calendar. Reminders appear in the dashboard and the overview shows a due count. No background notifications are sent.
- The dashboard combines previous checks, detailed dengue results and consultations. Each comes from the existing patient endpoint. Visit access to a file never grants access to the dashboard.

The [review functions](../frontend/src/pages/healthModules.js) show prompts for nonpregnant adults using [WHO blood pressure guidance](https://www.who.int/news-room/fact-sheets/detail/hypertension), [NIDDK diabetes testing](https://www.niddk.nih.gov/health-information/diabetes/overview/tests-diagnosis) and [NIDDK kidney testing](https://www.niddk.nih.gov/health-information/kidney-disease/chronic-kidney-disease-ckd/tests-diagnosis). These prompts cannot diagnose disease, assess every dangerous value or replace a clinician. The pressure prompt looks at the most recent ten pressure entries and counts separate local days. HbA1c requires a lab value in percent. Glucose readings are for tracking only. The app does not adjust for conditions affecting HbA1c or eGFR interpretation. Have a clinician review results.

## Report analysis

POST multipart `analyse/` with exactly one `file` or an owned `attachment` UUID. A PDF text layer is preferred when it contains recognisable units. RapidOCR runs on the app server for images and scanned pages. The worker reads file bytes from standard input. No external model API is involved. Temporary uploads can be buffered by the web server or Django. This endpoint does not create a permanent record or save extracted values.

The parser handles supported English rows with test name, numeric result, unit and an optional two-sided numeric interval. For example, `Haemoglobin 10.5 g/dL 12.0 - 16.0` yields a below-range flag. Missing intervals receive no comparison. A skipped row, a result inside the range or an empty response cannot exclude illness. See [MedlinePlus on lab ranges](https://medlineplus.gov/lab-tests/how-to-understand-your-lab-results/) and [blood counts](https://medlineplus.gov/lab-tests/complete-blood-count-cbc/).

**Limitations** include handwritten text, uncommon units, decimals written with commas, one-sided limits, columns split across lines, multiple patient groups, low contrast and OCR errors. Inspect the original report for all values, flags, units and ranges. The dashboard requires manual entry of confirmed readings.

**Resource limits** include 10 MB, five PDF pages, 16 megapixels for images, 100 extracted rows, ten requests per minute per authenticated user and a 60-second worker timeout. At most two workers run concurrently per API process. Install the full backend requirements, including ONNX Runtime dependencies. For production, enforce request limits before Django, scan uploads and run parsers in a restricted worker environment with memory, CPU, filesystem and network limits. The subprocess alone is not a security sandbox. Keep private documents out of public paths, caches, logs and backups with broad access.

## Sharing a saved attachment

1. Select a saved attachment in the reader or choose **Analyse or share** in Records. A one-time upload must be saved separately in Records before it can be shared.
2. Choose the accepted appointment, review the filename and doctor, then select **Share original file**. The patient can use **Revoke** in the same place. No other files, readings or analysis results are shared automatically.
3. The assigned verified doctor can open Consultations and refresh shared reports to download the original file. Revocation cannot remove copies already downloaded.

GET `shares/` returns active grants for the signed-in patient or verified doctor. Patients POST the visit and attachment UUIDs there and DELETE `shares/<id>/` to revoke. Doctor downloads use `shares/<id>/download/`. The server checks ownership, the assigned doctor, active verified account, approved profile and accepted status on every download. Access follows visit status, not elapsed time. Finish or cancel a visit to end access, or revoke the grant directly. Files are never linked publicly.
