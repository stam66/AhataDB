# Portraits

93 AI-generated portraits used as pictures for fictional people: 52 formal (employees) and 41 casual (everyone else). They were generated with Grok in December 2026 from prompts by Stamatis Kapetanakis and are distributed with AhataDB under the MIT licence.

They depict no real person. Any resemblance to a real person is coincidental.

Each portrait is a 320 × 480 JPEG with a 96 × 144 thumbnail, resized from a 1152 × 1728 original with Pillow (Lanczos). The source metadata was removed and one EXIF image description added, stating that the image is AI-generated. `manifest.json` tags each portrait as presenting feminine or masculine, judged by eye, so the generator can pair portraits with given names. It lists every file with its SHA-256 and the SHA-256 of the original it was made from. The generator reads these files as they are; it does not re-encode them, so datasets do not depend on the Pillow version for portraits.
