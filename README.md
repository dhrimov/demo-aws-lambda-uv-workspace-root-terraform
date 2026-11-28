# demo-aws-lambda-uv-workspace-root-terraform

In this repo, I show a small end-to-end example of a Python Lambda that is the root of a uv workspace. A shared local library is a workspace member, and the two share one `uv.lock`. The Lambda is packaged into an arm64 zip with a GitHub Action, then deployed with Terraform.

I wrote about this layout on my blog: [Package Several Python AWS Lambdas from One uv Workspace](https://dhrimov.dev/blog/uv-workspace-aws-lambda-packaging). This README is the short version, enough to get the Lambda deployed. The post compares the workspace layouts and explains when the Lambda as the root fits.

This repo builds on my earlier posts:

- [Deploy a Python Lambda on AWS with uv and Terraform](https://dhrimov.dev/blog/deploy-python-lambda-uv-terraform): one Lambda, packaged with uv and deployed with Terraform.
- [Packaging Python Lambdas with uv and package-python-function](https://dhrimov.dev/blog/python-lambda-packaging-uv-package-python-function): reproducible builds and the 250 MB Lambda size limit.
- [A GitHub Action to Package Python AWS Lambdas with uv](https://dhrimov.dev/blog/github-action-package-python-aws-lambda-uv): the packaging script as a GitHub Action, [Package Python Lambda](https://github.com/marketplace/actions/package-python-lambda). This repo uses the action's support for uv workspaces, added in v1.3.0.

If you have several equal Lambdas, check out the companion repo, [demo-aws-lambda-uv-workspace-terraform](https://github.com/dhrimov/demo-aws-lambda-uv-workspace-terraform). There, all Lambdas are members of a virtual workspace root.

## What it does

The workspace root is the Lambda: its `pyproject.toml` has a real `[project]` (`alarm-insights`) and `[tool.uv.workspace]`. This is the layout that uv's own [Lambda guide](https://docs.astral.sh/uv/guides/integration/aws-lambda/#workspace-support) uses. The workspace has one more member:

- `common`, a shared library. It has `ToolResponse`, the response shape the Lambda returns (`ok`, `data`, `errors`), and `get_logger()`, which returns an aws-lambda-powertools `Logger`.

The Lambda, `alarm_insights`, has the tool `get_alarm_status`. It returns a fixed status of a CloudWatch alarm. It parses its event into a pydantic model. A valid event returns `ok: true` with the data. An invalid one returns `ok: false` with one `"<field>: <message>"` string per error, and the Lambda does not raise. Each call logs one JSON line with the Lambda context keys.

The event is the tool arguments, which is what an Amazon Bedrock AgentCore Gateway sends to a Lambda target, so you can also use the repo as a skeleton for an agent tool.

## Layout

```text
pyproject.toml, uv.lock    workspace root and the Lambda's project: members, dev group, pytest settings, one lock
alarm_insights/            Lambda: get_alarm_status
tests/                     the Lambda's tests
libs/common/               shared library, with its own tests/
terraform/                 infrastructure (one module, IAM role, log group)
.github/workflows/         CI: runs the tests, then packages the Lambda with package-python-lambda-gha
```

You can run all tests from the root:

```bash
uv run --all-packages pytest
```

## Packaging in CI

[.github/workflows/package.yml](./.github/workflows/package.yml) runs on every pull request and every push to `main`. You can also run it by hand from the Actions tab.

The `test` job runs the tests of the Lambda and of `common`. The `package` job runs only after it passes. It packages the Lambda with [dhrimov/package-python-lambda-gha](https://github.com/dhrimov/package-python-lambda-gha) and uploads the zip as a workflow artifact. Notice that because the Lambda is the root, `input-path` is `.` and there is no matrix. The action builds `common` as a wheel and puts it into the zip next to the Lambda.

Be aware that the workflow does not deploy. You do that yourself with Terraform.

## Prerequisites

- An AWS account, with credentials configured locally.
- Terraform CLI, version 1.10 or newer.
- uv installed. It manages Python for you, so you do not need a separate Python.
- jq installed, if you package locally.
- The GitHub CLI, if you download the zip from CI.
- A network connection on the first run. Packaging uses [package-python-function](https://github.com/BrandonLWhite/package-python-function). The build script fetches it with `uvx`, so you don't have to install it.

## Deploy

First, get the zip into `terraform/`. There are two ways to do it.

You can download it from a CI run. The artifact name is `<zip name>-<platform>-py<python version>`:

```bash
gh run download <run-id> -n alarm_insights-aarch64-manylinux2014-py3.13 -D terraform
```

Or package it locally with the action's `build.sh`:

```bash
git clone https://github.com/dhrimov/package-python-lambda-gha ../package-python-lambda-gha

../package-python-lambda-gha/build.sh --input . --output terraform --python 3.13 --platform aarch64-manylinux2014
```

Next, run Terraform and call the Lambda:

```bash
cd terraform
terraform init
terraform plan
terraform apply

aws lambda invoke --region eu-central-1 --function-name alarm-insights \
  --cli-binary-format raw-in-base64-out \
  --payload '{"alarm_name": "high-error-rate"}' /tmp/alarm-insights.json && cat /tmp/alarm-insights.json
```

Finally, to tear everything down, run `terraform destroy` from the `terraform/` directory.

> [!WARNING]
> The architecture and the runtime are pinned in two places, and they have to agree. If you move off arm64 or off Python 3.13, change both before you deploy:
>
> - `platform` and `python-version` in [.github/workflows/package.yml](./.github/workflows/package.yml) (or `--platform` and `--python` when you run `build.sh` locally)
> - `architectures` and `runtime` in [terraform/alarm-insights.tf](./terraform/alarm-insights.tf)
>
> If these drift apart, you ship a Lambda built for one architecture or Python version but configured to run on another. It will fail at runtime.

The zip is named after the root project's distribution name, so this repo produces `terraform/alarm_insights.zip`.

## Results

### The zip has the Lambda, `common` and the arm64 build of pydantic-core

```console
$ unzip -l terraform/alarm_insights.zip | grep -E ' (alarm_insights|common)/|_pydantic_core\.cpython'
        0  01-01-1980 00:00   alarm_insights/__init__.py
     1390  01-01-1980 00:00   alarm_insights/main.py
        0  01-01-1980 00:00   common/__init__.py
      175  01-01-1980 00:00   common/logging.py
      629  01-01-1980 00:00   common/response.py
  4548720  01-01-1980 00:00   pydantic_core/_pydantic_core.cpython-313-aarch64-linux-gnu.so
```

The root directory holds `libs/` and `tests/` next to the Lambda's package, but neither ends up in the zip:

```console
$ unzip -l terraform/alarm_insights.zip | grep -cE ' (libs|tests)/'
0
```

## Edges to be aware of

- Choose this layout when there is one main Lambda and the other members are helper libraries. When there are several equal Lambdas, a virtual root, as in [demo-aws-lambda-uv-workspace-terraform](https://github.com/dhrimov/demo-aws-lambda-uv-workspace-terraform), fits better: no Lambda is special, and the root is never built.
- You can still add a second Lambda as a member, for example under `lambdas/`. Add `"lambdas/*"` to `members` and give it its own `input-path: lambdas/<name>` in CI. Its zip has its own package and `common`, but not `alarm_insights`. Once the Lambdas are equal, though, a virtual root is cleaner.
- The root `pyproject.toml` holds the Lambda's metadata and the workspace-wide settings (the dev group, the pytest settings) side by side. The dev group does not reach the zip, because the action exports with `--no-dev`.
- Be aware that Terraform reads the zip on every plan and apply, so package before you plan. A stale zip in `terraform/` will plan and apply without complaint.
- The build runs in `build/` at the repo root, and that directory is deleted before and after every build.
- The region, function name and environment variables live in the Terraform files, and you change them there.
- The repo uses local Terraform state. That is fine for a demo like this one, but for anything shared or production you want a remote backend with state locking.
