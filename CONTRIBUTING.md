# Feedback and contributions

To report a problem, open a [GitHub issue](https://github.com/manpreet712/caiaf-toolkit/issues) with the toolkit version, Python version, command, expected result and actual result. Reduce the example to synthetic data. Omit real identifiers, private logs, access details and credentials.

For field feedback, describe the policy you evaluated, what happened, limitations and whether it changed a decision. Negative results and cases where the method did not fit are useful. Distinguish a local trial from an operational deployment.

For code changes, keep the offline path free of third-party dependencies. Include a regression test and run both commands from the project root.

```sh
python3 -B -m unittest -v
python3 -I -B caiaf.py
```

Keep the versioned measurement examples unchanged unless documenting a correction. Contributions are made under the repository's Apache-2.0 license.
