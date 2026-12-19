# Third-party dependency notices

AhataDB's original code, schemas, documentation and datasets use the MIT licence in `LICENSE`. Dependencies keep their own licences. This file does not change those terms.

The Python wheel and source distribution contain AhataDB's code/resources and licence notices. Release ZIPs also contain original synthetic data and Media payloads. They do **not** embed third-party Python wheels, native database executables or third-party shared libraries. Dependency installation is separate and subject to each dependency's terms. Installed wheel builds can include upstream native libraries; preserve the notices supplied with those installed packages if redistributing an environment.

| Dependency | Pinned version | Licence recorded in distribution metadata | Use |
| --- | --- | --- | --- |
| Faker | 40.69.0 | MIT | Required synthetic generation |
| Pillow | 13.0.0 | MIT-CMU | Optional original Media generation/validation |
| psycopg / psycopg-binary | 3.3.10 | LGPL-3.0-only | Optional PostgreSQL adapter |
| PyMySQL | 1.2.4 | MIT | Optional MySQL/MariaDB adapter |
| cffi | 2.1.1 | MIT-0 | Optional native authentication dependency |
| cryptography | 51.0.1 | Apache-2.0 OR BSD-3-Clause | Optional native authentication dependency |
| pycparser | 3.12 | BSD-3-Clause | Optional native authentication dependency |
| typing_extensions | 4.16.0 | PSF-2.0 | Conditional native dependency on Python 3.12 |

Exact upstream licence texts copied from the installed pinned distributions are under `notices/`. Pillow's supplied licence text includes its bundled-library notices. `notices/dependencies.json` records versions, scope, notice filenames and SHA-256 hashes. The labels above describe upstream metadata; the supplied texts govern. Native server products and Python itself are separate installations. Development/test tools are installed separately from `requirements/dev.txt` and are not bundled.

Reference lookups and Health terminology/scenarios are small original fixtures, documented under `reference/`. No proprietary example database, external clinical terminology catalogue or externally acquired media is included. Asset authorship, recipes and hashes are in the source and database-set provenance manifests.

The portraits in `assets/portraits` were generated with Grok by xAI. They are AI-generated and depict no real person.
