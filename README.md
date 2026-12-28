# iac-provider-aws

The AWS provider plugin for [iac](https://github.com/jrosco/iac) — a standalone binary that
implements the iac protocol: `<aws-provider> <op> <config-json>` answers one JSON line on
stdout.

Backs the `aws` resource kind with **S3 buckets**, signed with AWS SigV4. Credentials are
read from `~/.aws/credentials` (`[default]`), never stored in state or config.

## Build

```console
blood pkg lock
blood build aws.main -o ./aws-provider
```

## Install into iac

```console
iac plugin install aws ./aws-provider
```

Depends on [iac-model](https://github.com/jrosco/iac-model) for the resource schema.
Written in [Blood](https://github.com/anomalyco/blood).