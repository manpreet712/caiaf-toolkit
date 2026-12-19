# Feedback and contributions

[Share trial feedback](https://github.com/manpreet712/caiaf-toolkit/issues/new?template=trial.yml) if you tried the lab, used your own inputs or could not complete a review. Tell us what surprised you and what stayed the same. The form creates a public GitHub issue. Use only synthetic details and leave private records on your machine.

To report a problem, open a [GitHub issue](https://github.com/manpreet712/caiaf-toolkit/issues) with the toolkit version, Python version, command, expected result and actual result. Reduce the example to synthetic data. Omit real identifiers, private logs, access details and credentials.

For code changes, keep the offline path free of third-party dependencies. Include a regression test and run both commands from the project root.

```sh
python3 -B -m unittest -v
python3 -I -B caiaf.py
```

Keep the versioned measurement examples unchanged unless documenting a correction. Contributions are made under the repository's Apache-2.0 license.
