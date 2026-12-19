# Check every planned cycle in CI

Suppose you scheduled two delegated-read checks and the second one vanished from the export. The remaining cycle could agree perfectly with the policy. This example compares the observations to a plan you freeze before collecting evidence. It returns an error for the missing cycle.

## Reproduce the check

From the toolkit root, use Python 3.11 or later. Choose a fresh XML path each time.

```sh
mkdir -p local
python3 -B review_ci.py examples/ci/plan.csv examples/one-cycle.csv --junit local/caiaf.xml
```

Expect one planned cycle, three decisions, two observed reads and zero differences. The XML contains one aggregate JUnit test. The command uses the existing [CAIAF checker](../../caiaf.py), works offline and leaves the original CLI unchanged.

## Test a missing cycle

Copy [plan.csv](plan.csv) to `local/two.csv` and append the line `B,deployments,2,3`. Keep the observations unchanged.

```sh
python3 -B review_ci.py local/two.csv examples/one-cycle.csv --junit local/gap.xml
```

Expect exit 2 and an XML error reporting coverage of **1 of 2 planned cycles**. Keep the missing cycle in the plan. Check the collection process before retrying.

## Use your own records

Prepare an independent UTF-8 CSV with the exact header `cycle,resource,position,participants`. Each planned cycle has a unique opaque ID, a resource label, the one-based position of the intermediate participant losing permission and the total chain size. Use decimal integers without leading zeros. Freeze the plan separately from the [observations](../../GUIDE.md#csv-contract). Each cycle requires a confirmed outcome for each of the three phases in order. Never substitute zero for an unknown read.

| Exit | JUnit result | Interpretation |
| --- | --- | --- |
| 0 | Pass | All planned decisions and observed reads agree with the continued-permission rule. |
| 1 | Failure | Evidence is complete. At least one decision or observed read differs from the rule. |
| 2 | Error if writable | Coverage, input validation, the gateway or reporting failed. Resolve this before scoring. |

Use a clean output directory per job and publish only that job’s XML. An existing report is never overwritten. An invalid command or unwritable destination can leave no new report. Preserve the process exit code. The output omits input identifiers and paths, but even counts can be sensitive. Keep private records and results on approved systems.

The comparison assumes that every participant needs permission when the gateway checks the read. It cannot establish that the original plan covered all expected work, prove record provenance or verify the state of a live cluster.

## GitLab CI and Jenkins

Run a separate test job in a clean checkout with Python 3.11 or later on a Unix runner. Start with synthetic data and keep deployment steps out of the trial. Expect one passing case and exit 0. To simulate lost evidence, repeat with the two-cycle plan above.

### GitLab CI

Use this example in a test pipeline. The [JUnit report](https://docs.gitlab.com/ci/testing/unit_test_reports/) supplies the test view. The command’s exit code determines the job result. GitLab uploads report artifacts even for failed jobs.

```yaml
check_caiaf:
  stage: test
  script:
    - mkdir -p local
    - python3 -B review_ci.py examples/ci/plan.csv examples/one-cycle.csv --junit "local/caiaf-$CI_JOB_ID.xml"
  artifacts:
    when: always
    reports:
      junit: "local/caiaf-$CI_JOB_ID.xml"
```

### Jenkins

Place this stage within `stages` in a Declarative Pipeline with the source checked out on the agent. The [JUnit plugin](https://www.jenkins.io/doc/pipeline/steps/junit/) reads the report even if the shell step fails. Keep the nonzero exit visible.

```groovy
stage('Review caiaf') {
    steps {
        sh 'mkdir -p local'
        sh 'python3 -B review_ci.py examples/ci/plan.csv examples/one-cycle.csv --junit "local/caiaf-$BUILD_NUMBER.xml"'
    }
    post {
        always {
            junit testResults: "local/caiaf-${env.BUILD_NUMBER}.xml", skipPublishingChecks: true
        }
    }
}
```

Collect only the current job’s XML. Run one comparison per job and keep real inputs out of shared pipelines unless explicitly authorized. The examples never upload raw inputs.

## Report an independent evaluation

Before running, privately record the decision you would make using your current tools. Try one plan you prepared separately. Could your team tell an unobserved read from a confirmed absence? If your delegation policy differs, say which expectation would change.

[Share a short observation](https://github.com/manpreet712/caiaf-toolkit/issues/new?template=trial.yml) if you choose. Include the commit, where you ran the check, the expected and actual result, and what changed or stayed the same. Distinguish a supplied example from your own case and repeat use. Report any connection to the project in general terms. Negative results and blockers are welcome. Public reports should omit raw files, identifiers, employer details and private metrics.

OpenAI ChatGPT and Codex assisted with the example, tests and documentation.
