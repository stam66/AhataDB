# Licensing and synthetic-data policy

## Project materials

Copyright holder **Stamatis Kapetanakis** was confirmed by the project owner on 17 December 2026. The [LICENSE](../LICENSE) contains the standard MIT text with copyright year 2026. Its text is not modified to add project-specific restrictions. The [Open Source Initiative MIT text](https://opensource.org/license/mit) was used to verify the standard terms.

Apply MIT to original source code, schemas, documentation and original generated datasets to the extent applicable rights exist. Do not imply exclusive copyright in individual facts or automatically generated values that may have no applicable rights. Make the project's redistribution intent clear without claiming rights the project does not hold.

Libraries and development tools retain their own licences. Dependency licence review and required notices belong in release preparation; the project's MIT licence does not relicense its dependencies. A generator being a dependency is distinct from incorporating an external image or reference dataset into a distribution.

## External assets and reference data

External media must be verified **CC0 1.0** at its original source and recorded in the provenance manifest. Public Domain Mark, “free to use”, unknown licences and other Creative Commons licences are not accepted substitutes. Preserve CC0 provenance rather than calling external assets original MIT works. Original placeholders created for AhataDB may use MIT and must record original authorship instead of invented CC0 source evidence.

For initial country, currency, locality and unit lookups, author a small factual fixture covering supported examples and document its origin. Do not copy comprehensive third-party standards tables or import reference datasets whose redistribution terms have not been reviewed. If an external reference dataset is proposed, apply the project's external-data licence review and CC0 requirement before incorporating it. Do not incorporate proprietary example databases, including schema/data copies used as shortcuts. Northwind and Sakila are inspirations for usability, not data sources.

## Synthetic personal and clinical records

All person-level records and all clinical records must be generated synthetically. Never use production records, scraped identities, real patient reports, real contact lists or anonymised personal records as source material. Faker produces synthetic examples but generated names/addresses may coincide with real ones; do not claim provable worldwide uniqueness.

Use documentation domains such as `example.com` and `example.org` for synthetic email/URL contacts; [IANA reserves these domains for examples](https://www.iana.org/help/example-domains). Phone values must come from reviewed country-specific example ranges or be omitted. Do not treat arbitrary Faker phone numbers as guaranteed unassigned numbers, and never send communications to generated contacts. Generate realistic address structures without geocoding or asserting that a home exists at the generated address.

Do not associate photographs of real identifiable individuals with fictional personal or clinical records. Use original non-identifying graphics for identity links. CC0 source status does not override this project policy.

Health generation uses authored illustrative scenarios and synthetic report text. Imported clinical code catalogues, medication dictionaries and reference ranges need separate licence/source review; do not assume a well-known terminology is freely redistributable. Document scenario assumptions and distinguish internal consistency from clinical validation.

## Release contents

Each release should carry the MIT licence, a clear synthetic-data notice, the asset provenance manifest, required dependency notices, reviewed redistributable source-verification summaries and build/checksum metadata. Where external assets are present, identify their CC0 status explicitly. No release or publication is authorised by this document.
