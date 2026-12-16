# Authentication & Authorization

Pulp Rust uses per-user API tokens for Cargo protocol endpoints (publish, yank, unyank) and
Pulp's standard RBAC system for controlling access to repositories, remotes, and distributions.
The examples assume the Pulp CLI is configured for your server and authenticated as the user
performing each operation.

## Cargo Token Authentication

### Creating a Token

Create a token with the Pulp CLI:

```bash
pulp rust token create --name my-laptop
```

The response includes the token value (prefixed with `crg_`). This is shown **once** -- it
cannot be retrieved again. Store it securely.

### Using with Cargo

Pass the token to Cargo via `cargo login`:

```bash
cargo login --registry my-crates
# Paste the crg_... token when prompted
```

Or set it directly in `~/.cargo/credentials.toml`:

```toml
[registries.my-crates]
token = "crg_..."
```

Cargo sends the token automatically on state-changing operations (publish, yank, unyank).
Read-only operations (downloading crates, browsing the index) do not require a token.

### Restricting Index Access

To restrict access to the index, require Cargo authentication on the distribution:

```bash
pulp rust distribution update --distribution my-crates --cargo-auth-required
```

Pulp then advertises `auth-required: true` in the index `config.json`, so Cargo sends its
credential on index and download requests, and rejects these requests unless the user has the
`rust.view_rustdistribution` permission on the distribution (for example through the
`rust.rustdistribution_viewer` role). Anonymous requests get a `401` with a
`WWW-Authenticate: Cargo` challenge, which tells Cargo to retry with its credential.

The download endpoint redirects to the content app, which this setting does not cover. To
protect the crate files there as well, attach a content redirect guard to the distribution:

```bash
pulp content-guard redirect create --name private-crates
pulp rust distribution update \
    --distribution my-crates \
    --content-guard core:content_redirect:private-crates \
    --cargo-auth-required
```

The download endpoint then checks the credential, including the distributions and actions a
Cargo token is scoped to, and redirects to a signed URL of the crate file that expires after an
hour. The content app only accepts the crate file with that signature. A signed URL stays valid
until it expires, even if the user loses access in the meantime. The download endpoint only
signs URLs while `cargo_auth_required` is set, as it checks nothing otherwise. A content guard that
checks the user instead, such as an RBAC content guard, does not work with Cargo tokens: the
content app does not know them.

### Scoping a Token

A token can be restricted to a subset of what you are allowed to do, which is useful when
handing one out to CI. Pass `--distribution`, `--action`, or both when creating it. Repeat either
option to add more than one value:

```bash
pulp rust token create \
    --name ci-publish-only \
    --distribution my-crates \
    --action publish-new \
    --action publish-update
```

The available actions follow crates.io: `publish-new` (uploading a crate name the
distribution's repository does not have yet), `publish-update` (uploading another version of
a crate it already has), and `yank` (which covers both yanking and unyanking). crates.io's
`change-owners` has no equivalent here because Pulp Rust has no per-crate ownership.

Leaving either field out means the token is not restricted on that axis: an empty
`distributions` allows every distribution you have access to, and an empty `actions` allows
every action.

Scopes only ever narrow access. A token cannot do anything its owner's roles do not already
permit, and you can only scope a token to distributions you can already view -- naming one you
have no access to is rejected.

Scopes are fixed when the token is created. To change them, revoke the token and create a
new one.

Deleting a distribution removes it from the scope of every token that referenced it. A token
scoped to several distributions stays valid for the ones that remain, but a token that loses
its last scoped distribution is revoked -- an empty scope means unrestricted, so leaving it in
place would widen the token instead of narrowing it.

### Managing Tokens

```bash
# List your tokens (token values are not shown)
pulp rust token list

# Revoke a token
pulp rust token destroy --name my-laptop
```

Users can only see and revoke their own tokens.

## Distribution-Scoped Permissions

Access to publish and yank is controlled per-distribution using Pulp's RBAC system. A user
needs the appropriate role on a distribution before they can publish or yank crates through it.

### Roles

| Role | Permissions |
|------|-------------|
| `rust.rustdistribution_owner` | Full control: view, change, delete, manage roles, publish, yank |
| `rust.rustdistribution_publisher` | Publish crates and yank/unyank versions |
| `rust.rustdistribution_viewer` | View the distribution |

The user who creates a distribution automatically receives the `owner` role on it.

### Granting Access

Grant a user permission to publish to a specific distribution:

```bash
pulp rust distribution role add \
    --distribution my-crates \
    --role rust.rustdistribution_publisher \
    --user alice
```

Alice can now publish and yank crates on that distribution using her Cargo token.

## Differences from crates.io

| Feature | crates.io | Pulp Rust |
|---------|-----------|-----------|
| Access scope | Per-crate ownership | Per-distribution |
| Owner management | `cargo owner --add` | Pulp CLI distribution role assignment |
| Token creation | Web UI at crates.io | Pulp CLI |
| Per-crate ownership | Yes (user and team owners) | Not supported (planned) |
| Token scoping | Scoped to endpoints/crates | Scoped to distributions/actions |

!!! warning "No per-crate ownership"
    Pulp Rust currently controls access at the distribution level, not per-crate. Any user with
    the `publisher` role on a distribution can publish any crate name to it. Per-crate ownership
    (where only the crate's owner can publish new versions) is planned for a future release.
