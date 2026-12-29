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
fusion plugin install aws/s3  ./s3-provider
fusion plugin install aws/iam ./iam-provider
```

App configs depend on the schema package via a git-tagged subfolder:

```
Dep { name: "model", source: .Git { url: "…/fusion-provider-aws.git", tag: "v0.6.0", path: "model" }, caps: [.Stdio] }
```

## Build

```console
blood pkg lock
blood build s3.main  -o ./s3-provider
blood build iam.main -o ./iam-provider
```

## Adding a resource

1. A new `foo/` package with its own `main.blood` entry.
2. A `Foo` variant in `model/Resource` + an `id()`/`provider()`/`describe()` arm.
3. Register the binary with `fusion plugin install aws/foo …`.

Written in [Blood](https://github.com/anomalyco/blood).