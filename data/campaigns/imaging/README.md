# Campaign: imaging (stub)

Later **bulk** fluorescent imaging (not Campaign 2). First-light lives under [`../camera-first-light/`](../camera-first-light/) and the wiki [Campaign-Camera-First-Light](https://github.com/E-Lab-SFSU/FluorCam/wiki/Campaign-Camera-First-Light).

Future imaging campaigns will use:

```text
runs/<run-id>/
  manifest.json       # published to git (settings, paths, checksums)
  raw/                # gitignored — bulk frames stay off GitHub
  processed/          # gitignored — derived stacks stay off GitHub
```

Only metadata belongs in this repository. Bulk media stays on instrument/lab storage; record its location in `manifest.json` (`git_policy: "metadata_only"`). Do not use Teams or OneDrive for dataflow.

See [data/README.md](../../README.md) for the shared tracking policy.
