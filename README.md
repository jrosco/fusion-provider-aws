# fusion-provider-aws

The AWS provider plugin for [fusion](https://github.com/jrosco/fusion) — a standalone binary that
implements the fusion protocol: `<aws-provider> <op> <config-json>` answers one JSON line on
stdout.

Backs the `aws` resource kind with **S3 buckets** and **IAM roles**, signed with AWS
SigV4. Credentials are read from `~/.aws/credentials` (`[default]`), never stored in
state or config.

To add a resource: one new `X.blood` module (namespace `aws.X`) plus one `match` arm in
`main.blood`'s three routers. S3 uses HTTP+XML over its regional endpoint; IAM uses
form-encoded POST bodies to the global `iam.amazonaws.com` (`us-east-1` signatures,
`content-type` signed). Both share `common.blood`'s credentials/SigV4/signing helpers.

## Build

```console
blood pkg lock
blood build aws.main -o ./aws-provider
```

## Install into fusion

```console
fusion plugin install aws ./aws-provider
```

Depends on [fusion-model](https://github.com/jrosco/fusion-model) for the resource schema.
Written in [Blood](https://github.com/anomalyco/blood).