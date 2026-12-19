# Optional asset acquisition and provenance

External pipeline status: steps 1 and 3 below have tooling; nothing external is in any dataset. `ahatadb discover-assets` searches Openverse for CC0 1.0 images and records candidates in a local ledger, and `ahatadb review-asset` records each reviewed state change. Fetching, processing and integrating approved content (steps 4–7), and the schema for external provenance, are not implemented: Media accepts only original MIT assets and the packaged AI-generated portraits described in `media-schema.md`. Original synthetic asset generation/export is described in `media-schema.md`. The database builder never calls the network.

```sh
ahatadb discover-assets --query "plant pot" --intended-use "Plant pot" --ledger assets/cache/openverse-ledger.json
ahatadb review-asset --ledger assets/cache/openverse-ledger.json --id <openverse id> --state source_verified --actor <reviewer> --note "<where the CC0 declaration is>"
```

The search always sends `license=cc0` and `mature=false`, asks for photographs unless `--any-category` is given, and drops any result that is not CC0 1.0, is flagged sensitive or lacks an https landing page. It runs without credentials, within Openverse's anonymous limits; a rate-limit response with a long wait stops the run. The ledger lives under the ignored `assets/cache/` and is not distributed. A Python installation without a certificate bundle needs `SSL_CERT_FILE` set; certificate checks are never disabled.

## Separate workflow

1. **Discover candidates:** an explicitly invoked client queries the [Openverse API](https://api.openverse.org/v1/) with `license=cc0`. Preserve provider metadata and original landing URLs. Exclude Public Domain Mark (`pdm`), other CC licences and missing licence declarations; public-domain status alone does not satisfy this project's CC0 policy.
2. **Verify original sources:** inspect the original landing page and identify an unambiguous CC0 1.0 declaration applying to the exact asset. Record source URL, access/verification time, reviewer notes and an evidence reference/hash. Search-result labels are insufficient: [Openverse itself requires users to verify licence information](https://docs.openverse.org/api/reference/made_with_ov.html).
3. **Review candidates manually:** present the candidate's subject, provenance, verified declaration and intended use. A preview, if acquired during an authorised run, remains a quarantined candidate. Record approval/rejection and who made the decision. Never auto-approve based on API filters or licence text matching alone.
4. **Fetch approved content:** cache original bytes by SHA-256, with bounded requests, timeout and size limits. Verify content type and actual decoding. Respect provider terms, Openverse response limits and Retry-After; use bounded backoff rather than hardcoded throughput assumptions. Optional credentials come from the environment and never enter manifests or logs.
5. **Deduplicate:** SHA-256 identifies byte duplicates. A versioned perceptual image hash flags possible visual duplicates for review, without silently discarding different crops or provenance. Multiple source claims may point to the same content hash.
6. **Process images:** use Pillow for orientation correction, pixel/dimension limits, resizing, colour-mode handling and explicit JPEG/PNG/WebP compression settings. Strip EXIF location and other unnecessary embedded personal metadata from distributed derivatives. Preserve originals in the local cache; record processor version, recipe and output hash. Never fabricate an original hash from a transformed file.
7. **Integrate locally:** read only reviewed manifest entries and hash-verified local bytes into Media tables and optional BLOBs. Validate provenance and derivative lineage again at build time. Unapproved/missing-source candidates cannot become embedded assets.

Openverse discovery currently concerns images and audio; do not assume it provides video and PDF discovery. Original generated video, audio, images and PDF documents provide offline fixtures for all categories. Tools for producing those formats are selected and documented during Phase 3; Pillow is an image tool, not the whole multimedia pipeline.

## Approval states

Use a candidate ledger with `discovered → source_verified → approved → cached → processed → integrated`, plus `rejected` and `unverifiable` terminal outcomes. Each transition stores evidence and actor/time. A cached preview is not an approved asset. Approval is bound to the source declaration, content hash once acquired, allowed usage and processing recipe; changed content or licence evidence requires review before reintegration.

Keep candidate/operational logs separate from the distributable manifest. The release manifest lists only original project assets or externally verified, approved assets actually referenced by the source snapshot. Retain a reviewable decision history locally. Never rewrite source evidence to make a candidate appear eligible.

## Manifest contract

The original review manifest started as the empty example below. Phase 3 now writes version 1.0 original-asset entries to the tracked [`assets/provenance.json`](../assets/provenance.json); the populated contract is documented in `media-schema.md`. Original entries require no external licence verification or candidate approval.

Historical empty review example:

```json
{
  "manifest_version": "0.1-proposed",
  "assets": []
}
```

The empty document above is the historical review example. Original manifest version 1.0 is now generated from typed Media records and checked for exact source correspondence on snapshot import. External-candidate validation and its separate schema remain deferred with acquisition; the fields below describe that future workflow.

| Field group | Required information for populated entries |
| --- | --- |
| Identity | Stable `asset_id`, representation ID, media type, title, subject category and `source_kind` (`original` or `external`) |
| Original authorship | For original assets: author, generation method/recipe, deterministic seed where applicable, version and `license_id = MIT` |
| External source | Original landing URL, content URL, creator/credit if stated, provider, optional Openverse record ID, discovery query and retrieval time |
| Licence verification | For external assets: `license_id = CC0-1.0`, canonical licence URL, exact source declaration reference, verification time and evidence hash/relative evidence reference |
| Human decision | Reviewer identity, approval time, decision and intended allowed linkage; external entries must have an explicit approved decision |
| Original content | SHA-256, byte length, detected MIME type, dimensions or duration where applicable |
| Derivatives | Representation ID, parent original/representation ID, recipe, tool versions, SHA-256, byte length and format/dimensions |
| Privacy review | Whether real identifiable individuals are present, reviewer outcome and prohibited/allowed usage |
| Build linkage | Snapshot asset/representation IDs; optional cache locator relative to the cache root in local operational data only |

Unknown or incomplete external verification fields block inclusion. Do not use placeholder URLs, invented approvals or pretend CC0 declarations in a real manifest. Public provenance must contain no secrets, access tokens, private host paths or unnecessary reviewer contact information. Database metadata and the shipped manifest must reconcile by ID and hash.

Licence declaration evidence may be a small redistributable excerpt or an authored verification record with source URLs and hashes. Do not automatically redistribute complete third-party landing pages, thumbnails or source metadata dumps under MIT. Review evidence rights before committing or shipping it; keep non-redistributable evidence in the private local cache with a public factual verification summary.

## Linkage and distribution policy

Photographs of real identifiable individuals must never be associated with fictional personal or clinical records, including employees, customers, clinicians and patients. Restrict those links to original non-identifying placeholder graphics, such as geometric avatars, or to the packaged AI-generated portraits, which depict no real person and are declared as AI-generated in provenance and in each file. Real-person photographs, if ever retained as standalone CC0 Media examples, need a reviewed usage restriction and must not be attached to fictional identities. CC0 does not itself resolve privacy/publicity rights; [Creative Commons describes those retained rights](https://creativecommons.org/publicdomain/zero/1.0/).

Full and Media distributions can embed approved local content as BLOBs; Lite embeds none. No distribution requires network access, a cache directory or working third-party URLs for relational queries. If the asset pipeline is never run, original offline fixtures and/or zero-asset metadata remain supported. Bulk discovery/download runs and public distribution remain separately authorised actions.
