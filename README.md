# fusion-provider-aws

The AWS provider for [fusion](https://github.com/jrosco/fusion) — a Blood **workspace** that
owns both the AWS resource schema and one binary per resource kind.

```
model/     the schema: Resource enum (Bucket, IamRole), PolicyDocument, Stamped + stamp()
common/    shared AWS plumbing: SigV4, credentials, HTTP, policy build/verify/resolve (namespace `aws`)
s3/        S3 bucket resource  →  s3-provider binary
iam/       IAM role resource   →  iam-provider binary
```

## Secret declarations

`model.Secret` is a model type only. The S3 and IAM resources do not accept
secret fields or resolve these references yet.

| Variant | What JSON contains |
| --- | --- |
| `AwsSecretsManager { arn }` | The ARN, not the referenced value |
| `Env { name }` | The variable name, not its contents |
| `Plain { value }` | The literal value in plaintext |

Blood string interpolation of a `Secret` prints `***`. This does **not** mask
serialized JSON, state history or engine diffs. Never put a real secret in
`Plain`. Use synthetic values for tests and prefer references for future
provider integrations.

## Provider binaries

Each resource is a self-contained binary. An app that only uses S3 installs only
`s3-provider`; it never pulls in the IAM binary. The schema stays a single `Resource` enum
(in `model/`) because `Bucket.policy` references the IAM `PolicyDocument` — the isolation
is at the binary level.

The engine (`fusion`) is schema-agnostic. It routes on the `provider` field, which the schema
sets to `aws/s3` (bucket) or `aws/iam` (role), and the plugin manifest maps each to its binary:

```console
fusion plugin install aws/s3  "$PWD/s3-provider" --negotiate
fusion plugin install aws/iam "$PWD/iam-provider" --negotiate
```

Use these commands only after building in a stable checkout. Omit `--negotiate`
for the legacy v1 `exists`, `apply`, `destroy` interface. No installation is
needed to build or run offline tests. See the [Fusion protocol](https://github.com/jrosco/fusion/blob/main/PROTOCOL.md#provider-protocol-v2).

## Protocol v2

Both binaries accept `metadata` and `v2 read|plan|apply|destroy|import`.
A v2 engine reads live properties before proposing a change. For an existing
stack, back up state first; older engines cannot read schema 2. Explicitly
stamp dependencies (including role references) in your config.

| Provider | Import ID | Logical ID | Public outputs |
| --- | --- | --- | --- |
| `aws/s3` | `bucket-name@ap-southeast-2` | `bucket:bucket-name` | `arn`, `name`, `region` |
| `aws/iam` | `role-name` | `role:role-name` | `arn`, `name`, `role_id` |

```console
fusion import dev aws/s3 bucket-name@ap-southeast-2
fusion import dev aws/iam role-name
fusion outputs dev
fusion refresh dev
fusion plan dev ./config
```

Import and refresh change state, not AWS. Add imported resources to the desired
stack **before applying** or they will be scheduled for deletion. An omitted S3
import region uses `AWS_REGION` or `us-east-1`. Supply the actual bucket region.

### Scope and permissions

The existing credential reader uses `[default]` in `~/.aws/credentials`.
Plan/read are not local-only operations. In addition to write permissions:

- S3 needs HeadBucket and GET access for versioning, tags, lifecycle, policy,
  encryption and public access block, even when some settings are unmanaged.
  Use ordinary regional buckets. Only unfiltered lifecycle rules with the
  modelled expiration and single transition are supported. Bucket keys and
  unsupported encryption modes cannot be represented. Tag order is ignored.
- IAM needs `GetRole` and `GetRolePolicy` for `<name>-fusion-policy`. Only
  the trust policy, path and this one inline policy are managed. Attached
  policies and unrelated inline policies are not adopted or detached.
  Account shorthand can also require STS `GetCallerIdentity` during planning.
- AWS policy reads accept the model subset: Version, Statement, Effect, Action,
  Resource, and AWS or single Service principals. Unrepresentable documents
  (such as conditions or statement IDs) fail closed rather than losing clauses.
- Optional properties omitted from configuration are unmanaged. Specifying a
  collection manages its contents as a whole. Omitting a previously specified
  setting does not clear it. Keep KMS IDs in AWS-returned form for comparison.
- Role path or physical name changes under a stable logical ID require replacement.
  Same-name S3 region moves are rejected. Changing the logical ID itself is
  a separate add/remove, not a replacement. A bucket must be empty to delete.

Read failures return structured diagnostics; Fusion may retry explicitly
transient failures. A failed write can have partially succeeded. The provider
exits nonzero on uncertain mutations so Fusion retains the recovery lock.
Inspect AWS and state before releasing that lock; see [recovery](https://github.com/jrosco/fusion/blob/main/STATE.md).

## Model dependency

App configs depend on the schema package via a git-tagged subfolder:

```
Dep { name: "model", source: .Git { url: "…/fusion-provider-aws.git", tag: "v0.8.0", path: "model" }, caps: [.Stdio] }
```

## Build

```console
blood pkg lock
blood build s3.main  -o ./s3-provider
blood build iam.main -o ./iam-provider
```

## Offline verification (Ubuntu / WSL)

```sh
blood pkg lock
blood check && blood test
python3 tests/protocol.py
# Optional: point at a built v2 engine to exercise real negotiation and errors.
FUSION_BIN=/absolute/path/to/fusion python3 tests/protocol.py
```

The Python script builds both providers in a temporary directory, isolates HOME,
and checks negotiation, v1 dispatch, v2 planning and missing-credential failures.
Blood tests use in-memory credentials, HTTP stubs and synthetic AWS payloads.
No live AWS tests are part of this suite.

## Adding a resource

1. A new `foo/` package with its own `main.blood` entry.
2. A `Foo` variant in `model/Resource` + an `id()`/`provider()`/`describe()` arm.
3. Register the binary with `fusion plugin install aws/foo …`.

Written in [Blood](https://github.com/anomalyco/blood).