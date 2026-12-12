# Security policy

Security fixes target the latest release. Use a local, single-user environment for private figures.

## Report a vulnerability

Use [GitHub private vulnerability reporting](https://github.com/HaolinChen/figure-style-picker/security/advisories/new) if available. If that form is unavailable, open a public issue asking for a private reporting channel. Keep the vulnerability details private until a maintainer replies.

Include the affected version, platform, expected behavior, observed impact, and the smallest synthetic example that reproduces it. Remove real diagrams, access tokens, session URLs, local paths, and personal data.

## Work safely

- Keep the local service on the loopback interface. Avoid port forwarding and shared network access.
- Choose trusted files. The local app only supports self-contained SVG and standard, unencrypted PPTX. External relationships, macros, signatures and active content can prevent import. Keep Office updated before using its optional rendering features.
- Browse or use the CLI for disk-change detection. Dragging into the browser supplies a snapshot. Save the result to a new file.
- Local recent paths can be cleared from the start screen. Review slide notes and embedded assets before sharing a copy.
- Inspect exported SVG and PPTX files for text, identifiers, and image metadata before sharing.
- Only install tools from sources you trust. The optional FigGenie installation is independent of the picker.

Report ordinary rendering problems with the [bug report form](https://github.com/HaolinChen/figure-style-picker/issues/new?template=bug_report.yml).
