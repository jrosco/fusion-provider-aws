# ichor-provider-aws

The AWS provider plugin for [ichor](https://github.com/jrosco/ichor) — a standalone binary that
implements the ichor protocol: `<aws-provider> <op> <config-json>` answers one JSON line on
stdout.

Backs the `aws` resource kind with **S3 buckets**, signed with AWS SigV4. Credentials are
read from `~/.aws/credentials` (`[default]`), never stored in state or config.

## Build

```console
blood pkg lock
blood build aws.main -o ./aws-provider
```

## Install into ichor

```console
ichor plugin install aws ./aws-provider
```

Depends on [ichor-model](https://github.com/jrosco/ichor-model) for the resource schema.
Written in [Blood](https://github.com/anomalyco/blood).