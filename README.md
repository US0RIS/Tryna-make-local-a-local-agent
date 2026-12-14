# Local Dots — integration workspace

A source integration workspace for building persistent, locally hosted personal AI agents using Qwen 4 35B A3B and an isolated computer-use environment.

## Imported projects

The five source repositories are copied into independent directories under `sources/`:

| Directory | Source repository | Function |
| --- | --- | --- |
| [`sources/autonomy-lab/`](sources/autonomy-lab/) | [US0RIS/autonomy-lab](https://github.com/US0RIS/autonomy-lab) | Linux VM computer use, terminal, GUI actions, task datasets and evaluation. |
| [`sources/Basalt-Harness/`](sources/Basalt-Harness/) | [US0RIS/Basalt-Harness](https://github.com/US0RIS/Basalt-Harness) | Qwen model inference integration, tools, verification and agent runtime. |
| [`sources/Qwenomatic/`](sources/Qwenomatic/) | [US0RIS/Qwenomatic](https://github.com/US0RIS/Qwenomatic) | Persistent agent scheduling, resource allocation and policy enforcement. |
| [`sources/Local-Company/`](sources/Local-Company/) | [US0RIS/Local-Company](https://github.com/US0RIS/Local-Company) | Persistent identities, memory, tasks, collaboration and delegation. |
| [`sources/Jarvis-for-MRB/`](sources/Jarvis-for-MRB/) | [US0RIS/Jarvis-for-MRB](https://github.com/US0RIS/Jarvis-for-MRB) | Desktop, mobile and voice interaction interfaces. |

All tracked files, including bundled binary files and data corpora, were copied with matching Git blob SHA-1 hashes from the source `main` branches as checked on December 13, 2026. Original repositories were not modified. These are independent source snapshots, **not** integrated packages or Git submodules.

### Source commits

- autonomy-lab: `8f69f500df3f20525e449b08d505aa6f60731b99`
- Basalt-Harness: `97f08414b83694f1ca5ecef8fe39c012608344c7`
- Qwenomatic: `edc906f04f45e3ebbea8ea38b067c32a399eab44`
- Local-Company: `9c7a5ef049742ce4b1ede04ca248ace6fd856c70`
- Jarvis-for-MRB: `091111fd17ec6a12d07be979f113c1d642dba6d6`

### Visibility

**This repository is public.** The copy of `autonomy-lab` in `sources/autonomy-lab/` therefore makes its code and bundled data publicly accessible even though the original repository is private.

### Integration status

The five projects are imported intact. Their code has not been merged, reconciled or validated as a unified application. Upstream licenses, dependency constraints, security assumptions and API incompatibilities need review before reuse or redistribution.

The workflow at [`.github/workflows/import-sources.yml`](.github/workflows/import-sources.yml) can refresh the four public source folders. It intentionally does not refresh `autonomy-lab`, which is private.
