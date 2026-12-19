# CAIAF toolkit security policy

The supported toolkit release is [v1.1.0](https://github.com/manpreet712/caiaf-toolkit/releases/tag/v1.1.0).

## Report privately

[Report a vulnerability to the toolkit maintainer](https://github.com/manpreet712/caiaf-toolkit/security/advisories/new). Include the version, affected command, expected behavior and potential impact. Use synthetic records. Omit credentials, cluster details and private links. Public issues and trial forms are visible to everyone.

## Review delegated reads in CI

- Run the offline checker separately from evidence collection. Leave kubeconfigs, service account tokens and signing keys out of the job. Grant only `contents: read` if a checkout is needed. Pin actions to reviewed full commit SHAs.
- Use authorized, sanitized summaries with opaque resource and cycle labels. Keep raw audit logs and request contents private. Restrict access to reports that reveal permission changes or observed reads.
- Compare a predeclared plan with independently recorded backend outcomes. Use `unknown` when coverage is uncertain. A gateway denial alone cannot confirm that no read occurred.
- Preserve exit 2 from `caiaf-join` for incomplete or invalid evidence. A match describes the recorded cycles only. Keep authorization enforcement in the gateway and backend.
